package com.stationescape.gothic.game

import com.pico.spatial.core.ecs.DirectionalLightComponent
import com.pico.spatial.core.ecs.Entity
import com.pico.spatial.core.ecs.ModelComponent
import com.pico.spatial.core.ecs.OpacityControllerComponent
import com.pico.spatial.core.ecs.PointLightComponent
import com.pico.spatial.core.ecs.TransformComponent
import com.pico.spatial.core.ecs.resource.MeshResource
import com.pico.spatial.core.ecs.resource.UnlitMaterial
import com.pico.spatial.core.math.Color4
import com.pico.spatial.core.math.EulerAngles
import com.pico.spatial.core.math.Vector3

// Hunter head/eye fill light (warm, short range so its forward-renderer cost stays low).
private const val HEAD_FILL_INTENSITY = 42000f
private const val HEAD_FILL_RADIUS = 12.0f

enum class HealthState {
    HEALTHY,
    INJURED,
    DOWNED,
    CHAIRED,
    ELIMINATED,
}

enum class EscapeeAiState {
    DECODE_CIPHER,
    OPEN_GATE,
    TIP_PALLET,
    HIDE_BOOTH,
    FLEE,
    HEAL_SELF,
    MOVE_RESCUE,
    RESCUE,
    DOWNED,
    CARRIED,
    CHAIRED,
    ELIMINATED,
}

class CipherActor(
    val index: Int,
    val pos: Vector3,
    val name: String,
    val root: Entity,
    val beacon: Entity,
    val beaconMat: UnlitMaterial,
    val decodeBar: Entity,
    val decodeMat: UnlitMaterial,
) {
    var progress = 0f // 0..1 (1 = Decoded!)
    var completed = false
}

class ChairActor(
    val spec: ChairSpec,
    val root: Entity?,
    val progressBar: Entity,
    val progressMat: UnlitMaterial,
) {
    var occupantId = -1 // -1 = empty
}

class VaultWindowActor(
    val spec: VaultWindowSpec,
    val root: Entity,
    var cooldown: Float = 0f,
)

class PalletActor(
    val spec: PalletSpec,
    val root: Entity,
) {
    var dropped = false
    var broken = false
    var dropAnim = 0f // 0 = upright, 1 = slammed flat
}

class ExitGateActor(
    val spec: ExitGateSpec,
    val beacon: Entity,
    val beaconMat: UnlitMaterial,
) {
    var progress = 0f // 0..1 (1 = Gate Open -> Survivors Escape!)
    var opened = false
}

class TrolleyActor(val root: Entity) {
    var blocked = false
    var slideAmount = 0f
    var cooldown = 0f
}

class SteamValveActor(
    val wheel: Entity,
    val gaugeBar: Entity,
    val gaugeMaterial: UnlitMaterial,
) {
    var pressure = 0f
    var spinDeg = 0f
}

class EscapeeActor(
    val spec: EscapeeRoleSpec,
    val root: Entity,
    val leftLeg: Entity,
    val rightLeg: Entity,
    val leftArm: Entity,
    val rightArm: Entity,
    val head: Entity,
    val marker: Entity,
    val markerMaterial: UnlitMaterial,
    val auraPillar: Entity,
    val auraMaterial: UnlitMaterial,
) {
    var pos: Vector3 = TrainLayout.ESCAPEE_SPAWNS[spec.id]
    var yaw = 0f
    var health = HealthState.HEALTHY
    var state = EscapeeAiState.DECODE_CIPHER
    var targetCipherIndex = spec.id % TrainLayout.CIPHER_POSITIONS.size
    var targetGateIndex = spec.id % TrainLayout.EXIT_GATES.size
    var assignedChairId = -1
    var rescueTargetId = -1
    var hideSpotIndex = 0
    var fear = 0f
    var hitBoostTimer = 0f
    var rescueShieldTimer = 0f
    var fleeTimer = 0f
    var hideTimer = 0f
    var rescueTimer = 0f
    var rescueCooldown = 0f
    var chairProgress = 0f
    var chairCount = 0
    var selfHealProgress = 0f
    var struggleProgress = 0f
    var trailTimer = 0f
    var calibrationTimer = 5f
    var revealTimer = 0f
    var walkPhase = 0f
    var beingGazed = false
    var vaultTimer = 0f
    var vaultStart = Vector3.ZERO
    var vaultEnd = Vector3.ZERO
    var concealed = false
    var kiteWaypoint: Vector3? = null
    var navPath: List<Vector3> = emptyList()
    var navIdx: Int = 0
    var navTimer: Float = 0f
    var navGoal: Vector3? = null
    // Accumulates time spent physically pinned against cover while following a nav waypoint.
    var navStuckTimer: Float = 0f
    var launching: Boolean = false
    var launchY: Float = 0f
}

