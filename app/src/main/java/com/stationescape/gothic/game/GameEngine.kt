package com.stationescape.gothic.game

import android.util.Log
import com.pico.spatial.core.ecs.OpacityControllerComponent
import com.pico.spatial.core.ecs.TransformComponent
import com.pico.spatial.core.math.Color4
import com.pico.spatial.core.math.EulerAngles
import com.pico.spatial.core.math.Quat
import com.pico.spatial.core.math.Vector3
import com.pico.spatial.tracking.controller.ControllerPose
import kotlin.math.abs
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sin
import kotlin.math.sqrt

private const val ENGINE_TAG = "GothicStation"
private const val SLASH_ANIM_DUR = 0.30f

// Survivor cipher decoding tuning (progress per second is DECODE_RATE * role valveRateBoost).
// 0.022 -> solo cipher ~34-50s across roles; work radius tolerates collision offset from origin.
private const val DECODE_RATE = 0.022f
private const val DECODE_WORK_RADIUS = 1.6f

// Carrying compass A* cache cadence: refresh the chosen chair/path periodically; back off longer
// after a failed search so an unreachable chair set cannot run A* every frame.
private const val CARRY_ROUTE_REFRESH_INTERVAL = 0.75f
private const val CARRY_ROUTE_RETRY_INTERVAL = 1.5f

// Static point-light LOD: re-evaluate nearest lights at 5 Hz and keep only the closest few that
// are still within range, cutting per-fragment light-loop cost on the stereo forward renderer.
private const val LIGHT_LOD_INTERVAL = 0.2f
private const val LIGHT_LOD_MAX_ACTIVE = 4
private const val LIGHT_LOD_KEEP_DISTANCE = 45f

// SDK ControllerPose is a non-null type that still streams a zero default pose while no
// controller is tracked, so a pose is "real" only when it sits away from the origin.
private const val POSE_VALID_EPS = 0.01f
// Physical thumbstick axis must leave this centre dead-zone before it owns locomotion.
private const val STICK_ENGAGE_DEAD = 0.16f
private const val INPUT_DIAG_INTERVAL = 1.0f

enum class RoundPhase {
    BRIEFING,
    HUNT,
    RESULT,
}

data class SurvivorHudCard(
    val id: Int,
    val name: String,
    val role: String,
    val health: HealthState,
    val chairProgress: Float,
    val carryingKey: Boolean,
    val beingChased: Boolean,
)

class HudTelemetry {
    @Volatile var zoneName = "中央 · 1号午夜雨棚站台"
    @Volatile var timerText = "05:00"
    @Volatile var eliminated = 0
    @Volatile var chaired = 0
    @Volatile var ciphersDone = 0
    @Volatile var gatesPowered = false
    @Volatile var maxGateProgress = 0f
    @Volatile var prompt = "三名求生者已潜入黑石午夜总站七大区域！阻止他们破译 5 台密码机并开启电闸大门。"
    @Volatile var gazePressure = 0f
    @Volatile var gazeSource = "HEAD"
    @Volatile var gazeOnTarget = false
    @Volatile var gazeActionLabel = ""
    @Volatile var carryingName: String? = null
    @Volatile var carryStruggle = 0f
    @Volatile var handsActive = false
    @Volatile var gameOver = false
    @Volatile var resultTitle = ""
    @Volatile var resultSubtitle = ""
    @Volatile var routeLabel = ""
    @Volatile var routeBearingDeg: Float? = null
    // 5-District Radar: 0=西货运, 1=专列, 2=中央大厅, 3=东花园, 4=北2站台
    @Volatile var playerDistrictIdx = 2
    @Volatile var districtEscCounts = intArrayOf(0, 0, 0, 0, 0)
    @Volatile var districtCipherFlags = booleanArrayOf(true, true, true, true, true)
    @Volatile var lanternPulseReady = true
    @Volatile var dashReady = true
    @Volatile var comfortVignette = 0f
    // Identity V Hunter Telemetry
    @Volatile var presence = 0
    @Volatile var presenceTier = 0
    @Volatile var detentionActive = false
    @Volatile var detentionSecs = 0
    @Volatile var bladeWipeTimer = 0f
    @Volatile var hunterStunTimer = 0f
    @Volatile var chaseTension = 0f
    @Volatile var redFlashAlpha = 0f
    @Volatile var eventBanner = ""
    @Volatile var survivorCards: List<SurvivorHudCard> = emptyList()
}

private data class AimHit(
    val escapee: EscapeeActor?,
    val pallet: PalletActor?,
    val trolley: Boolean,
)

object GameEngine {
    val hud = HudTelemetry()

    private var world: StationWorld? = null
    private val handDecoder = HandControlDecoder()

    // Non-null zero poses from the tracking provider must NOT be treated as live controllers.
    private val activeRightController: ControllerPose?
        get() = TrackingRig.rightController?.takeIf { it.position.length() > POSE_VALID_EPS }
    private val activeLeftController: ControllerPose?
        get() = TrackingRig.leftController?.takeIf { it.position.length() > POSE_VALID_EPS }
    private var inputDiagTimer = 0f
    private var fpsEma = 72f

    var phase = RoundPhase.BRIEFING
        private set

    private var phaseTime = 0f
    private var roundTime = 0f
    private var elapsed = 0f

    private var playerPos = Vector3(TrainLayout.PLAYER_START_X, 0f, TrainLayout.PLAYER_START_Z)
    private var baselineHmdY: Float? = null
    private var playerYaw = TrainLayout.PLAYER_START_YAW
    private var snapCooldown = 0f

    // Debug-only autonomous Hunter bot for unattended end-to-end soak testing of the
    // strike -> down -> pick-up -> chair -> rescue/eliminate loop. Toggled by QA broadcasts.
    @Volatile private var qaHunterBot = false
    // Debug-only (DEBUGGABLE builds): freezes the demo_carry_hold survivor struggle so the
    // first-person carried pose stays deterministic for screenshot/visual verification.
    @Volatile private var qaCarryHold = false
    private var qaBotRepath = 0f
    private var qaBotPath: List<Vector3> = emptyList()
    private var qaBotPathIdx = 0
    private var qaBotPathGoal: Vector3? = null
    private var qaBotStuck = 0f

    private var stationHeadPos = Vector3(0f, TrainLayout.PLAYER_EYE_Y, TrainLayout.PLAYER_START_Z)
    private var stationHeadRot = Quat.identity()
    private var gazeOrigin = stationHeadPos
    private var gazeDir = Vector3(0f, 0f, -1f)
    private var gazeDwell = 0f
    private var gazeTargetKey = ""
    private var gazeActionCooldown = 0f
    private var gazeTargetEscapee: EscapeeActor? = null
    private var gazeTargetPallet: PalletActor? = null
    private var gazeTargetTrolley = false
    private var gazeTargetChair: ChairActor? = null

    private var aimOrigin = Vector3.ZERO
    private var aimDir = Vector3(0f, 0f, -1f)
    private var usingHandAim = false

    private var carrying: EscapeeActor? = null
    // A*-routed carrying compass cache: pick the reachable chair with the shortest grid path and
    // guide to the next path waypoint so the player routes around the solid train belt/car walls.
    private var carryRouteChairId = -1
    private var carryRoutePath: List<Vector3> = emptyList()
    private var carryRouteIdx = 0
    private var carryRouteRefreshAt = -1f
    // Backoff for a failed chair A* search so an unreachable chair set cannot trigger A* for every
    // free chair on every frame while carrying.
    private var carryRouteNextAttemptAt = 0f
    private var lightLodTimer = 0f
    private var punchCooldown = 0f
    private var bladeWipeTimer = 0f
    private var hunterStunTimer = 0f
    private var lungeTimer = 0f
    private var slashAnimTimer = 0f
    private var hitstopTimer = 0f
    private var smoothRightPos: Vector3? = null
    private var smoothLeftPos: Vector3? = null
    private var slashHitApplied = false
    private var rightHandBladeTip = Vector3.ZERO
    private var presence = 0
    private var detentionTimer = 0f
    private var gatesPowered = false
    private var redFlashAlpha = 0f
    private var eventBanner = ""
    private var eventBannerTimer = 0f

    private var flashPrompt = ""
    private var flashTimer = 0f

    private var prevTrigger = false
    private var prevLeftTrigger = false
    private var prevGripLeft = false
    private var prevGripRight = false
    private var prevA = false
    private var prevB = false
    private var prevPinch = false
    private var prevBlinkGesture = false

    private var prevRightHandWorld: Vector3? = null
    private var rightHandSpeed = 0f
    private var swingSfxCooldown = 0f

    private var lanternPulseTimer = 0f
    private var lanternPulseCooldown = 0f
    private var dashTimer = 0f
    private var dashCooldown = 0f
    private var footstepDist = 0f
    private var vignetteTarget = 0f
    private var rigPosCached = Vector3.ZERO
    private var invRigRotCached = Quat.identity()
    private var lastMoveSpeed = 0f
    private var smoothedMoveAmp = 0f
    private var smoothVelX = 0f
    private var smoothVelZ = 0f
    private var heartbeatTimer = 0f
    private var crowTimer = 9.0f
    private var gazeTargetWindow: VaultWindowActor? = null
    private var gazeTicked = false

    private var footprintCursor = 0
    private var noiseCursor = 0
    private var rngSeed = 424242

    fun attach(stationWorld: StationWorld) {
        world = stationWorld
        GothicAudioEngine.start()
        resetRound()
        Log.i(ENGINE_TAG, "Full-Scale 72m x 42m VR Identity V GameEngine attached")
    }

    fun detach() {
        GothicAudioEngine.stop()
        world = null
        TrackingRig.clear()
    }

    fun resetRound() {
        val w = world ?: return
        phase = RoundPhase.BRIEFING
        phaseTime = 0f
        roundTime = 0f
        playerPos = Vector3(TrainLayout.PLAYER_START_X, 0f, TrainLayout.PLAYER_START_Z)
        baselineHmdY = null
        playerYaw = TrainLayout.PLAYER_START_YAW
        carrying = null
        carryRouteChairId = -1
        carryRoutePath = emptyList()
        carryRouteIdx = 0
        carryRouteRefreshAt = -1f
        carryRouteNextAttemptAt = 0f
        qaCarryHold = false
        punchCooldown = 0f
        bladeWipeTimer = 0f
        hunterStunTimer = 0f
        lungeTimer = 0f
        slashAnimTimer = 0f
        presence = 0
        detentionTimer = 0f
        gatesPowered = false
        redFlashAlpha = 0f
        eventBanner = ""
        eventBannerTimer = 0f
        gazeDwell = 0f
        gazeTargetKey = ""
        gazeActionCooldown = 0f
        flashPrompt = "黑石午夜总站（7大区域）狩猎开始！阻止求生者破译 5 台密码机，挂上狂欢椅放飞！"
        flashTimer = 4.2f
        lanternPulseTimer = 0f
        lanternPulseCooldown = 0f
        dashTimer = 0f
        dashCooldown = 0f
        GothicAudioEngine.boilerPressure = 0f
        GothicAudioEngine.tensionLevel = 0f

        w.ciphers.forEach { c ->
            c.progress = 0f
            c.completed = false
            c.beaconMat.setBaseColor(GothicPalette.MOONLIGHT)
            c.decodeBar.enabled = false
        }

        w.chairs.forEach { ch ->
            ch.occupantId = -1
            ch.progressBar.enabled = false
        }

        w.pallets.forEach { pl ->
            pl.dropped = false
            pl.broken = false
            pl.dropAnim = 0f
            pl.root.enabled = true
            pl.root.components[TransformComponent::class.java]?.apply {
                setPosition(pl.spec.pos)
                setEulerAngles(EulerAngles(0f, pl.spec.yawDeg, 0f))
            }
        }

        w.exitGates.forEach { g ->
            g.progress = 0f
            g.opened = false
            g.beacon.enabled = false
            g.beaconMat.setBaseColor(GothicPalette.SIGNAL_RED)
        }

        w.trolley.blocked = false
        w.trolley.slideAmount = 0f
        w.trolley.cooldown = 0f
        w.trolley.root.components[TransformComponent::class.java]?.setPosition(
            Vector3(TrainLayout.TROLLEY_X, TrainLayout.CAR_FLOOR_Y, TrainLayout.TROLLEY_OPEN_Z)
        )

        w.footprints.forEach { it.life = 0f; it.entity.enabled = false }
        w.noiseBeacons.forEach { it.life = 0f; it.entity.enabled = false }
        w.vfxParticles.forEach { it.life = 0f; it.entity.enabled = false }

        w.escapees.forEach { e ->
            e.pos = TrainLayout.ESCAPEE_SPAWNS[e.spec.id]
            e.yaw = 0f
            e.health = HealthState.HEALTHY
            e.state = EscapeeAiState.DECODE_CIPHER
            e.targetCipherIndex = when (e.spec.id) {
                0 -> 0 // Newsboy -> West Freight Cipher
                1 -> 2 // Schoolmistress -> Gothic Grand Hall Cipher (open south-central aisle)
                else -> 3 // Boxer -> North Platform 2 Cipher
            }
            e.targetGateIndex = e.spec.id % w.exitGates.size
            e.assignedChairId = -1
            e.rescueTargetId = -1
            e.fear = 0f
            e.hitBoostTimer = 0f
            e.rescueShieldTimer = 0f
            e.fleeTimer = 0f
            e.hideTimer = 0f
            e.rescueTimer = 0f
            e.rescueCooldown = 0f
            e.chairProgress = 0f
            e.chairCount = 0
            e.selfHealProgress = 0f
            e.struggleProgress = 0f
            e.trailTimer = 0f
            e.calibrationTimer = 4.5f + e.spec.id * 2.5f
            e.revealTimer = 4.0f
            e.walkPhase = 0f
            e.beingGazed = false
            e.concealed = false
            e.kiteWaypoint = null
            e.navPath = emptyList()
            e.navIdx = 0
            e.navTimer = 0f
            e.navGoal = null
            e.navStuckTimer = 0f
            e.launching = false
            e.launchY = 0f
            e.root.enabled = true
            e.marker.enabled = false
            e.auraPillar.enabled = true
            syncEscapeeVisual(e)
        }

        hud.gameOver = false
        hud.resultTitle = ""
        hud.resultSubtitle = ""
        hud.gazePressure = 0f
        hud.gazeOnTarget = false
        hud.carryingName = null
        hud.carryStruggle = 0f
        syncWorldRig(w)
        refreshHud(w)
    }