class SteamCloud(
    val transform: TransformComponent,
    val opacity: OpacityControllerComponent,
    val sourceOffset: Vector3,
    val phase: Float,
)

class VfxParticle(
    val entity: Entity,
    val transform: TransformComponent,
    val material: UnlitMaterial,
) {
    var pos = Vector3.ZERO
    var vel = Vector3.ZERO
    var life = 0f
    var maxLife = 0.45f
    var baseScale = 0.06f
    var gravity = -2.2f
}

class FootprintMark(
    val entity: Entity,
    val transform: TransformComponent,
    val material: UnlitMaterial,
) {
    var life = 0f
    var maxLife = 10.0f
}

class NoiseAlertBeacon(
    val entity: Entity,
    val transform: TransformComponent,
    val material: UnlitMaterial,
) {
    var pos = Vector3.ZERO
    var life = 0f
    var maxLife = 4.5f
}

class StationWorld(
    val root: Entity,
    val ciphers: List<CipherActor>,
    val chairs: List<ChairActor>,
    val pallets: List<PalletActor>,
    val vaultWindows: List<VaultWindowActor>,
    val exitGates: List<ExitGateActor>,
    val trolley: TrolleyActor,
    val steamValve: SteamValveActor,
    val escapees: List<EscapeeActor>,
    val steamClouds: List<SteamCloud>,
    val rightHandPunch: Entity,
    val leftHandLantern: Entity,
    val lanternLight: PointLightComponent,
    val hunterFillLight: Entity,
    val lanternPulseHalo: Entity,
    val fireboxLight: PointLightComponent,
    val carriageLightEntity: Entity,
    // Static real-time point lights with their fixed positions, used by the engine for
    // distance/count light LOD so lights far from the HMD do not cost fragment shading.
    val staticLights: List<Pair<Vector3, Entity>>,
    val interactHighlight: Entity,
    val interactHighlightMat: UnlitMaterial,
    val redStain: Entity,
    val slashArc: Entity,
    val slashArcMat: UnlitMaterial,
    val footprints: List<FootprintMark>,
    val noiseBeacons: List<NoiseAlertBeacon>,
    val vfxParticles: List<VfxParticle>,
    val handCursor: Entity,
    private val ownedMaterials: List<UnlitMaterial>,
    private val ownedMeshes: List<MeshResource>,
) {
    fun dispose() {
        root.destroy(true)
        ownedMaterials.forEach { it.close() }
        ownedMeshes.forEach { it.close() }
    }
}

internal object StationWorldFactory {
    // Entities created through addPointLight during the current build; cleared on every build.
    private val staticLightRegistry = mutableListOf<Pair<Vector3, Entity>>()