    fun tick(rawDt: Float) {
        val w = world ?: return
        val rawClamped = rawDt.coerceIn(0.001f, 0.05f)
        if (hitstopTimer > 0f) {
            hitstopTimer = max(0f, hitstopTimer - rawClamped)
            return
        }
        val dt = rawClamped
        fpsEma += ((1f / dt.coerceAtLeast(0.001f)) - fpsEma) * 0.05f
        elapsed += dt
        phaseTime += dt

        processDebugCommands(w)

        val handInput = handDecoder.decode(TrackingRig.recentHands(), TrackingRig.hmdPose.position, TrackingRig.hmdPose.rotation)
        val act = TrackingRig.action
        val rightPose = activeRightController
        val leftPose = activeLeftController

        // Physical sticks. PICO reports stick-forward (push away) as y = -1; negate so +Y = forward.
        val stickLX = act?.left?.thumbstickValue?.x ?: 0f
        val stickLY = -(act?.left?.thumbstickValue?.y ?: 0f)
        val stickRX = act?.right?.thumbstickValue?.x ?: 0f
        val stickEngaged = abs(stickLX) >= STICK_ENGAGE_DEAD || abs(stickLY) >= STICK_ENGAGE_DEAD

        // Merge the two locomotion schemes instead of hard-switching on non-null poses:
        // a tracked bare hand drives the left virtual stick whenever the physical stick is centred;
        // pushing a physical stick always wins. Right stick owns snap-turn unless centred.
        val leftX: Float
        val leftY: Float
        val rightX: Float
        if (handInput.visible && !stickEngaged) {
            leftX = handInput.strafe
            leftY = handInput.advance
            rightX = if (abs(stickRX) >= STICK_ENGAGE_DEAD) stickRX else handInput.turn
        } else {
            leftX = stickLX
            leftY = stickLY
            rightX = stickRX
        }
        // Right-hand ray/pinch + held weapon are used only when no tracked right controller exists.
        usingHandAim = handInput.visible && rightPose == null
        hud.handsActive = usingHandAim
        val trigger = act?.right?.triggerPressed == true
        val leftTrigger = act?.left?.triggerPressed == true
        val gripLeft = act?.left?.gripPressed == true
        val gripRight = act?.right?.gripPressed == true
        val aBtn = act?.right?.aButtonPressed == true
        val bBtn = act?.right?.bButtonPressed == true

        if (phase == RoundPhase.RESULT) {
            if ((aBtn && !prevA) || (usingHandAim && handInput.pinch && !prevPinch)) {
                resetRound()
            }
            prevTrigger = trigger
            prevGripLeft = gripLeft
            prevGripRight = gripRight
            prevA = aBtn
            prevPinch = handInput.pinch
        prevBlinkGesture = handInput.blinkGesture
            animateSteam(w)
            return
        }

        if (phase == RoundPhase.BRIEFING && phaseTime >= TrainLayout.BRIEFING_SECONDS) {
            phase = RoundPhase.HUNT
            phaseTime = 0f
            flash("狩猎开始！追踪西货运场、东钟楼花园与北站台的密码机爆点！")
        }

        if (phase == RoundPhase.HUNT) {
            roundTime += dt
            if (roundTime >= TrainLayout.ROUND_TIME_LIMIT_SECONDS) {
                finishRound(w, gateEscaped = false)
                return
            }
        }

        bladeWipeTimer = max(0f, bladeWipeTimer - dt)
        hunterStunTimer = max(0f, hunterStunTimer - dt)
        lungeTimer = max(0f, lungeTimer - dt)
        slashAnimTimer = max(0f, slashAnimTimer - dt)
        redFlashAlpha = max(0f, redFlashAlpha - dt * 1.45f)
        if (eventBannerTimer > 0f) {
            eventBannerTimer = max(0f, eventBannerTimer - dt)
            if (eventBannerTimer <= 0f) eventBanner = ""
        }
        if (detentionTimer > 0f) {
            detentionTimer = max(0f, detentionTimer - dt)
        }

        val blinkDown = (bBtn && !prevB) || (usingHandAim && handInput.blinkGesture && !prevBlinkGesture)
        updateLocomotion(w, dt, leftX, leftY, rightX, blinkDown)
        inputDiagTimer -= dt
        if (inputDiagTimer <= 0f) {
            inputDiagTimer = INPUT_DIAG_INTERVAL
            Log.i(
                ENGINE_TAG,
                "INPUT handVis=${handInput.visible} lPinch=${handInput.leftPinch} rPinch=${handInput.pinch}" +
                    " hAdv=${"%.2f".format(handInput.advance)} hStrafe=${"%.2f".format(handInput.strafe)} hTurn=${"%.2f".format(handInput.turn)}" +
                    " | rCtrl=${rightPose != null} lCtrl=${leftPose != null} act=${act != null}" +
                    " stick=(${"%.2f".format(stickLX)},${"%.2f".format(stickLY)},${"%.2f".format(stickRX)})" +
                    " move=(${"%.2f".format(leftX)},${"%.2f".format(leftY)},${"%.2f".format(rightX)})" +
                    " yaw=${"%.0f".format(playerYaw)} pos=(${"%.1f".format(playerPos.x)},${"%.1f".format(playerPos.z)})",
            )
            val roster = w.escapees.joinToString("|") { e ->
                "${e.spec.id}:${e.state.name.take(7)}/${e.health.name.take(4)}/ch${e.chairCount}" +
                    "@${"%.0f".format(e.pos.x)},${"%.0f".format(e.pos.z)}" +
                    "/y${"%.0f".format(wrapDeg(e.yaw))}"
            }
            Log.i(
                "GothicQA",
                "QA fps=${"%.0f".format(fpsEma)} phase=$phase t=${"%.0f".format(roundTime)}" +
                    " ciphers=${hud.ciphersDone}/5 gates=$gatesPowered" +
                    " chairsOccupied=${w.chairs.count { it.occupantId >= 0 }}" +
                    " down=${w.escapees.count { it.health == HealthState.DOWNED }}" +
                    " elim=${w.escapees.count { it.health == HealthState.ELIMINATED }}" +
                    " carry=${carrying?.spec?.id ?: -1} | $roster" +
                    " cprog=[${w.ciphers.joinToString(",") { "${"%.2f".format(it.progress)}" }}]",
            )
        }
        syncWorldRig(w)
        updateHeadAndAim(w, handInput)
        updateStationmasterHands(w, dt, handInput, leftTrigger && !prevLeftTrigger)
        updateGazeAndLantern(w, dt)
        updatePlayerActions(w, dt, trigger, gripLeft, gripRight, handInput)

        if (phase == RoundPhase.HUNT) {
            updateEscapeesAI(w, dt)
            separateActorBodies(w)
            if (qaHunterBot) runQaHunterBot(w, dt)
            updateChairedCountdowns(w, dt)
        }
        updatePropsVisual(w, dt)
        updateAtmosphereAndVfx(w, dt)
        animateSteam(w)
        updateChaseTension(w)
        updateLightLod(w, dt)
        refreshHud(w)

        GothicAudioEngine.boilerPressure = if (gatesPowered) 0.85f else (hud.ciphersDone / TrainLayout.CIPHERS_TO_POWER_GATES.toFloat()) * 0.55f

        prevTrigger = trigger
        prevLeftTrigger = leftTrigger
        prevGripLeft = gripLeft
        prevGripRight = gripRight
        prevA = aBtn
        prevB = bBtn
        prevPinch = handInput.pinch
        prevBlinkGesture = handInput.blinkGesture
    }

    private fun presenceTier(): Int = when {
        presence >= 2500 -> 2
        presence >= 1000 -> 1
        else -> 0
    }

    private fun addPresence(amount: Int) {
        val oldTier = presenceTier()
        presence = min(2500, presence + amount)
        val newTier = presenceTier()
        if (newTier > oldTier) {
            GothicAudioEngine.playUi(GothicSfx.LANTERN_FLARE, 0.9f)
            if (newTier == 1) {
                showBanner("存在感一阶解锁 · 【蒸汽瞬闪】蓄力刀更远！", 3.2f)
            } else if (newTier == 2) {
                showBanner("存在感二阶解锁 · 【全图红灯透视 + 擦刀提速】！", 3.5f)
            }
        }
    }

    private fun showBanner(text: String, duration: Float = 2.4f) {
        eventBanner = text
        eventBannerTimer = duration
    }

    private fun nextRand(): Float {
        rngSeed = rngSeed * 1664525 + 1013904223
        return ((rngSeed ushr 16) and 0x7FFF) / 32768f
    }

    private fun processDebugCommands(w: StationWorld) {
        for (cmd in DebugInput.pollAll()) {
            when (cmd) {
                "restart" -> resetRound()
                "skip_briefing" -> if (phase == RoundPhase.BRIEFING) { phase = RoundPhase.HUNT; phaseTime = 0f }
                "block_trolley" -> { w.trolley.blocked = true }
                "demo_chase" -> {
                    phase = RoundPhase.HUNT
                    val e = w.escapees.first()
                    val fwd = stationHeadRot.rotateVector(Vector3(0f, 0f, -1f))
                    val flat = Vector3(fwd.x, 0f, fwd.z).let { if (it.length() > 0.05f) it.normalize() else Vector3(0f, 0f, -1f) }
                    e.pos = Vector3(playerPos.x + flat.x * 2.8f, playerPos.y, playerPos.z + flat.z * 2.8f)
                    e.state = EscapeeAiState.DECODE_CIPHER
                    e.health = HealthState.HEALTHY
                    syncEscapeeVisual(e)
                }
                "demo_strike" -> {
                    phase = RoundPhase.HUNT
                    attackSurvivor(w, w.escapees.first())
                }
                "slash" -> startHunterSlash(w)
                "coltest" -> {
                    val p0 = playerPos
                    val col = resolveMovement(w, p0, Vector3(11.3f, 0f, -4.1f), isHunter = true)
                    Log.i("GothicQA", "COLTEST hallColumn from=(${p0.x},${p0.z}) -> (${col.x},${col.z})")
                    val cipher = TrainLayout.CIPHER_POSITIONS.first()
                    val pc = resolveMovement(w, p0, Vector3(cipher.x, 0f, cipher.z), isHunter = true)
                    Log.i("GothicQA", "COLTEST cipher0 at=(${cipher.x},${cipher.z}) -> (${pc.x},${pc.z})")
                }
                "demo_down" -> {
                    phase = RoundPhase.HUNT
                    val e = w.escapees.first()
                    val f = stationHeadRot.rotateVector(Vector3(0f, 0f, -1f))
                    val fl = Vector3(f.x, 0f, f.z).let { if (it.length() > 0.05f) it.normalize() else Vector3(0f, 0f, -1f) }
                    e.health = HealthState.DOWNED
                    e.state = EscapeeAiState.DOWNED
                    e.concealed = false
                    e.root.enabled = true
                    e.pos = Vector3(playerPos.x + fl.x * 2.3f, 0f, playerPos.z + fl.z * 2.3f)
                    syncEscapeeVisual(e)
                    val ry = e.root.components[TransformComponent::class.java]?.position?.y
                    Log.i("GothicQA", "POSETEST down ${e.spec.displayName} at=(${e.pos.x},${e.pos.z}) rootY=$ry")
                }
                "demo_carry" -> {
                    phase = RoundPhase.HUNT
                    val e = w.escapees.first()
                    e.health = HealthState.DOWNED
                    e.state = EscapeeAiState.DOWNED
                    e.root.enabled = true
                    pickUp(e)
                    Log.i("GothicQA", "POSETEST carry ${e.spec.displayName} state=${e.state}")
                }
                "demo_carry_hold" -> {
                    phase = RoundPhase.HUNT
                    qaCarryHold = true
                    val e = w.escapees.first()
                    e.health = HealthState.DOWNED
                    e.state = EscapeeAiState.DOWNED
                    e.concealed = false
                    e.root.enabled = true
                    pickUp(e)
                    e.struggleProgress = 0f
                    hud.carryStruggle = 0f
                    Log.i("GothicQA", "POSETEST carry_hold ${e.spec.displayName} state=${e.state}")
                }
                "carry_hold_off" -> { qaCarryHold = false }
                "demo_chair" -> {
                    phase = RoundPhase.HUNT
                    val e = w.escapees.first()
                    val ch = w.chairs.firstOrNull { it.occupantId < 0 } ?: w.chairs.first()
                    playerPos = Vector3(ch.spec.depositPos.x, ch.spec.depositPos.y, ch.spec.depositPos.z)
                    lockInChair(w, e, ch)
                    syncEscapeeVisual(e)
                    Log.i("GothicQA", "POSETEST chair ${e.spec.displayName} -> ${ch.spec.name} at=${ch.spec.pos}")
                }
                "tour_west" -> { playerPos = Vector3(-22f, 0f, -6f); playerYaw = 80f }
                "tour_east" -> { playerPos = Vector3(20f, 0f, -6f); playerYaw = -80f }
                "tour_train" -> { playerPos = Vector3(2f, TrainLayout.CAR_FLOOR_Y, TrainLayout.TRACK_Z); playerYaw = 90f }
                "tour_south" -> { playerPos = Vector3(0f, 0f, 18f); playerYaw = 180f }
                // Deterministic end-to-end regression hooks (debug broadcast only).
                "qa_ciphers" -> {
                    phase = RoundPhase.HUNT
                    w.ciphers.forEach { c ->
                        c.completed = true
                        c.progress = 1f
                        c.decodeBar.enabled = false
                        c.beaconMat.setBaseColor(GothicPalette.SIGNAL_GREEN)
                    }
                    if (!gatesPowered) activateExitGatesAndDetention(w)
                    Log.i("GothicQA", "QA qa_ciphers -> all ${w.ciphers.size} complete, gatesPowered=$gatesPowered detention=$detentionTimer")
                }
                "qa_escape" -> {
                    phase = RoundPhase.HUNT
                    if (!gatesPowered) activateExitGatesAndDetention(w)
                    val g = w.exitGates.first()
                    g.progress = 1f
                    g.opened = true
                    g.beaconMat.setBaseColor(GothicPalette.SIGNAL_GREEN)
                    Log.i("GothicQA", "QA qa_escape -> force finishRound(gateEscaped=true)")
                    finishRound(w, gateEscaped = true)
                }
                "qa_wipe" -> {
                    phase = RoundPhase.HUNT
                    w.escapees.forEach { e ->
                        if (e.health != HealthState.ELIMINATED) eliminateSurvivor(w, e, null)
                    }
                    Log.i("GothicQA", "QA qa_wipe -> eliminated=${w.escapees.count { it.health == HealthState.ELIMINATED }} phase=$phase")
                }
                "qa_rescue" -> {
                    phase = RoundPhase.HUNT
                    val captive = w.escapees.firstOrNull { it.state == EscapeeAiState.CHAIRED }
                    val rescuer = w.escapees.firstOrNull { it.state != EscapeeAiState.CHAIRED && it.state != EscapeeAiState.ELIMINATED }
                    if (captive != null && rescuer != null) {
                        rescuer.rescueTargetId = captive.spec.id
                        rescuer.state = EscapeeAiState.RESCUE
                        rescuer.rescueTimer = 2.15f
                        Log.i("GothicQA", "QA qa_rescue -> ${rescuer.spec.displayName} completing rescue of ${captive.spec.displayName}")
                    } else {
                        Log.i("GothicQA", "QA qa_rescue skipped: no captive/rescuer (run demo_chair first)")
                    }
                }
                "qa_bot_on" -> {
                    phase = RoundPhase.HUNT
                    qaHunterBot = true
                    Log.i("GothicQA", "QABOT enabled")
                }
                "qa_bot_off" -> {
                    qaHunterBot = false
                    Log.i("GothicQA", "QABOT disabled")
                }
            }
        }
    }

    // ------------------------------------------- full-map 72m x 42m locomotion

    private fun updateLocomotion(w: StationWorld, dt: Float, moveX: Float, moveY: Float, turnX: Float, dashDown: Boolean) {
        snapCooldown = max(0f, snapCooldown - dt)
        dashCooldown = max(0f, dashCooldown - dt)
        dashTimer = max(0f, dashTimer - dt)
        vignetteTarget = 0f

        if (abs(turnX) > 0.68f && snapCooldown <= 0f) {
            playerYaw = wrapDeg(playerYaw + if (turnX > 0f) -TrainLayout.TURN_SNAP_DEG else TrainLayout.TURN_SNAP_DEG)
            snapCooldown = TrainLayout.TURN_COOLDOWN
            vignetteTarget = 0.58f
        }

        if (hunterStunTimer > 0f) {
            vignetteTarget = 0.72f
            hud.comfortVignette += (vignetteTarget - hud.comfortVignette) * min(1f, dt * 10f)
            return
        }

        val tier = presenceTier()
        val dashCd = if (tier >= 1) 2.2f else 3.2f
        if (dashDown && dashCooldown <= 0f && carrying == null && bladeWipeTimer <= 0f) {
            dashTimer = if (tier >= 1) 0.40f else 0.30f
            dashCooldown = dashCd
            GothicAudioEngine.playUi(GothicSfx.DASH_WHOOSH, 0.82f)
            GothicHaptics.steamDash()
            if (tier >= 1) flash("蒸汽瞬闪突进！")
        }

        val mag = sqrt(moveX * moveX + moveY * moveY)
        if (mag < 0.14f && dashTimer <= 0f && lungeTimer <= 0f) {
            val decel = min(1f, dt * 10f)
            smoothVelX *= (1f - decel)
            smoothVelZ *= (1f - decel)
            if (abs(smoothVelX) > 0.03f || abs(smoothVelZ) > 0.03f) {
                playerPos = resolveMovement(w, playerPos, Vector3(playerPos.x + smoothVelX * dt, playerPos.y, playerPos.z + smoothVelZ * dt), isHunter = true)
            }
            hud.comfortVignette += (vignetteTarget - hud.comfortVignette) * min(1f, dt * 8f)
            return
        }

        val yawRad = Math.toRadians(playerYaw.toDouble()).toFloat()
        val headFwd = TrackingRig.hmdPose.rotation.rotateVector(Vector3(0f, 0f, -1f))
        val flatFwd = Vector3(headFwd.x, 0f, headFwd.z).let {
            if (it.length() > 0.05f) it.normalize() else Vector3(0f, 0f, -1f)
        }
        val cosY = cos(-yawRad)
        val sinY = sin(-yawRad)
        val stFwd = Vector3(flatFwd.x * cosY + flatFwd.z * sinY, 0f, -flatFwd.x * sinY + flatFwd.z * cosY)
        val stRight = Vector3(-stFwd.z, 0f, stFwd.x)

        var baseSpeed = TrainLayout.PLAYER_SPEED
        if (detentionTimer > 0f) baseSpeed *= 1.10f
        if (carrying != null) baseSpeed *= 0.80f
        if (bladeWipeTimer > 0f) baseSpeed *= 0.52f

        val speed = when {
            dashTimer > 0f -> if (tier >= 1) 5.6f else 4.8f
            lungeTimer > 0f -> 3.6f
            else -> baseSpeed
        }
        if (dashTimer > 0f) vignetteTarget = max(vignetteTarget, 0.68f)
        else if (lungeTimer > 0f) vignetteTarget = max(vignetteTarget, 0.42f)
        else if (mag > 0.25f) vignetteTarget = max(vignetteTarget, 0.34f * mag.coerceAtMost(1f))

        val moveVec = if ((dashTimer > 0f || lungeTimer > 0f) && mag < 0.14f) stFwd else (stFwd * moveY + stRight * moveX)
        val targetVx = moveVec.x * speed
        val targetVz = moveVec.z * speed
        val ease = min(1f, dt * 8.5f)
        smoothVelX += (targetVx - smoothVelX) * ease
        smoothVelZ += (targetVz - smoothVelZ) * ease
        val prev = playerPos
        playerPos = resolveMovement(w, playerPos, Vector3(playerPos.x + smoothVelX * dt, playerPos.y, playerPos.z + smoothVelZ * dt), isHunter = true)

        val moved = distXZ(prev, playerPos)
        footstepDist += moved
        if (footstepDist >= 1.45f) {
            footstepDist = 0f
            val inCar = isInsideTrain(playerPos)
            GothicAudioEngine.playUi(if (inCar) GothicSfx.FOOTSTEP_WOOD else GothicSfx.FOOTSTEP_STONE, 0.36f)
        }
        hud.comfortVignette += (vignetteTarget - hud.comfortVignette) * min(1f, dt * 10f)
    }

    private fun isInsideTrain(pos: Vector3): Boolean =
        pos.z in TrainLayout.CAR_MIN_Z..TrainLayout.CAR_MAX_Z &&
            pos.x in TrainLayout.CAR_MIN_X..TrainLayout.CAR_MAX_X

    private fun resolveMovement(w: StationWorld, prev: Vector3, next: Vector3, isHunter: Boolean = false): Vector3 {
        var x = next.x.coerceIn(TrainLayout.WORLD_MIN_X, TrainLayout.WORLD_MAX_X)
        var z = next.z.coerceIn(TrainLayout.WORLD_MIN_Z, TrainLayout.WORLD_MAX_Z)

        // 1. Train Track Belt (Z in [-22.8, -17.3]): passable ONLY inside Train (via 4 boarding doors) OR via the 2 Rail Crossings!
        val inTrackBand = z > TrainLayout.NORTH_PLAT_START_Z && z < TrainLayout.PLATFORM_EDGE_Z - 0.15f
        if (inTrackBand) {
            val onCrossing = TrainLayout.RAIL_CROSSING_XS.any { abs(x - it) <= TrainLayout.RAIL_CROSSING_HALF_W }
            val inTrainX = x in TrainLayout.CAR_MIN_X..TrainLayout.CAR_MAX_X
            if (!onCrossing && !inTrainX) {
                z = if (prev.z >= TrainLayout.PLATFORM_EDGE_Z - 0.15f) TrainLayout.PLATFORM_EDGE_Z else TrainLayout.NORTH_PLAT_START_Z
            } else if (inTrainX && !onCrossing) {
                // Train boarding doors from Platform 1 side; North side of train is solid
                val wasInTrain = isInsideTrain(prev)
                if (!wasInTrain) {
                    val nearDoor = prev.z >= TrainLayout.PLATFORM_EDGE_Z - 0.25f &&
                        TrainLayout.BOARDING_DOOR_XS.any { abs(x - it) <= TrainLayout.BOARDING_DOOR_HALF_W }
                    if (!nearDoor) {
                        z = if (prev.z >= TrainLayout.PLATFORM_EDGE_Z - 0.25f) TrainLayout.PLATFORM_EDGE_Z else TrainLayout.NORTH_PLAT_START_Z
                    }
                } else {
                    if (z < TrainLayout.CAR_MIN_Z) z = TrainLayout.CAR_MIN_Z
                    if (z > TrainLayout.CAR_MAX_Z && !TrainLayout.BOARDING_DOOR_XS.any { abs(x - it) <= TrainLayout.BOARDING_DOOR_HALF_W }) {
                        z = TrainLayout.CAR_MAX_Z
                    }
                }
            }
        }

        // 2. Car 2 Blocked Trolley
        if (isInsideTrain(Vector3(x, 0f, z)) && w.trolley.blocked &&
            ((prev.x < TrainLayout.TROLLEY_X - 0.55f && x >= TrainLayout.TROLLEY_X - 0.55f) ||
                (prev.x > TrainLayout.TROLLEY_X + 0.55f && x <= TrainLayout.TROLLEY_X + 0.55f))
        ) {
            x = if (prev.x < TrainLayout.TROLLEY_X) TrainLayout.TROLLEY_X - 0.58f else TrainLayout.TROLLEY_X + 0.58f
        }

        // 3. Dropped Outdoor Pallets: oriented OBB blocks Hunter (unless Steam Blink Dash = 闪现过板!),
        // while Survivors can vault smoothly across dropped pallets instead of getting stuck!
        if (isHunter && dashTimer <= 0f) {
            for (pl in w.pallets) {
                if (pl.dropped && !pl.broken) {
                    val rad = Math.toRadians(pl.spec.yawDeg.toDouble())
                    val cosY = cos(rad).toFloat()
                    val sinY = sin(rad).toFloat()
                    val relX = x - pl.spec.pos.x
                    val relZ = z - pl.spec.pos.z
                    val localX = relX * cosY + relZ * sinY
                    val localZ = -relX * sinY + relZ * cosY
                    if (abs(localX) < 1.05f && abs(localZ) < 0.56f) {
                        x = prev.x
                        z = prev.z
                    }
                }
            }
        }

        // 4-6. Stable kinematic solve: alternate round colliders and tuned wall AABBs over two
        // relaxation passes so the two representations cannot shove the actor into each other
        // (single-pass order fighting at column/wall junctions caused contact jitter).
        val bodyRadius = if (isHunter) GameCollision.HUNTER_RADIUS else GameCollision.SURVIVOR_RADIUS
        val pad = 0.35f
        repeat(2) {
            GameCollision.resolveCircles(x, z, bodyRadius, GameCollision.ARCH_CIRCLES).let { (cx, cz) ->
                x = cx
                z = cz
            }
            // Interactive props are solid for the first-person Hunter; survivor FSM/A* use ARCH only.
            if (isHunter) {
                GameCollision.resolveCircles(x, z, bodyRadius, GameCollision.HUNTER_PROP_CIRCLES).let { (cx, cz) ->
                    x = cx
                    z = cz
                }
            }
            // Tuned gameplay wall/kiosk AABBs stay authoritative after the round pass.
            for (box in TrainLayout.WALL_OBSTACLES) {
                if (x > box.minX - pad && x < box.maxX + pad && z > box.minZ - pad && z < box.maxZ + pad) {
                    val pushLeft = abs(x - (box.minX - pad))
                    val pushRight = abs((box.maxX + pad) - x)
                    val pushNorth = abs(z - (box.minZ - pad))
                    val pushSouth = abs((box.maxZ + pad) - z)
                    val m = min(min(pushLeft, pushRight), min(pushNorth, pushSouth))
                    when (m) {
                        pushLeft -> x = box.minX - pad
                        pushRight -> x = box.maxX + pad
                        pushNorth -> z = box.minZ - pad
                        else -> z = box.maxZ + pad
                    }
                }
            }
        }

        val y = if (isInsideTrain(Vector3(x, 0f, z))) TrainLayout.CAR_FLOOR_Y else 0f
        return Vector3(x, y, z)
    }

    /**
     * Soft body collision between the hunter and the freely-moving AI survivors (no overlapping
     * characters). CARRIED survivors are anchored on the shoulder (must stay glued to the hunter)
     * and CHAIRED survivors are locked to a chair (the chair has its own circle collider), so both
     * are excluded — otherwise the per-frame anchor reset vs. separation push fights itself and
     * drifts/shakes the Hunter while carrying, or drags a captive off the chair.
     */
    private fun separateActorBodies(w: StationWorld) {
        val active = w.escapees.filter {
            it.health != HealthState.ELIMINATED &&
                it.state != EscapeeAiState.ELIMINATED &&
                it.state != EscapeeAiState.CARRIED &&
                it.state != EscapeeAiState.CHAIRED &&
                !it.concealed
        }
        if (active.isEmpty()) return
        val n = active.size + 1
        val xs = FloatArray(n)
        val zs = FloatArray(n)
        val rs = FloatArray(n)
        active.forEachIndexed { i, e ->
            xs[i] = e.pos.x
            zs[i] = e.pos.z
            rs[i] = GameCollision.SURVIVOR_RADIUS
        }
        xs[n - 1] = playerPos.x
        zs[n - 1] = playerPos.z
        rs[n - 1] = GameCollision.HUNTER_RADIUS
        GameCollision.separateBodies(xs, zs, rs)
        active.forEachIndexed { i, e ->
            if (abs(xs[i] - e.pos.x) > 1e-4f || abs(zs[i] - e.pos.z) > 1e-4f) {
                e.pos = Vector3(xs[i], e.pos.y, zs[i])
                // Re-sync this frame so the separation correction is not rendered one frame late.
                syncEscapeeVisual(e)
            }
        }
        playerPos = Vector3(xs[n - 1], playerPos.y, zs[n - 1])
    }

    /**
     * Debug-only autonomous Hunter for unattended soak tests. Drives the REAL gameplay path:
     * chase nearest able survivor -> two hits down -> pick up -> carry to an empty chair ->
     * lock in, letting the existing AI rescue / chair countdown / elimination loops run naturally.
     * Enabled only via the `qa_bot_on` debug broadcast and disabled with `qa_bot_off`.
     */
    private fun runQaHunterBot(w: StationWorld, dt: Float) {
        val held = carrying
        if (held != null) {
            val chair = w.chairs.filter { it.occupantId < 0 }
                .minByOrNull { distXZ(playerPos, it.spec.pos) }
            if (chair == null) {
                dropCarried(held)
                return
            }
            val dc = distXZ(playerPos, chair.spec.pos)
            val dd = distXZ(playerPos, chair.spec.depositPos)
            botFace(chair.spec.pos, dt, 560f)
            // Lock from either the chair anchor or its designated reachable deposit stand.
            if (dc < 1.75f || dd < 1.25f) {
                lockInChair(w, held, chair)
                qaBotPath = emptyList(); qaBotPathIdx = 0; qaBotRepath = 0f
                Log.i("GothicQA", "QABOT chair ${held.spec.displayName} -> ${chair.spec.name} dc=${"%.2f".format(dc)} dd=${"%.2f".format(dd)}")
                return
            }
            // Navigate the baked A* graph (routes around the solid north train belt via crossings/doors)
            // to the chair's reachable deposit point instead of driving a straight line into a wall.
            botNavigate(w, chair.spec.depositPos, dt, 2.65f, 1.2f)
            return
        }

        val downed = w.escapees.filter { it.state == EscapeeAiState.DOWNED }
            .minByOrNull { distXZ(playerPos, it.pos) }
        if (downed != null) {
            val dd = distXZ(playerPos, downed.pos)
            if (dd < 2.15f) {
                pickUp(downed)
                qaBotPath = emptyList(); qaBotPathIdx = 0; qaBotRepath = 0f
                Log.i("GothicQA", "QABOT pickup ${downed.spec.displayName} d=${"%.2f".format(dd)}")
                return
            }
            if (dd < 7.5f) {
                botFace(downed.pos, dt)
                botNavigate(w, downed.pos, dt, 2.65f, 1.7f)
                return
            }
        }

        val prey = w.escapees
            .filter {
                it.state != EscapeeAiState.CHAIRED && it.state != EscapeeAiState.ELIMINATED &&
                    it.state != EscapeeAiState.CARRIED && it.state != EscapeeAiState.DOWNED
            }
            .minByOrNull { distXZ(playerPos, it.pos) }
        if (prey == null) {
            val center = Vector3(0f, 0f, -8f)
            botFace(center, dt, 420f)
            botNavigate(w, center, dt, 1.7f, 1.0f)
            return
        }
        val dp = distXZ(playerPos, prey.pos)
        botFace(prey.pos, dt, 760f)
        if (dp <= 2.6f && punchCooldown <= 0f && bladeWipeTimer <= 0f && hunterStunTimer <= 0f) {
            attackSurvivor(w, prey)
            Log.i(
                "GothicQA",
                "QABOT strike ${prey.spec.displayName} hp=${prey.health} state=${prey.state} d=${"%.2f".format(dp)}",
            )
            return
        }
        if (dp > 2.25f) botNavigate(w, prey.pos, dt, 3.15f, 2.2f)
    }

    /** Follow the baked A* grid toward [goal] (used by the QA Hunter bot); returns true when arrived. */
    private fun botNavigate(w: StationWorld, goal: Vector3, dt: Float, speed: Float, arriveDist: Float): Boolean {
        qaBotRepath -= dt
        val goalMoved = qaBotPathGoal == null || distXZ(qaBotPathGoal!!, goal) > 2.0f
        if (qaBotPath.isEmpty() || qaBotRepath <= 0f || goalMoved) {
            qaBotPath = GothicPathfinder.findPath(playerPos, goal, null)
            qaBotPathIdx = 0
            qaBotPathGoal = goal
            qaBotRepath = 0.7f
        }
        while (qaBotPathIdx < qaBotPath.lastIndex && distXZ(playerPos, qaBotPath[qaBotPathIdx]) < 1.0f) {
            qaBotPathIdx++
        }
        if (distXZ(playerPos, goal) <= arriveDist) return true
        val wp = qaBotPath.getOrNull(qaBotPathIdx) ?: goal
        val before = Vector3(playerPos.x, playerPos.y, playerPos.z)
        botMoveToward(w, wp, dt, speed)
        val moved = distXZ(before, playerPos)
        // Local stuck recovery: skip an unreachable waypoint and force a fresh path.
        if (moved < speed * dt * 0.35f) {
            qaBotStuck += dt
            if (qaBotStuck >= 0.8f) {
                qaBotStuck = 0f
                qaBotRepath = 0f
                if (qaBotPathIdx < qaBotPath.lastIndex) qaBotPathIdx++
            }
        } else {
            qaBotStuck = max(0f, qaBotStuck - dt * 2f)
        }
        return false
    }

    private fun botFace(target: Vector3, dt: Float, dps: Float = 720f) {
        val want = Math.toDegrees(
            atan2((target.x - playerPos.x).toDouble(), (target.z - playerPos.z).toDouble()),
        ).toFloat()
        playerYaw = steerYaw(playerYaw, want, dps, dt)
    }

    private fun botMoveToward(w: StationWorld, target: Vector3, dt: Float, speed: Float) {
        val dx = target.x - playerPos.x
        val dz = target.z - playerPos.z
        val d = sqrt(dx * dx + dz * dz)
        if (d < 0.05f) return
        val step = min(d, speed * dt)
        val resolved = resolveMovement(
            w,
            playerPos,
            Vector3(playerPos.x + dx / d * step, playerPos.y, playerPos.z + dz / d * step),
            isHunter = true,
        )
        playerPos = Vector3(resolved.x, playerPos.y, resolved.z)
    }

    private fun syncWorldRig(w: StationWorld) {
        if (baselineHmdY == null && TrackingRig.hmdValid) {
            baselineHmdY = TrackingRig.hmdPose.position.y
            Log.i(ENGINE_TAG, "Calibrated HMD baseline Y = $baselineHmdY")
        }
        val hmdBaseY = baselineHmdY ?: 0f
        val rigY = hmdBaseY - (playerPos.y + TrainLayout.PLAYER_EYE_Y)
        val halfYaw = Math.toRadians(playerYaw.toDouble() * 0.5).toFloat()
        val rigRot = Quat(0f, sin(halfYaw), 0f, cos(halfYaw))
        val rigXZ = rigRot.rotateVector(Vector3(-playerPos.x, 0f, -playerPos.z))
        rigPosCached = Vector3(rigXZ.x, rigY, rigXZ.z)
        invRigRotCached = Quat(0f, -sin(halfYaw), 0f, cos(halfYaw))
        w.root.components[TransformComponent::class.java]?.apply {
            setPosition(rigPosCached)
            setQuaternion(rigRot)
        }
    }

    private fun toStationPos(worldPos: Vector3): Vector3 =
        invRigRotCached.rotateVector(worldPos - rigPosCached)

    private fun toStationRot(worldRot: Quat): Quat =
        invRigRotCached * worldRot

    private fun updateHeadAndAim(w: StationWorld, hand: BareHandInput) {
        val hmd = TrackingRig.hmdPose
        stationHeadPos = toStationPos(hmd.position)
        stationHeadRot = toStationRot(hmd.rotation)

        val eye = TrackingRig.eyePose
        if (TrackingRig.eyeValid && eye != null) {
            val isHmdLocal = eye.position.length() < 0.25f
            val worldEyePos = if (isHmdLocal) hmd.position + hmd.rotation.rotateVector(eye.position) else eye.position
            val worldEyeRot = if (isHmdLocal) hmd.rotation * eye.rotation else eye.rotation
            gazeOrigin = toStationPos(worldEyePos)
            gazeDir = toStationRot(worldEyeRot).rotateVector(Vector3(0f, 0f, -1f)).normalize()
            hud.gazeSource = "EYE"
        } else {
            gazeOrigin = stationHeadPos
            gazeDir = stationHeadRot.rotateVector(Vector3(0f, 0f, -1f)).normalize()
            hud.gazeSource = "HEAD"
        }

        val rc = activeRightController
        when {
            rc != null -> {
                aimOrigin = toStationPos(rc.position)
                aimDir = toStationRot(rc.rotation).rotateVector(Vector3(0f, 0f, -1f)).normalize()
            }
            hand.rayOrigin != null && hand.rayDirection != null -> {
                aimOrigin = toStationPos(hand.rayOrigin)
                val end = toStationPos(hand.rayOrigin + hand.rayDirection)
                aimDir = (end - aimOrigin).normalize()
            }
            else -> {
                aimOrigin = gazeOrigin
                aimDir = gazeDir
            }
        }

        val flatFwd = Vector3(gazeDir.x, 0f, gazeDir.z).let {
            if (it.length() > 0.05f) it.normalize() else Vector3(0f, 0f, -1f)
        }
        val stainYaw = Math.toDegrees(atan2(-flatFwd.x.toDouble(), -flatFwd.z.toDouble())).toFloat()
        val floorY = if (isInsideTrain(playerPos)) TrainLayout.CAR_FLOOR_Y + 0.055f else 0.045f
        w.redStain.components[TransformComponent::class.java]?.apply {
            setPosition(Vector3(playerPos.x + flatFwd.x * 1.45f, floorY, playerPos.z + flatFwd.z * 1.45f))
            setEulerAngles(EulerAngles(0f, stainYaw, 0f))
        }
    }