    fun build(assets: AssetLoader): StationWorld {
        staticLightRegistry.clear()
        val root = Entity()
        ensureTransform(root)

        val materials = mutableListOf<UnlitMaterial>()
        val meshes = mutableListOf<MeshResource>()
        val sphereMesh = MeshResource.createSphere(0.5f).also(meshes::add)
        val boxMesh = MeshResource.createBox(Vector3(1f, 1f, 1f)).also(meshes::add)

        fun unlit(color: Color4): UnlitMaterial =
            UnlitMaterial.create().apply { setBaseColor(color) }.also(materials::add)

        // 1. Full 76m x 58m Gothic Terminus (Hall + Platform + 4 Carriages + Full 5-District Expansion!)
        root.addChild(assets.take("sky_dome"))
        root.addChild(assets.take("hall"))
        // hall_glass skipped on mobile VR to eliminate full-viewport alpha overdraw
        root.addChild(assets.take("platform"))
        root.addChild(assets.take("carriages"))
        root.addChild(assets.take("expansion"))

        // 2. AAA Identity V Gothic Chiaroscuro Lighting (Crisp silver moonlight + twilight bounce + rich golden gaslight pools across ALL 7 districts!)
        addDirectionalLight(root, Color4(0.68f, 0.78f, 0.94f, 1f), 5400f, EulerAngles(-48f, -35f, 0f))
        addDirectionalLight(root, Color4(0.42f, 0.48f, 0.64f, 1f), 2400f, EulerAngles(-22f, 145f, 0f))
        // Grand Hall & Platform 1 warm golden chandelier & gaslight pools
        addPointLight(root, Vector3(0.0f, 5.2f, 1.5f), GothicPalette.GASLIGHT, 32000f, 28.0f)
        addPointLight(root, Vector3(0.0f, 4.2f, -11.5f), GothicPalette.GASLIGHT, 28000f, 26.0f)
        // Outer Districts rich warm gaslight landmarks (West Yard, Coal Foundry, East Courtyard, Cemetery, North Railyard, South Plaza)
        addPointLight(root, Vector3(-24.0f, 5.2f, -5.0f), GothicPalette.GASLIGHT, 30000f, 28.0f)
        addPointLight(root, Vector3(-50.0f, 5.5f, -8.0f), GothicPalette.FIREBOX, 34000f, 32.0f)
        addPointLight(root, Vector3(23.0f, 5.2f, -6.0f), GothicPalette.GASLIGHT, 30000f, 28.0f)
        addPointLight(root, Vector3(50.0f, 5.5f, -4.0f), GothicPalette.MOONLIGHT, 28000f, 32.0f)
        addPointLight(root, Vector3(4.0f, 5.5f, -38.0f), GothicPalette.GASLIGHT, 32000f, 32.0f)
        addPointLight(root, Vector3(0.0f, 6.2f, 24.0f), GothicPalette.GASLIGHT, 36000f, 34.0f)
        val carriageLightEntity = Entity()
        ensureTransform(carriageLightEntity).setPosition(Vector3(TrainLayout.PLAYER_START_X, 3.2f, TrainLayout.PLAYER_START_Z))
        carriageLightEntity.enabled = false
        val fireboxLight = PointLightComponent(GothicPalette.FIREBOX, 0f, 1.0f)

        // 3. Five Victorian Telegraph Cipher Machines across all 5 Districts!
        val ciphers = TrainLayout.CIPHER_POSITIONS.mapIndexed { idx, pos ->
            val cRoot = Entity()
            ensureTransform(cRoot).setPosition(pos)
            cRoot.addChild(assets.clone("cipher_machine"))

            val bMat = unlit(Color4(0.45f, 0.78f, 1.0f, 0.92f))
            val beacon = Entity()
            beacon.components.set(ModelComponent(boxMesh, bMat))
            ensureTransform(beacon).apply {
                setPosition(Vector3(0f, 6.5f, -0.10f))
                setScaleVector(Vector3(0.14f, 6.8f, 0.14f))
            }
            cRoot.addChild(beacon)

            val dMat = unlit(GothicPalette.GASLIGHT)
            val dBar = Entity()
            dBar.components.set(ModelComponent(boxMesh, dMat))
            ensureTransform(dBar).apply {
                setPosition(Vector3(0f, 2.20f, 0.35f))
                setScaleVector(Vector3(0.10f, 0.10f, 0.10f))
            }
            dBar.enabled = false
            cRoot.addChild(dBar)

            root.addChild(cRoot)
            CipherActor(idx, pos, TrainLayout.CIPHER_NAMES[idx], cRoot, beacon, bMat, dBar, dMat)
        }

        // 4. Five Identity V Rocket Chairs across all 5 Districts!
        val chairs = TrainLayout.CHAIR_SPECS.map { spec ->
            val cRoot = if (!spec.isBuiltInVault) {
                assets.clone("rocket_chair").also { ent ->
                    ensureTransform(ent).apply {
                        setPosition(spec.pos)
                        setEulerAngles(EulerAngles(0f, spec.yawDeg, 0f))
                    }
                    root.addChild(ent)
                }
            } else null

            val pMat = unlit(GothicPalette.SIGNAL_RED)
            val pBar = Entity()
            pBar.components.set(ModelComponent(boxMesh, pMat))
            ensureTransform(pBar).apply {
                setPosition(Vector3(spec.pos.x, spec.pos.y + 2.35f, spec.pos.z))
                setScaleVector(Vector3(0.14f, 0.14f, 0.14f))
            }
            pBar.enabled = false
            root.addChild(pBar)
            ChairActor(spec, cRoot, pBar, pMat)
        }

        // 5. Five Outdoor Interactive Wooden Pallets!
        val pallets = TrainLayout.PALLET_SPECS.map { spec ->
            val pRoot = assets.clone("pallet_board")
            ensureTransform(pRoot).apply {
                setPosition(spec.pos)
                setEulerAngles(EulerAngles(0f, spec.yawDeg, 0f))
            }
            root.addChild(pRoot)
            PalletActor(spec, pRoot)
        }

        // 5b. Four Gothic Vault Windows (板窗博弈花窗!)
        val vaultWindows = TrainLayout.VAULT_WINDOWS.map { spec ->
            val vRoot = Entity()
            ensureTransform(vRoot).apply {
                setPosition(spec.pos)
                setEulerAngles(EulerAngles(0f, spec.yawDeg, 0f))
            }
            vRoot.addChild(assets.clone("vault_window"))
            root.addChild(vRoot)
            VaultWindowActor(spec, vRoot)
        }

        // 6. Two Powered Exit Gate Beacons (South Grand Gate & West Freight Gate)
        val exitGates = TrainLayout.EXIT_GATES.map { spec ->
            val gMat = unlit(GothicPalette.SIGNAL_RED)
            val gBeacon = Entity()
            gBeacon.components.set(ModelComponent(sphereMesh, gMat))
            ensureTransform(gBeacon).apply {
                setPosition(Vector3(spec.pos.x, 4.95f, spec.pos.z))
                setScaleVector(Vector3(0.45f, 0.45f, 0.45f))
            }
            gBeacon.enabled = false
            root.addChild(gBeacon)
            ExitGateActor(spec, gBeacon, gMat)
        }

        // 7. Car 2 Interactive Dining Service Trolley (6th Pallet!)
        val trolleyRoot = assets.take("dining_trolley")
        ensureTransform(trolleyRoot).setPosition(
            Vector3(TrainLayout.TROLLEY_X, TrainLayout.CAR_FLOOR_Y, TrainLayout.TROLLEY_OPEN_Z)
        )
        root.addChild(trolleyRoot)
        val trolley = TrolleyActor(trolleyRoot)

        // 8. Car 4 Locomotive Steam Valve
        val valveWheel = assets.take("steam_valve")
        ensureTransform(valveWheel).setPosition(TrainLayout.STEAM_VALVE_POS)
        root.addChild(valveWheel)
        val gaugeMat = unlit(GothicPalette.GASLIGHT)
        val gaugeBar = Entity()
        gaugeBar.components.set(ModelComponent(boxMesh, gaugeMat))
        ensureTransform(gaugeBar).setPosition(Vector3(-10.42f, TrainLayout.CAR_FLOOR_Y + 2.02f, TrainLayout.TRACK_Z))
        gaugeBar.enabled = false
        root.addChild(gaugeBar)
        val steamValve = SteamValveActor(valveWheel, gaugeBar, gaugeMat)

        // 9. Animated Locomotive Steam Clouds
        val steamClouds = (0 until 2).map { idx ->
            val puff = assets.clone("steam")
            val tr = ensureTransform(puff)
            val op = OpacityControllerComponent().apply { opacity = 0.25f }
            puff.components.set(op)
            root.addChild(puff)
            val offset = if (idx % 2 == 0) Vector3(-17.6f, 3.8f, TrainLayout.TRACK_Z)
            else Vector3(-15.5f + (idx % 3) * 0.9f, 0.35f, TrainLayout.TRACK_Z + 1.55f)
            SteamCloud(tr, op, offset, idx / 6f)
        }

        // 10. Three Articulated Victorian Survivors
        val escapees = EscapeeRoster.ALL.map { spec ->
            val actorRoot = Entity()
            ensureTransform(actorRoot).setPosition(TrainLayout.ESCAPEE_SPAWNS[spec.id])
            val model = assets.take(spec.assetKey)
            actorRoot.addChild(model)

            fun findPivot(name: String): Entity = model.findEntity(name) ?: Entity().also {
                ensureTransform(it)
                actorRoot.addChild(it)
            }

            val markerMat = unlit(GothicPalette.GASLIGHT)
            val marker = Entity()
            marker.components.set(ModelComponent(sphereMesh, markerMat))
            ensureTransform(marker).apply {
                setPosition(Vector3(0f, spec.markerHeight, 0f))
                setScaleVector(Vector3(0.14f, 0.14f, 0.14f))
            }
            marker.enabled = false
            actorRoot.addChild(marker)

            val auraMat = unlit(GothicPalette.RED_LANTERN)
            val aura = Entity()
            aura.components.set(ModelComponent(boxMesh, auraMat))
            aura.components.set(OpacityControllerComponent().apply { opacity = 0.55f })
            ensureTransform(aura).apply {
                setPosition(Vector3(0f, 2.35f, 0f))
                setScaleVector(Vector3(0.06f, 1.25f, 0.06f))
            }
            aura.enabled = false
            actorRoot.addChild(aura)

            root.addChild(actorRoot)
            EscapeeActor(
                spec = spec,
                root = actorRoot,
                leftLeg = findPivot("left_leg"),
                rightLeg = findPivot("right_leg"),
                leftArm = findPivot("left_arm"),
                rightArm = findPivot("right_arm"),
                head = findPivot("head"),
                marker = marker,
                markerMaterial = markerMat,
                auraPillar = aura,
                auraMaterial = auraMat,
            )
        }

        // 11. First-Person Hunter Kit
        val punch = assets.take("punch")
        ensureTransform(punch).setScaleVector(Vector3(0.56f, 0.56f, 0.56f))
        punch.enabled = false
        root.addChild(punch)

        val lantern = assets.take("lantern")
        ensureTransform(lantern).setScaleVector(Vector3(0.60f, 0.60f, 0.60f))
        val lanternLight = PointLightComponent(GothicPalette.RED_LANTERN, 0f, 1.0f)
        lantern.enabled = false
        root.addChild(lantern)

        // Short-range warm fill that the engine pins to the HMD/eye position every frame. The static
        // district pools are far apart and the hand lantern sits at the lower-left anchor, so dark
        // outer yards otherwise read as near-black around the reticle; this is the hunter's carried
        // lantern spill and stays deliberately low-radius to bound forward-renderer cost.
        val hunterFillLight = Entity()
        ensureTransform(hunterFillLight).setPosition(Vector3(0f, TrainLayout.PLAYER_EYE_Y, TrainLayout.PLAYER_START_Z))
        hunterFillLight.components.set(PointLightComponent(GothicPalette.GASLIGHT, HEAD_FILL_INTENSITY, HEAD_FILL_RADIUS))
        root.addChild(hunterFillLight)

        val lanternPulseHalo = Entity()
        lanternPulseHalo.components.set(ModelComponent(sphereMesh, unlit(GothicPalette.RED_LANTERN)))
        lanternPulseHalo.components.set(OpacityControllerComponent().apply { opacity = 0.22f })
        ensureTransform(lanternPulseHalo).setScaleVector(Vector3(0.25f, 0.25f, 0.25f))
        lanternPulseHalo.enabled = false
        root.addChild(lanternPulseHalo)

        // 11b. First-Person 3D Hunter Weapon Slash Arc VFX!
        val slashArcMat = unlit(GothicPalette.SIGNAL_RED)
        val slashArc = assets.take("slash_crescent")
        ensureTransform(slashArc).setScaleVector(Vector3(0.82f, 0.82f, 0.82f))
        slashArc.components.set(OpacityControllerComponent().apply { opacity = 0f })
        slashArc.enabled = false
        root.addChild(slashArc)

        // 12. Hunter Red Stain (raised above carpet for zero Z-fighting!)
        val redStain = Entity()
        redStain.components.set(ModelComponent(sphereMesh, unlit(GothicPalette.RED_LANTERN)))
        redStain.components.set(OpacityControllerComponent().apply { opacity = 0.56f })
        ensureTransform(redStain).setScaleVector(Vector3(1.90f, 0.015f, 2.95f))
        root.addChild(redStain)

        // 13. Diegetic Highlight, Blood Footprints, Noise Beacons & Sparks
        val interactHighlightMat = unlit(GothicPalette.GASLIGHT)
        val interactHighlight = Entity()
        interactHighlight.components.set(ModelComponent(boxMesh, interactHighlightMat))
        ensureTransform(interactHighlight).setScaleVector(Vector3(0.22f, 0.04f, 0.22f))
        interactHighlight.enabled = false
        root.addChild(interactHighlight)

        val footprints = (0 until 24).map {
            val mat = unlit(GothicPalette.SIGNAL_RED)
            val e = assets.clone("blood_splatter")
            val tr = ensureTransform(e)
            tr.setScaleVector(Vector3(2.15f, 1.0f, 2.15f))
            e.enabled = false
            root.addChild(e)
            FootprintMark(e, tr, mat)
        }

        val noiseBeacons = (0 until 4).map {
            val mat = unlit(GothicPalette.SIGNAL_RED)
            val e = Entity()
            e.components.set(ModelComponent(boxMesh, mat))
            e.components.set(OpacityControllerComponent().apply { opacity = 0.48f })
            val tr = ensureTransform(e)
            tr.setScaleVector(Vector3(0.28f, 4.5f, 0.28f))
            e.enabled = false
            root.addChild(e)
            NoiseAlertBeacon(e, tr, mat)
        }

        val vfxParticles = (0 until 20).map {
            val mat = unlit(GothicPalette.GASLIGHT)
            val e = Entity()
            e.components.set(ModelComponent(sphereMesh, mat))
            val tr = ensureTransform(e)
            e.enabled = false
            root.addChild(e)
            VfxParticle(e, tr, mat)
        }

        val handCursor = Entity()
        handCursor.components.set(ModelComponent(sphereMesh, unlit(GothicPalette.GASLIGHT)))
        ensureTransform(handCursor).setScaleVector(Vector3(0.065f, 0.065f, 0.065f))
        handCursor.enabled = false
        root.addChild(handCursor)

        return StationWorld(
            root = root,
            ciphers = ciphers,
            chairs = chairs,
            pallets = pallets,
            vaultWindows = vaultWindows,
            exitGates = exitGates,
            trolley = trolley,
            steamValve = steamValve,
            escapees = escapees,
            steamClouds = steamClouds,
            rightHandPunch = punch,
            leftHandLantern = lantern,
            lanternLight = lanternLight,
            hunterFillLight = hunterFillLight,
            lanternPulseHalo = lanternPulseHalo,
            fireboxLight = fireboxLight,
            carriageLightEntity = carriageLightEntity,
            staticLights = staticLightRegistry.toList(),
            interactHighlight = interactHighlight,
            interactHighlightMat = interactHighlightMat,
            redStain = redStain,
            slashArc = slashArc,
            slashArcMat = slashArcMat,
            footprints = footprints,
            noiseBeacons = noiseBeacons,
            vfxParticles = vfxParticles,
            handCursor = handCursor,
            ownedMaterials = materials,
            ownedMeshes = meshes,
        )
    }

    private fun ensureTransform(entity: Entity): TransformComponent =
        entity.components[TransformComponent::class.java]
            ?: TransformComponent().also { entity.components.set(it) }

    private fun addDirectionalLight(parent: Entity, color: Color4, intensity: Float, rot: EulerAngles) {
        val e = Entity()
        ensureTransform(e).setEulerAngles(rot)
        e.components.set(DirectionalLightComponent(color, intensity, false))
        parent.addChild(e)
    }

    private fun addPointLight(parent: Entity, pos: Vector3, color: Color4, intensity: Float, radius: Float): PointLightComponent {
        val e = Entity()
        ensureTransform(e).setPosition(pos)
        val light = PointLightComponent(color, intensity, radius)
        e.components.set(light)
        parent.addChild(e)
        staticLightRegistry.add(pos to e)
        return light
    }
}