    private fun updateStationmasterHands(w: StationWorld, dt: Float, hand: BareHandInput, leftTriggerDown: Boolean) {
        swingSfxCooldown = max(0f, swingSfxCooldown - dt)
        lanternPulseCooldown = max(0f, lanternPulseCooldown - dt)
        lanternPulseTimer = max(0f, lanternPulseTimer - dt)

        val rc = activeRightController
        val lc = activeLeftController

        val headFwd = stationHeadRot.rotateVector(Vector3(0f, 0f, -1f))
        val headRight = stationHeadRot.rotateVector(Vector3(1f, 0f, 0f))
        val headUp = stationHeadRot.rotateVector(Vector3(0f, 1f, 0f))
        val targetAmp = (lastMoveSpeed / TrainLayout.PLAYER_SPEED).coerceIn(0f, 1f)
        smoothedMoveAmp += (targetAmp - smoothedMoveAmp) * min(1f, dt * 10f)
        val walkBob = 0f

        var currentRightWorld: Vector3? = null
        w.rightHandPunch.enabled = true
        val baseRightPos: Vector3
        val baseRightRot: Quat
        if (rc != null) {
            baseRightPos = toStationPos(rc.position)
            baseRightRot = toStationRot(rc.rotation)
            currentRightWorld = baseRightPos
        } else if (usingHandAim && hand.pullPoint != null) {
            baseRightPos = toStationPos(hand.pullPoint)
            baseRightRot = stationHeadRot
            currentRightWorld = baseRightPos
        } else {
            // Always-visible first-person Hunter gloved right hand + Gothic Reaper Blade cleanly tucked into lower-right!
            baseRightPos = stationHeadPos + headFwd * 0.58f + headRight * 0.19f - headUp * (0.24f - walkBob)
            baseRightRot = stationHeadRot * Quat(0f, sin(Math.toRadians(22.0) * 0.5).toFloat(), 0f, cos(Math.toRadians(22.0) * 0.5).toFloat())
        }

        // 3-Stage Identity V Weapon Animation: Wind-up -> Lunge Slash -> Blade-Wipe!
        val weaponPos: Vector3
        val weaponRot: Quat
        if (slashAnimTimer > 0f) {
            val t = 1f - (slashAnimTimer / 0.28f)
            val sweep = (0.5f - t) * 0.52f
            weaponPos = baseRightPos + headFwd * (0.26f * sin(t * 3.1415f)) + headRight * sweep
            val halfPitch = Math.toRadians((-55.0 + t * 95.0) * 0.5).toFloat()
            weaponRot = baseRightRot * Quat(sin(halfPitch), 0f, 0f, cos(halfPitch))
            // Glowing slash trail: vertical tapered energy crescent that follows the blade sweep,
            // stays in the lower-forward view (never a big red card in the face) and fades out.
            val arcP = (1f - slashAnimTimer / SLASH_ANIM_DUR).coerceIn(0f, 1f)
            val arcAlpha = (1f - arcP).coerceIn(0f, 1f)
            w.slashArc.enabled = true
            w.slashArc.components[OpacityControllerComponent::class.java]?.opacity = arcAlpha
            w.slashArc.components[TransformComponent::class.java]?.apply {
                setPosition(
                    stationHeadPos + headFwd * 1.06f +
                        headRight * (0.10f + sweep * 0.55f) -
                        headUp * (0.22f - 0.10f * arcP),
                )
                val roll = 0.78f - arcP * 1.30f
                setQuaternion(stationHeadRot * Quat(0f, 0f, sin(roll * 0.5f), cos(roll * 0.5f)))
                val arcScale = 0.80f * (0.85f + 0.22f * arcP)
                setScaleVector(Vector3(arcScale, arcScale, arcScale))
            }
            w.slashArcMat.setBaseColor(if (detentionTimer > 0f) GothicPalette.RED_LANTERN else GothicPalette.SIGNAL_RED)
        } else {
            w.slashArc.enabled = false
            if (bladeWipeTimer > 0f) {
                val wipeSweep = sin(bladeWipeTimer * 8.5f) * 0.16f
                weaponPos = baseRightPos - headRight * 0.18f + headUp * 0.06f + headRight * wipeSweep
                val wipeHalf = Math.toRadians((sin(bladeWipeTimer * 9f) * 42f).toDouble() * 0.5).toFloat()
                weaponRot = baseRightRot * Quat(sin(wipeHalf), 0f, 0f, cos(wipeHalf))
            } else if (hud.gazeOnTarget && hud.gazePressure > 0.05f) {
                // Menacing wind-up raise as gaze lock charges!
                val charge = hud.gazePressure
                weaponPos = baseRightPos + headUp * (0.14f * charge) - headFwd * (0.08f * charge)
                val halfRaise = Math.toRadians((32f * charge).toDouble() * 0.5).toFloat()
                weaponRot = baseRightRot * Quat(sin(halfRaise), 0f, 0f, cos(halfRaise))
            } else {
                weaponPos = baseRightPos
                weaponRot = baseRightRot
            }
        }
        val prevR = smoothRightPos
        val finalRightPos = if (prevR == null || (weaponPos - prevR).length() > 1.8f) weaponPos else prevR + (weaponPos - prevR) * min(1f, dt * 18f)
        smoothRightPos = finalRightPos
        w.rightHandPunch.components[TransformComponent::class.java]?.apply {
            setPosition(finalRightPos)
            setQuaternion(weaponRot)
        }
        rightHandBladeTip = weaponPos + weaponRot.rotateVector(Vector3(0f, 0.24f, -0.34f))

        val prevPos = prevRightHandWorld
        rightHandSpeed = if (currentRightWorld != null && prevPos != null) {
            (currentRightWorld - prevPos).length() / dt
        } else 0f
        prevRightHandWorld = currentRightWorld
        if (rightHandSpeed > 1.65f && swingSfxCooldown <= 0f && punchCooldown <= 0f && bladeWipeTimer <= 0f && hunterStunTimer <= 0f && carrying == null) {
            swingSfxCooldown = 0.42f
            startHunterSlash(w)
        }
        // Active-frame 3D blade-sweep hit detection across the entire 0.30s lunge slash!
        if (slashAnimTimer in 0.03f..0.28f && !slashHitApplied && carrying == null && hunterStunTimer <= 0f) {
            checkActiveSlashHit(w)
        }

        var lanternRaised = false
        var lanternWorld = stationHeadPos
        if (lc != null) {
            w.leftHandLantern.enabled = true
            lanternWorld = toStationPos(lc.position)
            w.leftHandLantern.components[TransformComponent::class.java]?.apply {
                setPosition(lanternWorld)
                setQuaternion(toStationRot(lc.rotation))
            }
            lanternRaised = lanternWorld.y > stationHeadPos.y - 0.08f
        } else if (usingHandAim && hand.leftPos != null) {
            w.leftHandLantern.enabled = true
            lanternWorld = toStationPos(hand.leftPos)
            w.leftHandLantern.components[TransformComponent::class.java]?.apply {
                setPosition(lanternWorld)
                setQuaternion(stationHeadRot)
            }
            lanternRaised = hand.lanternRaise
        } else {
            w.leftHandLantern.enabled = true
            lanternWorld = stationHeadPos + headFwd * 0.64f - headRight * 0.30f - headUp * (0.13f + walkBob)
            w.leftHandLantern.components[TransformComponent::class.java]?.apply {
                setPosition(lanternWorld)
                setQuaternion(stationHeadRot * Quat(0f, sin(Math.toRadians(-18.0) * 0.5).toFloat(), 0f, cos(Math.toRadians(-18.0) * 0.5).toFloat()))
            }
            lanternRaised = hand.lanternRaise
        }

        if ((leftTriggerDown || lanternRaised) && lanternPulseCooldown <= 0f) {
            triggerLanternRevealPulse(w, lanternWorld)
        }
    }

    private fun triggerLanternRevealPulse(w: StationWorld, origin: Vector3) {
        val tier = presenceTier()
        lanternPulseTimer = 0.80f
        lanternPulseCooldown = if (tier >= 2) 4.0f else 5.5f
        GothicAudioEngine.playUi(GothicSfx.LANTERN_FLARE, 0.82f)
        GothicHaptics.lanternPulse()
        spawnBurst(w, origin, GothicPalette.RED_LANTERN, 8, 2.2f, 0.55f, 0.055f, -0.3f)

        val revealRange = if (tier >= 2) 95f else 28f
        val revealDur = if (tier >= 2) 5.5f else 3.5f
        var revealedCount = 0
        for (e in w.escapees) {
            if (e.state == EscapeeAiState.ELIMINATED || e.state == EscapeeAiState.CARRIED) continue
            if (distXZ(playerPos, e.pos) < revealRange) {
                e.revealTimer = max(e.revealTimer, revealDur)
                revealedCount++
                e.fear = min(3.0f, e.fear + 1.2f)
            }
        }
        flash(if (revealedCount > 0) "红灯透视锁定 $revealedCount 名求生者！" else "红灯雷达扫视周围区域…")
    }

    // --------------------------------------------------- gaze auto-interaction

    private fun updateGazeAndLantern(w: StationWorld, dt: Float) {
        gazeActionCooldown = max(0f, gazeActionCooldown - dt)
        gazeTargetEscapee = null
        gazeTargetPallet = null
        gazeTargetTrolley = false
        gazeTargetChair = null
        gazeTargetWindow = null

        for (e in w.escapees) e.beingGazed = false

        if (hunterStunTimer > 0f || bladeWipeTimer > 0f) {
            clearGazeDwell(dt)
            return
        }

        // 1. Carrying a downed survivor -> auto-lock into ANY of the 5 nearest empty Rocket Chairs!
        val held = carrying
        if (held != null) {
            val nearChair = w.chairs.filter { it.occupantId < 0 }.minByOrNull { distXZ(playerPos, it.spec.pos) }
            if (nearChair != null) {
                val cDist = distXZ(playerPos, nearChair.spec.pos)
                if (cDist < 2.40f) {
                    lockInChair(w, held, nearChair)
                    clearGazeDwell(dt)
                    return
                }
                val cPt = Vector3(nearChair.spec.pos.x, nearChair.spec.pos.y + 1.25f, nearChair.spec.pos.z)
                if (cDist < 3.2f && rayConeDistance(gazeOrigin, gazeDir, cPt, 3.6f, 20f) < 3.6f) {
                    gazeTargetChair = nearChair
                    advanceGazeDwell("chair_${nearChair.spec.id}", 0.45f, "注视挂入 · ${nearChair.spec.name}", dt) {
                        lockInChair(w, held, nearChair)
                    }
                    return
                }
            }
            clearGazeDwell(dt)
            return
        }

        // 2. Survivors in gaze cone
        val attackRange = if (presenceTier() >= 1) 4.65f else 4.10f
        var bestEsc: EscapeeActor? = null
        var bestDist = Float.MAX_VALUE
        for (e in w.escapees) {
            if (e.state == EscapeeAiState.CHAIRED || e.state == EscapeeAiState.ELIMINATED || e.state == EscapeeAiState.CARRIED) continue
            val center = Vector3(e.pos.x, e.pos.y + 1.10f, e.pos.z)
            val maxRange = if (e.state == EscapeeAiState.DOWNED) 2.75f else attackRange
            val d = rayConeDistance(gazeOrigin, gazeDir, center, maxRange, 16f)
            if (d < bestDist) {
                bestDist = d
                bestEsc = e
            }
        }

        if (bestEsc != null) {
            bestEsc.beingGazed = true
            gazeTargetEscapee = bestEsc
            if (bestEsc.state == EscapeeAiState.DOWNED) {
                advanceGazeDwell("pick_${bestEsc.spec.id}", 0.45f, "注视牵起 · ${bestEsc.spec.displayName}", dt) {
                    pickUp(bestEsc)
                }
            } else {
                val isTerror = isTerrorShockState(bestEsc)
                val strikeLabel = when {
                    detentionTimer > 0f -> "🔥 一刀斩 · ${bestEsc.spec.displayName}"
                    isTerror -> "⚡ 恐惧震慑 · ${bestEsc.spec.displayName}"
                    bestEsc.health == HealthState.INJURED -> "注视斩倒 · ${bestEsc.spec.displayName}"
                    else -> "注视挥击 · ${bestEsc.spec.displayName}"
                }
                advanceGazeDwell("hit_${bestEsc.spec.id}", 0.36f, strikeLabel, dt) {
                    attackSurvivor(w, bestEsc)
                }
            }
            return
        }

        // 3. Dropped Outdoor Pallets -> Gaze 0.85s to shatter!
        val droppedPallet = w.pallets
            .filter { it.dropped && !it.broken }
            .firstOrNull {
                rayConeDistance(gazeOrigin, gazeDir, Vector3(it.spec.pos.x, 0.45f, it.spec.pos.z), 4.0f, 20f) < 4.0f
            }
        if (droppedPallet != null) {
            gazeTargetPallet = droppedPallet
            advanceGazeDwell("pal_${droppedPallet.spec.id}", 0.55f, "注视踩碎木板", dt) {
                breakPallet(w, droppedPallet)
            }
            return
        }

        // 4. Car 2 Blocked Trolley
        if (w.trolley.blocked) {
            val tPt = Vector3(TrainLayout.TROLLEY_X, 0.90f, TrainLayout.TRACK_Z)
            if (rayConeDistance(gazeOrigin, gazeDir, tPt, 4.2f, 18f) < 4.2f) {
                gazeTargetTrolley = true
                advanceGazeDwell("trolley", 0.55f, "注视踩碎餐车路障", dt) {
                    shoveTrolley(w)
                }
                return
            }
        }

        // 5. Gothic Vault Windows -> Gaze 0.45s to vault across window!
        val nearWin = w.vaultWindows.firstOrNull {
            rayConeDistance(gazeOrigin, gazeDir, Vector3(it.spec.pos.x, 1.15f, it.spec.pos.z), 3.3f, 20f) < 3.3f
        }
        if (nearWin != null) {
            gazeTargetWindow = nearWin
            advanceGazeDwell("win_${nearWin.spec.id}", 0.45f, "注视翻越 · ${nearWin.spec.name}", dt) {
                val dxW = nearWin.spec.pos.x - playerPos.x
                val dzW = nearWin.spec.pos.z - playerPos.z
                val dW = sqrt(dxW * dxW + dzW * dzW).coerceAtLeast(0.1f)
                playerPos = resolveMovement(w, playerPos, Vector3(nearWin.spec.pos.x + (dxW / dW) * 1.45f, 0f, nearWin.spec.pos.z + (dzW / dW) * 1.45f), isHunter = true)
                GothicAudioEngine.playUi(GothicSfx.VAULT_SLAM, 0.85f)
                flash("翻越 ${nearWin.spec.name}！")
            }
            return
        }

        clearGazeDwell(dt)
    }

    private fun advanceGazeDwell(key: String, duration: Float, label: String, dt: Float, onComplete: () -> Unit) {
        if (gazeTargetKey != key) {
            gazeTargetKey = key
            gazeDwell = 0f
        }
        hud.gazeOnTarget = true
        hud.gazeActionLabel = label
        if (gazeActionCooldown > 0f) {
            hud.gazePressure = 0f
            return
        }
        gazeDwell = min(duration, gazeDwell + dt)
        hud.gazePressure = (gazeDwell / duration).coerceIn(0f, 1f)
        if (gazeDwell >= duration) {
            gazeDwell = 0f
            gazeActionCooldown = 0.55f
            hud.gazePressure = 0f
            onComplete()
        }
    }

    private fun clearGazeDwell(dt: Float) {
        gazeDwell = max(0f, gazeDwell - dt * 2.4f)
        if (gazeDwell <= 0.01f) gazeTargetKey = ""
        hud.gazeOnTarget = false
        hud.gazePressure = 0f
        hud.gazeActionLabel = ""
    }

    private fun breakPallet(w: StationWorld, pl: PalletActor) {
        pl.broken = true
        pl.dropped = false
        pl.root.enabled = false
        punchCooldown = 0.45f
        playSoundAt(GothicSfx.PALLET_BREAK, pl.spec.pos, 0.98f)
        GothicHaptics.palletBreak()
        spawnBurst(w, Vector3(pl.spec.pos.x, 0.55f, pl.spec.pos.z), GothicPalette.GASLIGHT, 10, 3.0f, 0.45f, 0.06f, -3.5f)
        flash("已踩碎 ${pl.spec.name}！")
    }

    private fun shoveTrolley(w: StationWorld) {
        w.trolley.blocked = false
        w.trolley.cooldown = 16f
        punchCooldown = 0.50f
        val tPos = Vector3(TrainLayout.TROLLEY_X, 0.9f, TrainLayout.TRACK_Z)
        playSoundAt(GothicSfx.PALLET_BREAK, tPos, 0.95f)
        GothicHaptics.palletBreak()
        spawnBurst(w, tPos, GothicPalette.GASLIGHT, 10, 2.8f, 0.45f, 0.06f, -3.2f)
        flash("已踩碎餐车路障！")
    }

    // ------------------------------------------- player VR combat & carry

    private fun updatePlayerActions(
        w: StationWorld,
        dt: Float,
        trigger: Boolean,
        gripLeft: Boolean,
        gripRight: Boolean,
        hand: BareHandInput,
    ) {
        punchCooldown = max(0f, punchCooldown - dt)
        if (hunterStunTimer > 0f || bladeWipeTimer > 0f) return

        val triggerDown = (trigger && !prevTrigger) || (usingHandAim && hand.pinch && !prevPinch)
        val gripDown = (gripLeft && !prevGripLeft) || (gripRight && !prevGripRight)

        val held = carrying
        if (held != null) {
            val nearChair = w.chairs.filter { it.occupantId < 0 }.minByOrNull { distXZ(playerPos, it.spec.pos) }
            if (nearChair != null && distXZ(playerPos, nearChair.spec.pos) < 2.65f) {
                lockInChair(w, held, nearChair)
                return
            }
            if (gripDown) dropCarried(held)
            return
        }

        val downedNear = w.escapees.firstOrNull {
            it.state == EscapeeAiState.DOWNED && distXZ(playerPos, it.pos) < 2.95f
        }
        val aim = computeAimHit(w)
        if ((gripDown || (triggerDown && aim.escapee?.state == EscapeeAiState.DOWNED)) && downedNear != null) {
            pickUp(downedNear)
            return
        }

        if (triggerDown && punchCooldown <= 0f) {
            if (aim.pallet != null) {
                breakPallet(w, aim.pallet)
                return
            }
            if (aim.trolley && w.trolley.blocked) {
                shoveTrolley(w)
                return
            }
            // Always launch genuine Identity V Lunge Slash with active 3D blade-sweep hit frames!
            startHunterSlash(w)
        }
    }

    private fun startHunterSlash(w: StationWorld) {
        if (punchCooldown > 0f || bladeWipeTimer > 0f || hunterStunTimer > 0f) return
        slashAnimTimer = 0.30f
        slashHitApplied = false
        lungeTimer = 0.24f
        punchCooldown = 0.56f
        GothicAudioEngine.playUi(GothicSfx.PUNCH_SWING, 0.85f)
        GothicHaptics.slashSwing()
        checkActiveSlashHit(w)
    }

    private fun checkActiveSlashHit(w: StationWorld) {
        val hFwd = stationHeadRot.rotateVector(Vector3(0f, 0f, -1f))
        val hLen = sqrt(hFwd.x * hFwd.x + hFwd.z * hFwd.z).coerceAtLeast(0.05f)
        val fwdX = hFwd.x / hLen
        val fwdZ = hFwd.z / hLen

        // 1. Check active survivors inside generous 144-deg horizontal cleave arc (<=3.95m) OR touched by 3D blade tip!
        val hitTarget = w.escapees
            .filter {
                it.state != EscapeeAiState.CHAIRED &&
                    it.state != EscapeeAiState.ELIMINATED &&
                    it.state != EscapeeAiState.CARRIED &&
                    it.state != EscapeeAiState.DOWNED
            }
            .mapNotNull { e ->
                val dx = e.pos.x - playerPos.x
                val dz = e.pos.z - playerPos.z
                val d = sqrt(dx * dx + dz * dz)
                val dot = if (d > 0.05f) (dx * fwdX + dz * fwdZ) / d else 1f
                val tipDist = (Vector3(e.pos.x, e.pos.y + 1.05f, e.pos.z) - rightHandBladeTip).length()
                val inArc = d <= 3.95f && (d <= 1.35f || dot >= 0.30f)
                if (inArc || tipDist <= 1.80f) e to min(d, tipDist) else null
            }
            .minByOrNull { it.second }
            ?.first

        if (hitTarget != null) {
            slashHitApplied = true
            attackSurvivor(w, hitTarget, fromActiveSlash = true)
            return
        }

        // 2. Check dropped pallets in front of blade sweep -> smash immediately!
        val hitPallet = w.pallets
            .filter { it.dropped && !it.broken }
            .firstOrNull { pl ->
                val dx = pl.spec.pos.x - playerPos.x
                val dz = pl.spec.pos.z - playerPos.z
                val d = sqrt(dx * dx + dz * dz)
                val dot = if (d > 0.05f) (dx * fwdX + dz * fwdZ) / d else 1f
                d <= 2.75f && dot >= 0.45f
            }
        if (hitPallet != null) {
            slashHitApplied = true
            breakPallet(w, hitPallet)
            return
        }

        // 3. Check Car 2 blocked trolley
        if (w.trolley.blocked && distXZ(playerPos, Vector3(TrainLayout.TROLLEY_X, 0f, TrainLayout.TRACK_Z)) <= 2.65f) {
            slashHitApplied = true
            shoveTrolley(w)
        }
    }

    private fun isTerrorShockState(target: EscapeeActor): Boolean =
        target.vaultTimer > 0f ||
        target.state == EscapeeAiState.DECODE_CIPHER ||
            target.state == EscapeeAiState.OPEN_GATE ||
            target.state == EscapeeAiState.RESCUE ||
            target.state == EscapeeAiState.TIP_PALLET

    private fun attackSurvivor(w: StationWorld, target: EscapeeActor, fromActiveSlash: Boolean = false) {
        if ((!fromActiveSlash && punchCooldown > 0f) || bladeWipeTimer > 0f || hunterStunTimer > 0f) return
        if (target.state == EscapeeAiState.DOWNED) {
            pickUp(target)
            return
        }
        if (target.rescueShieldTimer > 0f) {
            flash("${target.spec.displayName} 处于博命护盾保护中！")
            punchCooldown = 0.45f
            return
        }

        val terrorShock = target.health == HealthState.HEALTHY && isTerrorShockState(target)
        val detentionOneHit = detentionTimer > 0f && target.health == HealthState.HEALTHY

        lungeTimer = 0.22f
        slashAnimTimer = 0.28f
        lungeTimer = 0.20f
        punchCooldown = 0.60f
        bladeWipeTimer = if (presenceTier() >= 2) 0.95f else 1.25f
        GothicAudioEngine.playUi(GothicSfx.PUNCH_SWING, 0.85f)
        GothicHaptics.slashSwing()

        val hitPt = Vector3(target.pos.x, target.pos.y + 1.25f, target.pos.z)
        // Burst dramatic organic crimson blood splatter pools immediately under the struck survivor!
        spawnFootprint(w, target.pos, target.yaw)
        spawnFootprint(w, Vector3(target.pos.x + 0.45f, target.pos.y, target.pos.z - 0.32f), target.yaw + 75f)
        spawnFootprint(w, Vector3(target.pos.x - 0.38f, target.pos.y, target.pos.z + 0.30f), target.yaw - 55f)
        target.concealed = false
        target.rescueTargetId = -1
        target.revealTimer = max(target.revealTimer, 3.0f)

        if (terrorShock || detentionOneHit || target.health == HealthState.INJURED) {
            target.health = HealthState.DOWNED
            target.state = EscapeeAiState.DOWNED
            target.selfHealProgress = 0f

            if (terrorShock) {
                playSoundAt(GothicSfx.TERROR_SHOCK, hitPt, 1.0f)
                playSoundAt(GothicSfx.SURVIVOR_GASP, hitPt, 0.85f)
                GothicHaptics.terrorShock()
                spawnBurst(w, hitPt, GothicPalette.SIGNAL_RED, 16, 3.8f, 0.58f, 0.075f, -3.5f)
                redFlashAlpha = 0.65f
                addPresence(800)
                showBanner("⚡ 恐惧震慑！一击击倒 ${target.spec.displayName}！", 2.8f)
                flash("恐惧震慑！靠近牵起并押往最近的狂欢椅！")
            } else if (detentionOneHit) {
                playSoundAt(GothicSfx.TERROR_SHOCK, hitPt, 0.98f)
                playSoundAt(GothicSfx.SURVIVOR_GASP, hitPt, 0.85f)
                GothicHaptics.terrorShock()
                spawnBurst(w, hitPt, GothicPalette.RED_LANTERN, 14, 3.6f, 0.55f, 0.07f, -3.8f)
                redFlashAlpha = 0.55f
                addPresence(650)
                showBanner("🔥 挽留一刀斩！击倒 ${target.spec.displayName}！", 2.6f)
            } else {
                playSoundAt(GothicSfx.PUNCH_HIT, hitPt, 0.96f)
                playSoundAt(GothicSfx.SURVIVOR_GASP, hitPt, 0.78f)
                GothicAudioEngine.playUi(GothicSfx.BLADE_WIPE, 0.72f)
                GothicHaptics.hitNormal()
                spawnBurst(w, hitPt, GothicPalette.SIGNAL_RED, 12, 3.2f, 0.50f, 0.065f, -4.0f)
                addPresence(500)
                showBanner("击倒 ${target.spec.displayName}！", 2.0f)
                flash("${target.spec.displayName} 已倒地！擦刀后牵起押往最近的狂欢椅！")
            }
        } else {
            target.health = HealthState.INJURED
            target.state = EscapeeAiState.FLEE
            target.hitBoostTimer = 1.85f
            target.fleeTimer = 5.5f
            target.selfHealProgress = 0f
            target.kiteWaypoint = null
            playSoundAt(GothicSfx.PUNCH_HIT, hitPt, 0.92f)
            playSoundAt(GothicSfx.SURVIVOR_GASP, hitPt, 0.82f)
            GothicAudioEngine.playUi(GothicSfx.BLADE_WIPE, 0.75f)
            GothicHaptics.hitNormal()
            spawnBurst(w, hitPt, GothicPalette.SIGNAL_RED, 10, 3.0f, 0.45f, 0.06f, -4.5f)
            spawnFootprint(w, target.pos, target.yaw)
            addPresence(500)
            showBanner("击伤 ${target.spec.displayName}！沿血迹追击！", 2.0f)
            flash("命中！${target.spec.displayName} 受伤加速逃窜，追踪地面血迹！")
        }
    }

    private fun pickUp(target: EscapeeActor) {
        carrying = target
        target.state = EscapeeAiState.CARRIED
        target.struggleProgress = 0f
        hud.carryingName = target.spec.displayName
        hud.carryStruggle = 0f
        flash("已牵起 ${target.spec.displayName}！按指南针押往最近的狂欢椅！")
    }

    private fun dropCarried(target: EscapeeActor) {
        carrying = null
        hud.carryingName = null
        hud.carryStruggle = 0f
        target.state = EscapeeAiState.DOWNED
        target.pos = Vector3(playerPos.x, playerPos.y, playerPos.z)
        flash("已放下 ${target.spec.displayName}")
    }

    private fun lockInChair(w: StationWorld, target: EscapeeActor, chair: ChairActor) {
        carrying = null
        hud.carryingName = null
        hud.carryStruggle = 0f
        target.chairCount++

        val instantEliminate = target.chairCount >= 3 || (target.chairCount == 2 && target.chairProgress >= 0.50f)
        if (instantEliminate) {
            eliminateSurvivor(w, target, chair)
            return
        }

        if (target.chairCount == 2 && target.chairProgress < 0.50f) {
            target.chairProgress = 0.50f
        }
        chair.occupantId = target.spec.id
        target.assignedChairId = chair.spec.id
        target.health = HealthState.CHAIRED
        target.state = EscapeeAiState.CHAIRED
        target.pos = chair.spec.pos
        target.yaw = chair.spec.yawDeg
        playSoundAt(GothicSfx.VAULT_SLAM, chair.spec.pos, 0.98f)
        GothicHaptics.chairLock()
        spawnBurst(w, Vector3(chair.spec.pos.x, chair.spec.pos.y + 1.3f, chair.spec.pos.z), GothicPalette.RED_LANTERN, 10, 2.2f, 0.55f, 0.065f, -2.5f)
        showBanner("${target.spec.displayName} 已挂上 ${chair.spec.name}！", 2.6f)
        flash("淘汰倒计时启动！守住狂欢椅，准备在队友救人时打出【恐惧震慑】！")
    }

    private fun eliminateSurvivor(w: StationWorld, target: EscapeeActor, chair: ChairActor?) {
        chair?.let {
            it.occupantId = -1
            it.progressBar.enabled = false
        }
        target.assignedChairId = -1
        target.health = HealthState.ELIMINATED
        target.state = EscapeeAiState.ELIMINATED
        target.chairProgress = 1f
        target.root.enabled = false
        target.marker.enabled = false
        target.auraPillar.enabled = false
        val pos = chair?.spec?.pos ?: target.pos
        playSoundAt(GothicSfx.CHAIR_ELIMINATE, pos, 1.0f)
        spawnBurst(w, Vector3(pos.x, pos.y + 1.8f, pos.z), GothicPalette.SIGNAL_RED, 16, 3.4f, 0.75f, 0.08f, 1.5f)
        val totalElim = w.escapees.count { it.health == HealthState.ELIMINATED }
        showBanner("☠ ${target.spec.displayName} 已被放飞淘汰！（$totalElim/3）", 3.0f)
        if (totalElim >= 3) {
            finishRound(w, gateEscaped = false)
        }
    }

    private fun updateChairedCountdowns(w: StationWorld, dt: Float) {
        for (ch in w.chairs) {
            val occ = w.escapees.firstOrNull { it.spec.id == ch.occupantId && it.state == EscapeeAiState.CHAIRED }
            if (occ == null) {
                ch.occupantId = -1
                ch.progressBar.enabled = false
                continue
            }
            val prev = occ.chairProgress
            occ.chairProgress = min(1f, occ.chairProgress + dt / 42f)
            if (prev < 0.50f && occ.chairProgress >= 0.50f) {
                playSoundAt(GothicSfx.VAULT_SLAM, ch.spec.pos, 0.85f)
                showBanner("⚠ ${occ.spec.displayName} 狂欢椅进度过半！", 2.4f)
            }
            if (occ.chairProgress >= 1f) {
                eliminateSurvivor(w, occ, ch)
            } else {
                ch.progressBar.enabled = true
                ch.progressBar.components[TransformComponent::class.java]?.setScaleVector(
                    Vector3(0.16f, 0.15f + occ.chairProgress * 1.45f, 0.16f)
                )
                ch.progressMat.setBaseColor(if (occ.chairProgress >= 0.5f) GothicPalette.SIGNAL_RED else GothicPalette.FIREBOX)
            }
        }
    }

    private fun finishRound(w: StationWorld, gateEscaped: Boolean) {
        phase = RoundPhase.RESULT
        carrying = null
        hud.carryingName = null
        val elim = w.escapees.count { it.health == HealthState.ELIMINATED }
        val done = w.ciphers.count { it.completed }
        hud.gameOver = true
        if (gateEscaped) {
            hud.resultTitle = if (elim >= 2) "监管者险胜 · 电闸已开" else "求生者破门逃脱！"
            hud.resultSubtitle = "电闸大门开启 · 淘汰 $elim/3 · 存在感 $presence"
        } else if (elim >= 3) {
            hud.resultTitle = "监管者三抓完胜！"
            hud.resultSubtitle = "三名求生者全部放飞淘汰 · 存在感 $presence"
        } else if (elim >= 2) {
            hud.resultTitle = "监管者胜利！"
            hud.resultSubtitle = "午夜钟声已响 · 淘汰 $elim/3 · 密码机 $done/5"
        } else {
            hud.resultTitle = "求生者拖延获胜"
            hud.resultSubtitle = "仅淘汰 $elim/3 · 多利用【红灯透视】【蒸汽瞬闪】与【恐惧震慑】！"
        }
        Log.i(
            "GothicQA",
            "ROUND_RESULT gateEscaped=$gateEscaped title='${hud.resultTitle}' elim=$elim/3" +
                " ciphers=$done/5 roundSec=${"%.0f".format(roundTime)} presence=$presence fps=${"%.0f".format(fpsEma)}",
        )
    }

    // --------------------------------------------------- Full-Map Identity V AI

    private fun updateEscapeesAI(w: StationWorld, dt: Float) {
        w.trolley.cooldown = max(0f, w.trolley.cooldown - dt)

        for (e in w.escapees) {
            if (e.state == EscapeeAiState.ELIMINATED) continue
            e.rescueCooldown = max(0f, e.rescueCooldown - dt)
            e.hitBoostTimer = max(0f, e.hitBoostTimer - dt)
            e.rescueShieldTimer = max(0f, e.rescueShieldTimer - dt)
            e.revealTimer = max(0f, e.revealTimer - dt)
            e.fear = max(0f, e.fear - dt * 0.25f)

            val distHunter = distXZ(e.pos, playerPos)

            // Leave 3D Red Blood/Scratch Footprints when fleeing or injured!
            if (e.state == EscapeeAiState.FLEE || (e.health == HealthState.INJURED && e.state != EscapeeAiState.CHAIRED && e.state != EscapeeAiState.CARRIED && e.state != EscapeeAiState.HEAL_SELF)) {
                e.trailTimer -= dt
                if (e.trailTimer <= 0f) {
                    e.trailTimer = if (e.health == HealthState.INJURED) 0.42f else 0.58f
                    spawnFootprint(w, e.pos, e.yaw)
                }
            }

            when (e.state) {
                EscapeeAiState.CHAIRED, EscapeeAiState.ELIMINATED -> {
                    e.walkPhase = 0f
                }
                EscapeeAiState.CARRIED -> {
                    val fwd = stationHeadRot.rotateVector(Vector3(0f, 0f, -1f))
                    val flat = Vector3(fwd.x, 0f, fwd.z).let { if (it.length() > 0.05f) it.normalize() else Vector3(0f, 0f, -1f) }
                    val right = Vector3(-flat.z, 0f, flat.x)
                    // qaCarryHold (debug broadcast demo_carry_hold) only freezes struggle so the
                    // shipped shoulder pose below stays still for on-head visual inspection.
                    if (!qaCarryHold) e.struggleProgress += dt / 15.5f
                    hud.carryStruggle = e.struggleProgress.coerceIn(0f, 1f)
                    val sway = sin(elapsed * 14f) * 0.06f
                    // Feet-pivot anchor at the Hunter's shoulder line; the CARRIED root pitch in
                    // syncEscapeeVisual drapes the body face-down across the shoulder.
                    e.pos = Vector3(
                        playerPos.x - right.x * 0.30f + flat.x * 0.06f + sway,
                        playerPos.y + 1.30f,
                        playerPos.z - right.z * 0.30f + flat.z * 0.06f,
                    )
                    e.yaw = wrapDeg(playerYaw + 90f)
                    if (e.struggleProgress >= 1f && !qaCarryHold) {
                        carrying = null
                        hud.carryingName = null
                        hud.carryStruggle = 0f
                        e.health = HealthState.INJURED
                        e.state = EscapeeAiState.FLEE
                        e.hitBoostTimer = 1.6f
                        e.fleeTimer = 5.0f
                        e.pos = Vector3(playerPos.x, playerPos.y, playerPos.z)
                        hunterStunTimer = 1.85f
                        redFlashAlpha = 0.55f
                        GothicAudioEngine.playUi(GothicSfx.PALLET_STUN, 0.88f)
                        GothicHaptics.palletStun()
                        showBanner("💥 ${e.spec.displayName} 挣脱束缚！", 2.2f)
                    }
                }
                EscapeeAiState.DOWNED -> {
                    e.selfHealProgress += dt / 20f
                    if (e.selfHealProgress >= 1f) {
                        e.health = HealthState.INJURED
                        e.state = EscapeeAiState.FLEE
                        e.fleeTimer = 3.5f
                        e.selfHealProgress = 0f
                        flash("${e.spec.displayName} 倒地自愈起立！")
                    }
                }
                EscapeeAiState.HIDE_BOOTH -> {
                    e.hideTimer -= dt
                    if (distHunter < 4.0f || e.hideTimer <= 0f) {
                        e.concealed = false
                        chooseNextObjective(w, e)
                    }
                }
                EscapeeAiState.HEAL_SELF -> {
                    if (distHunter < 8.5f) {
                        e.state = EscapeeAiState.FLEE
                        e.fleeTimer = 4.5f
                    } else {
                        e.selfHealProgress += dt / 10f
                        if (e.selfHealProgress >= 1f) {
                            e.health = HealthState.HEALTHY
                            e.selfHealProgress = 0f
                            chooseNextObjective(w, e)
                        }
                    }
                }
                EscapeeAiState.FLEE -> {
                    e.fleeTimer -= dt
                    val speedBoost = if (e.hitBoostTimer > 0f) 1.45f else 1.15f
                    val target = pickKiteDestination(w, e)
                    moveActorFullMap(w, e, target, dt, speedBoost)

                    // Authentic Identity V Window Vaulting: dive through any of the 7 Gothic Vault Windows during chase!
                    val nearWin = w.vaultWindows.firstOrNull {
                        it.cooldown <= 0f && distXZ(e.pos, it.spec.pos) < 1.65f && e.vaultTimer <= 0f
                    }
                    if (nearWin != null && distHunter < 11.5f) {
                        val dxW = nearWin.spec.pos.x - e.pos.x
                        val dzW = nearWin.spec.pos.z - e.pos.z
                        val dW = sqrt(dxW * dxW + dzW * dzW).coerceAtLeast(0.1f)
                        e.vaultStart = e.pos
                        e.vaultEnd = Vector3(nearWin.spec.pos.x + (dxW / dW) * 1.55f, 0f, nearWin.spec.pos.z + (dzW / dW) * 1.55f)
                        e.vaultTimer = 0.65f
                        nearWin.cooldown = 3.5f
                        e.kiteWaypoint = null
                        e.navPath = emptyList()
                        playSoundAt(GothicSfx.VAULT_SLAM, nearWin.spec.pos, 0.85f)
                    }

                    // Authentic Identity V Pallet Looping:
                    // A) Vault over a DROPPED pallet when fleeing across it (Hunter can Terror Shock mid-vault!)
                    val droppedPal = w.pallets.firstOrNull {
                        it.dropped && !it.broken && distXZ(e.pos, it.spec.pos) < 1.35f && e.vaultTimer <= 0f
                    }
                    if (droppedPal != null && isPalletBetween(e.pos, playerPos, droppedPal).not() && distHunter < 9.5f) {
                        val toPalX = droppedPal.spec.pos.x - e.pos.x
                        val toPalZ = droppedPal.spec.pos.z - e.pos.z
                        val dP = sqrt(toPalX * toPalX + toPalZ * toPalZ).coerceAtLeast(0.1f)
                        e.vaultStart = e.pos
                        e.vaultEnd = Vector3(droppedPal.spec.pos.x + (toPalX / dP) * 1.45f, 0f, droppedPal.spec.pos.z + (toPalZ / dP) * 1.45f)
                        e.vaultTimer = 0.62f
                        e.kiteWaypoint = null
            e.navPath = emptyList()
            e.navIdx = 0
            e.navTimer = 0f
            e.navGoal = null
            e.launching = false
            e.launchY = 0f
                        playSoundAt(GothicSfx.VAULT_SLAM, droppedPal.spec.pos, 0.78f)
                    }

                    // B) Upright Pallet Mindgame: ONLY camp or SLAM once Survivor has crossed to the FAR SIDE opposite Hunter!
                    val campPallet = w.pallets.firstOrNull {
                        !it.dropped && !it.broken && distXZ(e.pos, it.spec.pos) < 1.95f && isPalletBetween(e.pos, playerPos, it)
                    }
                    if (campPallet != null && distHunter in 2.35f..5.6f) {
                        val dxH = playerPos.x - e.pos.x
                        val dzH = playerPos.z - e.pos.z
                        e.yaw = Math.toDegrees(atan2(dxH.toDouble(), dzH.toDouble())).toFloat()
                        e.state = EscapeeAiState.TIP_PALLET
                    } else if (campPallet != null && distHunter < 2.35f) {
                        slamOutdoorPallet(w, e, campPallet)
                    } else if (!w.trolley.blocked && w.trolley.cooldown <= 0f &&
                        isInsideTrain(e.pos) && abs(e.pos.x - TrainLayout.TROLLEY_X) < 1.35f && distHunter < 4.6f
                    ) {
                        slamTrolleyPallet(w, e)
                    }

                    if (e.fleeTimer <= 0f && distHunter > 10.5f) {
                        e.kiteWaypoint = null
            e.navPath = emptyList()
            e.navIdx = 0
            e.navTimer = 0f
            e.navGoal = null
            e.launching = false
            e.launchY = 0f
                        if (e.health == HealthState.INJURED && distHunter > 12f) {
                            e.state = EscapeeAiState.HEAL_SELF
                        } else {
                            chooseNextObjective(w, e)
                        }
                    }
                }
                EscapeeAiState.DECODE_CIPHER -> {
                    if (gatesPowered) {
                        chooseNextObjective(w, e)
                    } else {
                        val cipher = w.ciphers.getOrNull(e.targetCipherIndex)
                        if (cipher == null || cipher.completed) {
                            chooseNextObjective(w, e)
                        } else if (distHunter < 6.8f) {
                            e.state = EscapeeAiState.FLEE
                            e.fleeTimer = 5.0f
                            e.kiteWaypoint = null
            e.navPath = emptyList()
            e.navIdx = 0
            e.navTimer = 0f
            e.navGoal = null
            e.launching = false
            e.launchY = 0f
                        } else {
                            moveActorFullMap(w, e, cipher.pos, dt, 1.0f)
                            // Decode from a generous work radius: column/kiosk collision can hold the
                            // survivor ~1m off the exact machine origin, which previously stalled decode.
                            if (distXZ(e.pos, cipher.pos) <= DECODE_WORK_RADIUS) {
                                cipher.progress = min(1f, cipher.progress + DECODE_RATE * e.spec.valveRateBoost * dt)
                                e.calibrationTimer -= dt
                                if (e.calibrationTimer <= 0f) {
                                    e.calibrationTimer = 6.5f + nextRand() * 5.0f
                                    if (nextRand() < 0.48f) {
                                        triggerNoiseAlert(w, cipher.pos, "⚠ 爆点警报！${e.spec.displayName} 在 ${cipher.name} 校准失误！")
                                    }
                                }
                                if (cipher.progress >= 1f) {
                                    cipher.completed = true
                                    cipher.beaconMat.setBaseColor(GothicPalette.SIGNAL_GREEN)
                                    cipher.decodeBar.enabled = false
                                    val done = w.ciphers.count { it.completed }
                                    triggerNoiseAlert(w, cipher.pos, "⚡ 密码机破译完成 ($done/${TrainLayout.CIPHERS_TO_POWER_GATES})：${cipher.name}！")
                                    Log.i("GothicQA", "CIPHER_DONE '${cipher.name}' by=${e.spec.id} totalDone=$done/${TrainLayout.CIPHERS_TO_POWER_GATES}")
                                    if (done >= TrainLayout.CIPHERS_TO_POWER_GATES && !gatesPowered) {
                                        activateExitGatesAndDetention(w)
                                    }
                                    chooseNextObjective(w, e)
                                }
                            }
                        }
                    }
                }
                EscapeeAiState.OPEN_GATE -> {
                    val gate = w.exitGates.getOrNull(e.targetGateIndex) ?: w.exitGates.first()
                    if (distHunter < 6.5f) {
                        e.state = EscapeeAiState.FLEE
                        e.fleeTimer = 4.5f
                    } else if (moveActorFullMap(w, e, gate.spec.pos, dt, 1.06f)) {
                        gate.progress = min(1f, gate.progress + (1f / 13f) * dt)
                        if (gate.progress >= 1f) {
                            gate.opened = true
                            gate.beaconMat.setBaseColor(GothicPalette.SIGNAL_GREEN)
                            finishRound(w, gateEscaped = true)
                            return
                        }
                    }
                }
                EscapeeAiState.TIP_PALLET -> {
                    // Camping on FAR SIDE of upright pallet waiting to stun Hunter; abort immediately if Hunter circles to same side!
                    val campPallet = w.pallets.firstOrNull { !it.dropped && !it.broken && distXZ(e.pos, it.spec.pos) < 2.3f }
                    if (campPallet == null || distHunter > 5.8f || !isPalletBetween(e.pos, playerPos, campPallet)) {
                        e.state = EscapeeAiState.FLEE
                        e.fleeTimer = 3.8f
                        e.kiteWaypoint = null
            e.navPath = emptyList()
            e.navIdx = 0
            e.navTimer = 0f
            e.navGoal = null
            e.launching = false
            e.launchY = 0f
                    } else if (distHunter < 2.35f) {
                        slamOutdoorPallet(w, e, campPallet)
                        e.state = EscapeeAiState.FLEE
                        e.fleeTimer = 4.2f
                    } else {
                        val dxH = playerPos.x - e.pos.x
                        val dzH = playerPos.z - e.pos.z
                        e.yaw = Math.toDegrees(atan2(dxH.toDouble(), dzH.toDouble())).toFloat()
                    }
                }
                EscapeeAiState.MOVE_RESCUE -> {
                    val mate = w.escapees.firstOrNull { it.spec.id == e.rescueTargetId && it.state == EscapeeAiState.CHAIRED }
                    val chair = mate?.let { m -> w.chairs.firstOrNull { it.spec.id == m.assignedChairId } }
                    if (mate == null || chair == null) {
                        chooseNextObjective(w, e)
                    } else if (moveActorFullMap(w, e, chair.spec.depositPos, dt, 1.12f)) {
                        e.state = EscapeeAiState.RESCUE
                        e.rescueTimer = 0f
                        triggerNoiseAlert(w, chair.spec.pos, "⚠ ${e.spec.displayName} 正在 ${chair.spec.name} 营救队友！")
                    }
                }
                EscapeeAiState.RESCUE -> {
                    val mate = w.escapees.firstOrNull { it.spec.id == e.rescueTargetId && it.state == EscapeeAiState.CHAIRED }
                    val chair = mate?.let { m -> w.chairs.firstOrNull { it.spec.id == m.assignedChairId } }
                    if (mate == null || chair == null) {
                        chooseNextObjective(w, e)
                    } else {
                        e.rescueTimer += dt
                        if (e.rescueTimer >= 2.2f) {
                            chair.occupantId = -1
                            chair.progressBar.enabled = false
                            mate.assignedChairId = -1
                            mate.health = HealthState.INJURED
                            mate.state = EscapeeAiState.FLEE
                            mate.fleeTimer = 5.0f
                            mate.hitBoostTimer = 2.0f
                            mate.rescueShieldTimer = 2.2f
                            mate.pos = chair.spec.depositPos
                            e.rescueCooldown = 14f
                            e.state = EscapeeAiState.FLEE
                            e.fleeTimer = 3.5f
                            playSoundAt(GothicSfx.VAULT_SLAM, chair.spec.pos, 0.85f)
                            showBanner("⚠ ${e.spec.displayName} 救下了 ${mate.spec.displayName}！", 2.4f)
                        }
                    }
                }
            }
            syncEscapeeVisual(e)
        }
    }

    private fun activateExitGatesAndDetention(w: StationWorld) {
        gatesPowered = true
        detentionTimer = 60f
        w.exitGates.forEach { it.beacon.enabled = true }
        GothicAudioEngine.playUi(GothicSfx.WHISTLE_ALARM, 1.0f)
        showBanner("🔥 大门通电！终局【挽留·一刀斩】激活 (60s)！", 4.0f)
        flash("5台密码机已破译！守住【南广场大门】与【北调车场大门】，普攻全部一刀斩！")
    }

    private fun pickKiteDestination(w: StationWorld, e: EscapeeActor): Vector3 {
        val current = e.kiteWaypoint
        if (current != null && distXZ(e.pos, current) > 2.0f && distXZ(current, playerPos) > 5.0f) {
            return current
        }
        // Prefer kiting toward an upright Pallet farther from the Hunter!
        val bestWindow = w.vaultWindows
            .filter { it.cooldown <= 0f && distXZ(it.spec.pos, playerPos) > distXZ(e.pos, playerPos) * 0.65f }
            .minByOrNull { distXZ(e.pos, it.spec.pos) }
        val bestPallet = w.pallets
            .filter { !it.dropped && !it.broken && distXZ(it.spec.pos, playerPos) > distXZ(e.pos, playerPos) * 0.65f }
            .minByOrNull { distXZ(e.pos, it.spec.pos) }
        val winDist = bestWindow?.let { distXZ(e.pos, it.spec.pos) } ?: 999f
        val palDist = bestPallet?.let { distXZ(e.pos, it.spec.pos) } ?: 999f
        if (winDist < palDist && winDist < 24f && bestWindow != null) {
            e.kiteWaypoint = bestWindow.spec.pos
            return bestWindow.spec.pos
        }
        if (bestPallet != null && palDist < 28f) {
            // Target 1.35m BEYOND the pallet on the side opposite the Hunter so survivor runs THROUGH before slamming!
            val ax = bestPallet.spec.pos.x - playerPos.x
            val az = bestPallet.spec.pos.z - playerPos.z
            val alen = sqrt(ax * ax + az * az).coerceAtLeast(0.1f)
            val farPt = Vector3(bestPallet.spec.pos.x + (ax / alen) * 1.35f, 0f, bestPallet.spec.pos.z + (az / alen) * 1.35f)
            e.kiteWaypoint = farPt
            return farPt
        }
        // Otherwise bolt away from the Hunter across the Terminus!
        val awayX = (e.pos.x - playerPos.x)
        val awayZ = (e.pos.z - playerPos.z)
        val len = sqrt(awayX * awayX + awayZ * awayZ).coerceAtLeast(0.1f)
        val dest = Vector3(
            (e.pos.x + (awayX / len) * 14f).coerceIn(TrainLayout.WORLD_MIN_X + 2f, TrainLayout.WORLD_MAX_X - 2f),
            0f,
            (e.pos.z + (awayZ / len) * 14f).coerceIn(TrainLayout.WORLD_MIN_Z + 2f, TrainLayout.WORLD_MAX_Z - 2f),
        )
        e.kiteWaypoint = dest
        return dest
    }

    private fun isPalletBetween(ePos: Vector3, hunterPos: Vector3, pl: PalletActor): Boolean {
        val ex = ePos.x - pl.spec.pos.x
        val ez = ePos.z - pl.spec.pos.z
        val hx = hunterPos.x - pl.spec.pos.x
        val hz = hunterPos.z - pl.spec.pos.z
        val eLen = sqrt(ex * ex + ez * ez)
        val hLen = sqrt(hx * hx + hz * hz)
        if (eLen < 0.25f || hLen < 0.25f) return false
        return (ex * hx + ez * hz) / (eLen * hLen) < -0.15f
    }

    private fun slamOutdoorPallet(w: StationWorld, e: EscapeeActor, pl: PalletActor) {
        pl.dropped = true
        playSoundAt(GothicSfx.PALLET_BREAK, pl.spec.pos, 0.98f)
        GothicHaptics.palletBreak()
        spawnBurst(w, Vector3(pl.spec.pos.x, 0.6f, pl.spec.pos.z), GothicPalette.GASLIGHT, 10, 2.8f, 0.45f, 0.06f, -3.2f)
        if (distXZ(playerPos, pl.spec.pos) < 2.25f) {
            hunterStunTimer = 2.0f
            redFlashAlpha = 0.70f
            GothicAudioEngine.playUi(GothicSfx.PALLET_STUN, 0.95f)
            GothicHaptics.palletStun()
            showBanner("💥 惨遭砸板眩晕！${e.spec.displayName} 放倒了 ${pl.spec.name}！", 2.4f)
            flash("被木板砸晕 2 秒！恢复后注视木板踩碎！")
        } else {
            triggerNoiseAlert(w, pl.spec.pos, "${e.spec.displayName} 放倒了 ${pl.spec.name}！")
        }
        e.kiteWaypoint = null
    }

    private fun slamTrolleyPallet(w: StationWorld, e: EscapeeActor) {
        w.trolley.blocked = true
        w.trolley.cooldown = 16f
        val tPos = Vector3(TrainLayout.TROLLEY_X, 0.9f, TrainLayout.TRACK_Z)
        playSoundAt(GothicSfx.TROLLEY_CLATTER, tPos, 0.95f)
        if (distXZ(playerPos, tPos) < 2.15f) {
            hunterStunTimer = 2.0f
            redFlashAlpha = 0.70f
            GothicAudioEngine.playUi(GothicSfx.PALLET_STUN, 0.95f)
            GothicHaptics.palletStun()
            showBanner("💥 惨遭餐车砸板眩晕！", 2.4f)
        }
    }

    private fun chooseNextObjective(w: StationWorld, e: EscapeeActor) {
        // 1. Rescue chaired teammate!
        if (e.rescueCooldown <= 0f) {
            val captive = w.escapees.firstOrNull { it.state == EscapeeAiState.CHAIRED }
            if (captive != null) {
                val chairPos = w.chairs.firstOrNull { it.spec.id == captive.assignedChairId }?.spec?.pos ?: captive.pos
                if (distXZ(playerPos, chairPos) > 5.0f || captive.chairProgress > 0.35f) {
                    e.rescueTargetId = captive.spec.id
                    e.state = EscapeeAiState.MOVE_RESCUE
                    return
                }
            }
        }
        // 2. Heal if injured and far from Hunter
        if (e.health == HealthState.INJURED && distXZ(e.pos, playerPos) > 11f) {
            e.state = EscapeeAiState.HEAL_SELF
            return
        }
        // 3. If Gates Powered -> rush nearest Exit Gate!
        if (gatesPowered) {
            val bestGate = w.exitGates.minByOrNull { distXZ(e.pos, it.spec.pos) }
            e.targetGateIndex = bestGate?.spec?.id ?: 0
            e.state = EscapeeAiState.OPEN_GATE
            return
        }
        // 4. Otherwise decode an incomplete Cipher Machine, preferring one no other survivor is
        //    currently decoding so the 3 survivors spread across the 7 district machines instead of
        //    funneling onto the same central/east ones and leaving the far districts unused.
        val incomplete = w.ciphers.filter { !it.completed }
        val claimed = w.escapees
            .filter { it !== e && it.state == EscapeeAiState.DECODE_CIPHER }
            .map { it.targetCipherIndex }.toSet()
        val unclaimed = incomplete.filter { it.index !in claimed }
        val freeCipher = (if (unclaimed.isNotEmpty()) unclaimed else incomplete)
            .minByOrNull { distXZ(e.pos, it.pos) }
        if (freeCipher != null) {
            e.targetCipherIndex = freeCipher.index
            e.state = EscapeeAiState.DECODE_CIPHER
            return
        }
        e.state = EscapeeAiState.OPEN_GATE
    }

    /**
     * Full-map waypoint-aware navigator: routes across the 2 pedestrian Rail Crossings when crossing
     * between North Platform 2 and the main South Terminus, and uses boarding doors for the Train!
     */
    private fun moveActorFullMap(w: StationWorld, e: EscapeeActor, dest: Vector3, dt: Float, boost: Float): Boolean {
        val northOfTrack = e.pos.z < TrainLayout.NORTH_PLAT_START_Z
        val destNorthOfTrack = dest.z < TrainLayout.NORTH_PLAT_START_Z
        val inTrain = isInsideTrain(e.pos)
        val destInTrain = isInsideTrain(dest)

        // True 2D Grid A* Pathfinding across the 136m x 104m Terminus (actively routes around ruins & away from Hunter!)
        e.navTimer -= dt
        val goalMoved = e.navGoal == null || distXZ(e.navGoal!!, dest) > 2.2f
        if (e.navTimer <= 0f || goalMoved || e.navPath.isEmpty()) {
            val avoid = if (e.state == EscapeeAiState.FLEE) playerPos else null
            e.navPath = GothicPathfinder.findPath(e.pos, dest, avoid)
            e.navIdx = 0
            e.navGoal = dest
            e.navTimer = if (e.state == EscapeeAiState.FLEE) 0.42f else 0.85f
        }
        while (e.navIdx < e.navPath.lastIndex && distXZ(e.pos, e.navPath[e.navIdx]) < 1.15f) {
            e.navIdx++
        }
        val waypoint = e.navPath.getOrNull(e.navIdx) ?: dest

        val dx = waypoint.x - e.pos.x
        val dz = waypoint.z - e.pos.z
        val dist = sqrt(dx * dx + dz * dz)
        if (dist < 0.75f) return waypoint == dest

        val step = min(dist, e.spec.speed * boost * dt)
        val baseAng = atan2(dx.toDouble(), dz.toDouble())
        var bestPos = resolveMovement(w, e.pos, Vector3(e.pos.x + (dx / dist) * step, e.pos.y, e.pos.z + (dz / dist) * step))
        var bestMoveX = bestPos.x - e.pos.x
        var bestMoveZ = bestPos.z - e.pos.z
        var bestMoved = sqrt(bestMoveX * bestMoveX + bestMoveZ * bestMoveZ)

        // Multi-ray obstacle avoidance: if blocked by a wall/pillar, smoothly steer around it!
        if (bestMoved < step * 0.48f) {
            val probeAngles = doubleArrayOf(35.0, -35.0, 70.0, -70.0, 105.0, -105.0)
            for (deg in probeAngles) {
                val a = baseAng + Math.toRadians(deg)
                val cand = resolveMovement(w, e.pos, Vector3(e.pos.x + sin(a).toFloat() * step, e.pos.y, e.pos.z + cos(a).toFloat() * step))
                val mx = cand.x - e.pos.x
                val mz = cand.z - e.pos.z
                val moved = sqrt(mx * mx + mz * mz)
                if (moved > bestMoved + 0.005f) {
                    bestPos = cand
                    bestMoveX = mx
                    bestMoveZ = mz
                    bestMoved = moved
                    if (moved >= step * 0.85f) break
                }
            }
        }
        e.pos = bestPos
        // Stuck recovery: when the A* corridor waypoint is physically unreachable (pinned against a
        // kiosk/column corner and local ray steering cannot make progress for ~0.9s), drop that
        // waypoint and force a fresh path from the current position. Without this an agent can spin
        // in place at one cover corner for a minute and never reach its objective.
        if (dist > 0.8f && bestMoved < step * 0.40f) {
            e.navStuckTimer += dt
            if (e.navStuckTimer >= 0.9f) {
                e.navStuckTimer = 0f
                e.navTimer = 0f
                if (e.navIdx < e.navPath.lastIndex) e.navIdx++
            }
        } else {
            e.navStuckTimer = max(0f, e.navStuckTimer - dt * 2f)
        }
        // Face actual travel velocity, but only update from meaningful motion and slew the yaw
        // at a finite turn rate so a pinned/sliding actor never snaps/spins from sub-cm jitter.
        val moveLen2 = bestMoveX * bestMoveX + bestMoveZ * bestMoveZ
        if (moveLen2 > 0.0009f) {
            val targetYaw = Math.toDegrees(atan2(bestMoveX.toDouble(), bestMoveZ.toDouble())).toFloat()
            e.yaw = steerYaw(e.yaw, targetYaw, 720f, dt)
        } else if (dist > 0.9f) {
            val targetYaw = Math.toDegrees(atan2(dx.toDouble(), dz.toDouble())).toFloat()
            e.yaw = steerYaw(e.yaw, targetYaw, 430f, dt)
        }
        // Arrived / near the interaction point: hold the last facing; decode/chair logic owns it.
        e.walkPhase += dt * 8.4f * boost
        return false
    }

    private fun syncEscapeeVisual(e: EscapeeActor) {
        if (e.state == EscapeeAiState.ELIMINATED) {
            if (e.launching) {
                e.launchY += 16.5f * 0.016f
                e.yaw = wrapDeg(e.yaw + 14f)
                e.root.components[TransformComponent::class.java]?.apply {
                    setPosition(Vector3(e.pos.x, e.pos.y + e.launchY, e.pos.z))
                    setEulerAngles(EulerAngles(-12f, e.yaw, 0f))
                }
                if (e.launchY > 22f) {
                    e.launching = false
                    e.root.enabled = false
                }
                return
            }
            e.root.enabled = false
            return
        }
        // Root pivot is at the character's feet. A downed body is pitched ~88° about X so it lies
        // flat; the +0.16 lift keeps the low/front side of the rotated body above the floor plane
        // (the old -0.42 drop sank the whole lying body under the ground -> "the survivor vanished").
        val yDrop = when (e.state) {
            EscapeeAiState.DOWNED -> 0.16f
            EscapeeAiState.HEAL_SELF -> -0.28f
            else -> 0f
        }
        val vaultArcY = if (e.vaultTimer > 0f) {
            val vp = (1f - e.vaultTimer / 0.65f).coerceIn(0f, 1f)
            sin(vp * 3.14159f) * 0.92f
        } else 0f
        val injuredLimp = if (e.health == HealthState.INJURED && e.state != EscapeeAiState.CHAIRED) sin(e.walkPhase) * 9f else 0f
        val pitchLean = when {
            e.vaultTimer > 0f -> 34f
            e.state == EscapeeAiState.DOWNED -> 88f
            // Draped face-down over the Hunter's shoulder while carried.
            e.state == EscapeeAiState.CARRIED -> 74f
            e.state == EscapeeAiState.CHAIRED -> 10f
            e.state == EscapeeAiState.FLEE -> if (e.health == HealthState.INJURED) 24f else 17f
            e.state == EscapeeAiState.DECODE_CIPHER || e.state == EscapeeAiState.OPEN_GATE || e.state == EscapeeAiState.RESCUE -> 22f
            e.state == EscapeeAiState.HEAL_SELF -> 28f
            else -> if (e.health == HealthState.INJURED) 16f else 4f
        }
        e.root.components[TransformComponent::class.java]?.apply {
            setPosition(Vector3(e.pos.x, e.pos.y + yDrop + vaultArcY, e.pos.z))
            setEulerAngles(EulerAngles(pitchLean, e.yaw, injuredLimp))
        }

        val moving = e.state == EscapeeAiState.DECODE_CIPHER ||
            e.state == EscapeeAiState.OPEN_GATE ||
            e.state == EscapeeAiState.FLEE ||
            e.state == EscapeeAiState.MOVE_RESCUE
        val swing = when {
            e.vaultTimer > 0f -> 58f
            e.state == EscapeeAiState.CHAIRED -> -72f
            e.state == EscapeeAiState.DOWNED -> sin(elapsed * 4.5f) * 14f
            moving -> sin(e.walkPhase) * (if (e.health == HealthState.INJURED) 28f else 38f)
            else -> 0f
        }
        val leftArmPitch = when {
            e.vaultTimer > 0f -> -65f
            e.state == EscapeeAiState.CHAIRED -> -35f + sin(elapsed * 9.5f) * 18f
            e.state == EscapeeAiState.DOWNED -> -110f + sin(elapsed * 4.5f) * 28f
            e.health == HealthState.INJURED -> -48f
            e.state == EscapeeAiState.DECODE_CIPHER || e.state == EscapeeAiState.OPEN_GATE || e.state == EscapeeAiState.RESCUE || e.state == EscapeeAiState.HEAL_SELF -> -58f + sin(elapsed * 11f) * 24f
            else -> -swing * 0.90f
        }
        val rightArmPitch = when {
            e.vaultTimer > 0f -> -65f
            e.state == EscapeeAiState.CHAIRED -> -35f - sin(elapsed * 9.5f) * 18f
            e.state == EscapeeAiState.DOWNED -> -110f - sin(elapsed * 4.5f) * 28f
            e.state == EscapeeAiState.DECODE_CIPHER || e.state == EscapeeAiState.OPEN_GATE || e.state == EscapeeAiState.RESCUE || e.state == EscapeeAiState.HEAL_SELF -> -58f - sin(elapsed * 11f) * 24f
            else -> swing * 0.90f
        }
        val headYaw = if (e.state == EscapeeAiState.CHAIRED) sin(elapsed * 7.5f) * 22f else 0f
        e.head.components[TransformComponent::class.java]?.setEulerAngles(EulerAngles(0f, headYaw, 0f))
        e.leftLeg.components[TransformComponent::class.java]?.setEulerAngles(EulerAngles(swing, 0f, 0f))
        e.rightLeg.components[TransformComponent::class.java]?.setEulerAngles(EulerAngles(-swing, 0f, 0f))
        e.leftArm.components[TransformComponent::class.java]?.setEulerAngles(EulerAngles(leftArmPitch, 0f, 0f))
        e.rightArm.components[TransformComponent::class.java]?.setEulerAngles(EulerAngles(rightArmPitch, 0f, 0f))

        val showMarker = e.beingGazed || e.health == HealthState.DOWNED || e.health == HealthState.INJURED
        e.marker.enabled = showMarker
        if (e.marker.enabled) {
            e.markerMaterial.setBaseColor(
                when {
                    e.health == HealthState.DOWNED -> GothicPalette.SIGNAL_RED
                    e.health == HealthState.INJURED -> GothicPalette.FIREBOX
                    else -> GothicPalette.GASLIGHT
                }
            )
        }
        e.auraPillar.enabled = e.revealTimer > 0f || e.state == EscapeeAiState.CHAIRED
    }

    // --------------------------------------------------- VFX, Trails & Audio

    private fun spawnFootprint(w: StationWorld, pos: Vector3, yaw: Float) {
        val fp = w.footprints[footprintCursor % w.footprints.size]
        footprintCursor++
        fp.life = fp.maxLife
        val floorY = if (isInsideTrain(pos)) TrainLayout.CAR_FLOOR_Y + 0.065f else 0.055f
        fp.transform.setPosition(Vector3(pos.x, floorY, pos.z))
        fp.transform.setEulerAngles(EulerAngles(0f, yaw, 0f))
        fp.entity.enabled = true
    }

    private fun triggerNoiseAlert(w: StationWorld, pos: Vector3, message: String) {
        val beacon = w.noiseBeacons[noiseCursor % w.noiseBeacons.size]
        noiseCursor++
        beacon.pos = pos
        beacon.life = beacon.maxLife
        beacon.transform.setPosition(Vector3(pos.x, 2.35f, pos.z))
        beacon.entity.enabled = true
        playSoundAt(GothicSfx.CALIBRATION_ALARM, pos, 0.92f)
        flash(message)
    }

    private fun updateChaseTension(w: StationWorld) {
        if (phase != RoundPhase.HUNT) {
            GothicAudioEngine.tensionLevel = 0f
            hud.chaseTension = 0f
            return
        }
        val nearest = w.escapees
            .filter { it.health == HealthState.HEALTHY || it.health == HealthState.INJURED }
            .minOfOrNull { distXZ(playerPos, it.pos) } ?: 99f
        val t = ((14.0f - nearest) / 11.0f).coerceIn(0f, 1f)
        GothicAudioEngine.tensionLevel = t
        hud.chaseTension = t
    }

    private fun updatePropsVisual(w: StationWorld, dt: Float) {
        // Animate active Cipher Machines shaking & sparking as progress rises!
        for (c in w.ciphers) {
            if (!c.completed && c.progress > 0.01f) {
                val freq = 10f + c.progress * 26f
                val wob = sin(elapsed * freq) * (1.2f + c.progress * 2.8f)
                c.root.components[TransformComponent::class.java]?.setEulerAngles(EulerAngles(wob * 0.5f, 0f, wob))
            } else {
                c.root.components[TransformComponent::class.java]?.setEulerAngles(EulerAngles(0f, 0f, 0f))
            }
        }

        // Animate outdoor wooden pallets slamming flat!
        for (pl in w.pallets) {
            if (pl.broken) continue
            val target = if (pl.dropped) 1f else 0f
            if (abs(pl.dropAnim - target) > 0.01f) {
                pl.dropAnim += (target - pl.dropAnim) * min(1f, dt * 12f)
                pl.root.components[TransformComponent::class.java]?.setEulerAngles(
                    EulerAngles(pl.dropAnim * 84f, pl.spec.yawDeg, 0f)
                )
            }
        }

        // Animate Car 2 Trolley
        val targetSlide = if (w.trolley.blocked) 1f else 0f
        w.trolley.slideAmount += (targetSlide - w.trolley.slideAmount) * min(1f, dt * 6f)
        val trolleyZ = TrainLayout.TROLLEY_OPEN_Z + (TrainLayout.TROLLEY_BLOCKED_Z - TrainLayout.TROLLEY_OPEN_Z) * w.trolley.slideAmount
        w.trolley.root.components[TransformComponent::class.java]?.apply {
            setPosition(Vector3(TrainLayout.TROLLEY_X, TrainLayout.CAR_FLOOR_Y, trolleyZ))
            setEulerAngles(EulerAngles(0f, w.trolley.slideAmount * 76f, 0f))
        }

        // Update 5 Cipher Machine decode bars & top beacons
        for (c in w.ciphers) {
            c.decodeBar.enabled = c.progress > 0.01f && !c.completed
            if (c.decodeBar.enabled) {
                c.decodeBar.components[TransformComponent::class.java]?.setScaleVector(
                    Vector3(0.12f, 0.12f + c.progress * 1.35f, 0.12f)
                )
                c.decodeMat.setBaseColor(if (c.progress > 0.7f) GothicPalette.FIREBOX else GothicPalette.GASLIGHT)
            }
        }
    }

    private fun updateAtmosphereAndVfx(w: StationWorld, dt: Float) {
        // Dynamic Identity V Chase Heartbeat (audio + left-hand haptic pulse when closing in!)
        val nearestActiveDist = w.escapees
            .filter { it.health == HealthState.HEALTHY || it.health == HealthState.INJURED }
            .minOfOrNull { distXZ(playerPos, it.pos) } ?: 99f
        if (nearestActiveDist < 12.5f && hud.carryingName == null) {
            val intensity = ((12.5f - nearestActiveDist) / 10.5f).coerceIn(0.15f, 1f)
            heartbeatTimer -= dt
            if (heartbeatTimer <= 0f) {
                heartbeatTimer = (1.05f - intensity * 0.62f).coerceIn(0.40f, 1.05f)
                GothicAudioEngine.playUi(GothicSfx.HEARTBEAT, 0.28f + intensity * 0.44f)
                GothicHaptics.heartbeat(intensity)
            }
        } else {
            heartbeatTimer = 0.2f
        }

        // Gaze lock 50% tactile tick
        if (hud.gazeOnTarget && hud.gazePressure >= 0.48f) {
            if (!gazeTicked) {
                gazeTicked = true
                GothicHaptics.gazeLockTick()
            }
        } else if (hud.gazePressure < 0.2f) {
            gazeTicked = false
        }

        if (lanternPulseTimer > 0f) {
            val progress = 1f - (lanternPulseTimer / 0.80f)
            w.lanternPulseHalo.enabled = true
            val radius = 0.35f + progress * 7.5f
            val lc = TrackingRig.leftController
            val haloPos = if (lc != null) toStationPos(lc.position) else stationHeadPos
            w.lanternPulseHalo.components[TransformComponent::class.java]?.apply {
                setPosition(haloPos)
                setScaleVector(Vector3(radius, radius * 0.65f, radius))
            }
        } else {
            // single-light mobile-VR PBR
            w.lanternPulseHalo.enabled = false
        }

        for (fp in w.footprints) {
            if (fp.life <= 0f) continue
            fp.life -= dt
            if (fp.life <= 0f) fp.entity.enabled = false
            else {
                val frac = (fp.life / fp.maxLife).coerceIn(0.15f, 1f)
                fp.transform.setScaleVector(Vector3(0.18f * frac, 0.012f, 0.36f * frac))
            }
        }

        for (nb in w.noiseBeacons) {
            if (nb.life <= 0f) continue
            nb.life -= dt
            if (nb.life <= 0f) nb.entity.enabled = false
            else {
                val pulse = 0.28f + sin(elapsed * 14f) * 0.12f
                nb.transform.setScaleVector(Vector3(pulse, 4.5f, pulse))
            }
        }

        for (p in w.vfxParticles) {
            if (p.life <= 0f) continue
            p.life -= dt
            if (p.life <= 0f) { p.entity.enabled = false; continue }
            p.vel = Vector3(p.vel.x, p.vel.y + p.gravity * dt, p.vel.z)
            p.pos = p.pos + p.vel * dt
            val frac = (p.life / p.maxLife).coerceIn(0f, 1f)
            val s = p.baseScale * (0.35f + 0.65f * frac)
            p.transform.setPosition(p.pos)
            p.transform.setScaleVector(Vector3(s, s, s))
        }

        val hiPos = when {
            gazeTargetChair != null -> Vector3(gazeTargetChair!!.spec.pos.x, gazeTargetChair!!.spec.pos.y + 1.45f, gazeTargetChair!!.spec.pos.z)
            gazeTargetEscapee != null -> Vector3(gazeTargetEscapee!!.pos.x, gazeTargetEscapee!!.pos.y + 0.12f, gazeTargetEscapee!!.pos.z)
            gazeTargetPallet != null -> Vector3(gazeTargetPallet!!.spec.pos.x, 0.55f, gazeTargetPallet!!.spec.pos.z)
            gazeTargetTrolley -> Vector3(TrainLayout.TROLLEY_X, 1.38f, TrainLayout.TRACK_Z)
            else -> null
        }
        if (hiPos != null) {
            w.interactHighlight.enabled = true
            val pulse = 0.26f + hud.gazePressure * 0.28f
            w.interactHighlight.components[TransformComponent::class.java]?.apply {
                setPosition(hiPos)
                setScaleVector(Vector3(pulse, 0.045f, pulse))
            }
            w.interactHighlightMat.setBaseColor(
                if (gazeTargetEscapee != null || gazeTargetChair != null) GothicPalette.SIGNAL_RED else GothicPalette.GASLIGHT
            )
        } else {
            w.interactHighlight.enabled = false
        }
    }

    private fun spawnBurst(w: StationWorld, origin: Vector3, color: Color4, count: Int, speed: Float, life: Float, scale: Float, gravity: Float) {
        var spawned = 0
        for (p in w.vfxParticles) {
            if (p.life > 0f) continue
            val angle = (spawned.toFloat() / max(1, count)) * 6.28318f + elapsed
            val elev = 0.35f + (spawned % 3) * 0.28f
            p.pos = origin
            p.vel = Vector3(cos(angle) * speed, elev * speed, sin(angle) * speed)
            p.life = life
            p.maxLife = life
            p.baseScale = scale
            p.gravity = gravity
            p.material.setBaseColor(color)
            p.entity.enabled = true
            spawned++
            if (spawned >= count) break
        }
    }

    private fun playSoundAt(sfx: GothicSfx, pos: Vector3, volume: Float = 0.85f) {
        val right = stationHeadRot.rotateVector(Vector3(1f, 0f, 0f))
        GothicAudioEngine.playSpatial(sfx, pos, stationHeadPos, right, volume, maxDist = 48f)
    }

    private fun animateSteam(w: StationWorld) {
        for (c in w.steamClouds) {
            val t = (elapsed * 0.28f + c.phase) % 1f
            val y = c.sourceOffset.y + t * 4.2f
            val x = c.sourceOffset.x + sin((elapsed + c.phase * 7f).toDouble()).toFloat() * 0.35f * t
            val s = 0.35f + t * 1.45f
            c.transform.setPosition(Vector3(x, y, c.sourceOffset.z))
            c.transform.setScaleVector(Vector3(s, s * 0.8f, s))
            c.opacity.opacity = (0.28f * (1f - t)).coerceIn(0.02f, 0.28f)
        }
    }

    private fun computeAimHit(w: StationWorld): AimHit {
        val attackRange = if (presenceTier() >= 1) 4.65f else 4.10f
        var bestEsc: EscapeeActor? = null
        var bestDist = Float.MAX_VALUE
        for (e in w.escapees) {
            if (e.state == EscapeeAiState.CHAIRED || e.state == EscapeeAiState.ELIMINATED || e.state == EscapeeAiState.CARRIED) continue
            val d = rayConeDistance(aimOrigin, aimDir, Vector3(e.pos.x, e.pos.y + 1.1f, e.pos.z), attackRange, 17f)
            if (d < bestDist) { bestDist = d; bestEsc = e }
        }
        val palHit = w.pallets.firstOrNull {
            it.dropped && !it.broken && rayConeDistance(aimOrigin, aimDir, Vector3(it.spec.pos.x, 0.45f, it.spec.pos.z), 4.0f, 20f) < 4.0f
        }
        val trolleyHit = w.trolley.blocked &&
            rayConeDistance(aimOrigin, aimDir, Vector3(TrainLayout.TROLLEY_X, 0.85f, TrainLayout.TRACK_Z), 4.2f, 20f) < 4.2f
        return AimHit(bestEsc, palHit, trolleyHit)
    }

    private fun refreshHud(w: StationWorld) {
        if (flashTimer > 0f) flashTimer = max(0f, flashTimer - 0.016f)

        val remain = max(0f, TrainLayout.ROUND_TIME_LIMIT_SECONDS - roundTime).toInt()
        hud.zoneName = TrainLayout.zoneNameFor(playerPos)
        hud.timerText = "%02d:%02d".format(remain / 60, remain % 60)
        hud.eliminated = w.escapees.count { it.health == HealthState.ELIMINATED }
        hud.chaired = w.escapees.count { it.health == HealthState.CHAIRED }
        hud.ciphersDone = w.ciphers.count { it.completed }
        hud.gatesPowered = gatesPowered
        hud.maxGateProgress = w.exitGates.maxOfOrNull { it.progress } ?: 0f
        hud.presence = presence
        hud.presenceTier = presenceTier()
        hud.detentionActive = detentionTimer > 0f
        hud.detentionSecs = detentionTimer.toInt()
        hud.bladeWipeTimer = bladeWipeTimer
        hud.hunterStunTimer = hunterStunTimer
        hud.redFlashAlpha = redFlashAlpha
        hud.eventBanner = eventBanner

        hud.survivorCards = w.escapees.map { e ->
            SurvivorHudCard(
                id = e.spec.id,
                name = e.spec.displayName,
                role = e.spec.roleTag,
                health = e.health,
                chairProgress = e.chairProgress,
                carryingKey = false,
                beingChased = (e.health == HealthState.HEALTHY || e.health == HealthState.INJURED) && distXZ(playerPos, e.pos) < 12.0f,
            )
        }

        // 5-District Tactical Radar
        hud.playerDistrictIdx = TrainLayout.districtIndexFor(playerPos)
        val escCounts = intArrayOf(0, 0, 0, 0, 0)
        for (e in w.escapees) {
            if (e.state == EscapeeAiState.ELIMINATED || e.state == EscapeeAiState.CARRIED) continue
            val di = TrainLayout.districtIndexFor(e.pos)
            if (di in 0..4) escCounts[di]++
        }
        // Only publish new arrays when content actually changes so Compose does not recompute the
        // district radar on every animation frame due to fresh array identity.
        if (!hud.districtEscCounts.contentEquals(escCounts)) hud.districtEscCounts = escCounts

        val cFlags = booleanArrayOf(false, false, false, false, false)
        for (c in w.ciphers) {
            if (!c.completed) {
                val di = TrainLayout.districtIndexFor(c.pos)
                if (di in 0..4) cFlags[di] = true
            }
        }
        if (!hud.districtCipherFlags.contentEquals(cFlags)) hud.districtCipherFlags = cFlags
        hud.lanternPulseReady = lanternPulseCooldown <= 0f
        hud.dashReady = dashCooldown <= 0f

        // Priority Tactical Route Compass
        val activeNoise = w.noiseBeacons.firstOrNull { it.life > 0f }
        val carried = carrying
        if (carried != null) {
            // While carrying, route the compass along the baked A* graph to the shortest-reachable
            // free chair so the player is guided around the solid train belt / car walls to a door.
            val carryRoute = updateCarryCompassRoute(w)
            if (carryRoute != null) {
                hud.routeLabel = "${carryRoute.first.spec.name} · ${carryRoute.third.toInt()}m"
                hud.routeBearingDeg = computeBearingDeg(carryRoute.second)
            } else {
                hud.routeLabel = ""
                hud.routeBearingDeg = null
            }
        } else {
            val routeTarget: Pair<String, Vector3>? = when {
                activeNoise != null -> "爆点警报" to activeNoise.pos
                gatesPowered -> {
                    val g = w.exitGates.maxByOrNull { it.progress } ?: w.exitGates.first()
                    "${g.spec.name} ${(g.progress * 100).toInt()}%" to g.spec.pos
                }
                w.escapees.any { it.state == EscapeeAiState.DOWNED } -> {
                    val d = w.escapees.first { it.state == EscapeeAiState.DOWNED }
                    "倒地·${d.spec.displayName}" to d.pos
                }
                else -> w.escapees
                    .filter { it.health == HealthState.HEALTHY || it.health == HealthState.INJURED }
                    .minByOrNull { distXZ(playerPos, it.pos) }
                    ?.let { "追击·${it.spec.displayName}" to it.pos }
            }
            if (routeTarget != null) {
                val dist = distXZ(playerPos, routeTarget.second)
                hud.routeLabel = "${routeTarget.first} (${dist.toInt()}m)"
                hud.routeBearingDeg = computeBearingDeg(routeTarget.second)
            } else {
                hud.routeLabel = ""
                hud.routeBearingDeg = null
            }
        }

        hud.prompt = when {
            hunterStunTimer > 0f -> "💥 被木板砸晕！恢复后注视木板踩碎！"
            bladeWipeTimer > 0f -> "🔪 擦刀硬直中… 追踪地面红色血迹紧咬猎物！"
            flashTimer > 0f -> flashPrompt
            carrying != null -> "已扛起 ${carrying!!.spec.displayName}（挣扎 ${(hud.carryStruggle * 100).toInt()}%）：沿顶部指南针绕开火车车厢，把人押到狂欢椅！"
            gatesPowered -> "🔥 电闸大门已通电！守住【南大门】与【西货运大门】，挽留一刀斩 (${detentionTimer.toInt()}s)！"
            else -> if (activeRightController == null && activeLeftController == null) {
                "左手捏合拖动：前后=沿视线前进/后退 · 左右轻拖=平移 · 横拖到最外侧=左右转身(停住可连转) · 右手捏合/挥臂=挥刀"
            } else {
                "左摇杆移动 · 右摇杆左右=转身 · 注视满圈自动攻击/踩板/牵起 · 左扳机红灯透视 · B键瞬闪"
            }
        }
    }

    /**
     * Chooses the free chair with the shortest A* path from the hunter and returns the currently
     * guided waypoint plus remaining path length. Recomputes the chair/path at ~1.3 Hz and advances
     * waypoints every frame so the compass stays smooth without running A* per frame.
     */
    private fun updateCarryCompassRoute(w: StationWorld): Triple<ChairActor, Vector3, Float>? {
        val free = w.chairs.filter { it.occupantId < 0 }
        if (free.isEmpty()) {
            carryRouteChairId = -1
            carryRoutePath = emptyList()
            return null
        }
        val cachedChair = free.firstOrNull { it.spec.id == carryRouteChairId }
        val cacheValid = cachedChair != null &&
            carryRouteRefreshAt > elapsed && carryRoutePath.isNotEmpty()
        if (!cacheValid && elapsed >= carryRouteNextAttemptAt) {
            // Rate-limit full chair-set A* searches; on failure back off instead of re-running the
            // whole set every animation frame while the player is carrying.
            carryRouteNextAttemptAt = elapsed + CARRY_ROUTE_RETRY_INTERVAL
            var best: ChairActor? = null
            var bestPath: List<Vector3> = emptyList()
            var bestLen = Float.MAX_VALUE
            for (ch in free) {
                val path = GothicPathfinder.findPath(playerPos, ch.spec.depositPos, null)
                if (path.isEmpty()) continue
                val len = pathLengthFrom(playerPos, path, ch.spec.depositPos)
                if (len < bestLen) {
                    bestLen = len
                    best = ch
                    bestPath = path
                }
            }
            if (best != null) {
                carryRouteChairId = best.spec.id
                carryRoutePath = bestPath
                carryRouteIdx = 0
                carryRouteRefreshAt = elapsed + CARRY_ROUTE_REFRESH_INTERVAL
            } else {
                carryRouteChairId = -1
                carryRoutePath = emptyList()
            }
        }
        val chair = free.firstOrNull { it.spec.id == carryRouteChairId } ?: return null
        val path = carryRoutePath
        while (carryRouteIdx < path.lastIndex && distXZ(playerPos, path[carryRouteIdx]) < 1.25f) {
            carryRouteIdx++
        }
        val aim = path.getOrNull(carryRouteIdx) ?: chair.spec.depositPos
        val remaining = pathLengthFrom(playerPos, path.drop(carryRouteIdx), chair.spec.depositPos)
        return Triple(chair, aim, remaining)
    }

    /**
     * Distance/count light LOD for the static point lights. The stereo forward renderer otherwise
     * evaluates every enabled light on every fragment; distant landmark pools do not contribute to
     * the first-person view, so keep only the closest [LIGHT_LOD_MAX_ACTIVE] within range. Runs at
     * ~5 Hz and only touches Entity.enabled when the target state actually changes.
     */
    private fun updateLightLod(w: StationWorld, dt: Float) {
        // The head fill follows the HMD every frame (must run before the LOD re-evaluation throttle).
        w.hunterFillLight.components[TransformComponent::class.java]?.setPosition(stationHeadPos)
        lightLodTimer -= dt
        if (lightLodTimer > 0f) return
        lightLodTimer = LIGHT_LOD_INTERVAL
        val lights = w.staticLights
        if (lights.isEmpty()) return

        val order = lights.indices.sortedBy { distXZ(playerPos, lights[it].first) }
        val active = BooleanArray(lights.size)
        for (rank in 0 until minOf(LIGHT_LOD_MAX_ACTIVE, order.size)) {
            val idx = order[rank]
            if (distXZ(playerPos, lights[idx].first) <= LIGHT_LOD_KEEP_DISTANCE) active[idx] = true
        }
        for (i in lights.indices) {
            val entity = lights[i].second
            if (entity.enabled != active[i]) entity.enabled = active[i]
        }
    }

    private fun pathLengthFrom(from: Vector3, path: List<Vector3>, goal: Vector3): Float {
        var len = 0f
        var px = from.x
        var pz = from.z
        for (p in path) {
            len += sqrt((p.x - px) * (p.x - px) + (p.z - pz) * (p.z - pz))
            px = p.x
            pz = p.z
        }
        len += sqrt((goal.x - px) * (goal.x - px) + (goal.z - pz) * (goal.z - pz))
        return len
    }

    private fun computeBearingDeg(target: Vector3): Float {
        val fwd = stationHeadRot.rotateVector(Vector3(0f, 0f, -1f))
        val fLen = sqrt(fwd.x * fwd.x + fwd.z * fwd.z).coerceAtLeast(0.001f)
        val fx = fwd.x / fLen
        val fz = fwd.z / fLen
        val dx = target.x - playerPos.x
        val dz = target.z - playerPos.z
        val dLen = sqrt(dx * dx + dz * dz).coerceAtLeast(0.001f)
        val tx = dx / dLen
        val tz = dz / dLen
        val dot = (fx * tx + fz * tz).coerceIn(-1f, 1f)
        val cross = fx * tz - fz * tx
        return Math.toDegrees(atan2(cross.toDouble(), dot.toDouble())).toFloat()
    }

    private fun flash(msg: String) {
        flashPrompt = msg
        flashTimer = 3.2f
    }

    private fun rayConeDistance(origin: Vector3, dir: Vector3, point: Vector3, maxDist: Float, maxDeg: Float): Float {
        val to = point - origin
        val dist = to.length()
        if (dist < 0.15f || dist > maxDist) return Float.MAX_VALUE
        val cosAngle = Vector3.dot(dir, to / dist)
        val minCos = cos(Math.toRadians(maxDeg.toDouble())).toFloat()
        return if (cosAngle >= minCos) dist else Float.MAX_VALUE
    }

    private fun distXZ(a: Vector3, b: Vector3): Float {
        val dx = a.x - b.x
        val dz = a.z - b.z
        return sqrt(dx * dx + dz * dz)
    }

    private fun wrapDeg(deg: Float): Float {
        var d = deg % 360f
        if (d > 180f) d -= 360f
        if (d < -180f) d += 360f
        return d
    }

    /** Rotate [current] toward [target] along the shortest arc, capped at [maxDps] degrees/sec. */
    private fun steerYaw(current: Float, target: Float, maxDps: Float, dt: Float): Float {
        val delta = wrapDeg(target - current)
        val maxStep = maxDps * dt
        return wrapDeg(current + delta.coerceIn(-maxStep, maxStep))
    }
}
