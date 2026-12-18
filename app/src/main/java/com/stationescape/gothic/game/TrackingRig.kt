package com.stationescape.gothic.game

import android.view.KeyEvent
import com.pico.spatial.core.math.Quat
import com.pico.spatial.core.math.Vector3
import com.pico.spatial.tracking.controller.ControllerActionData
import com.pico.spatial.tracking.controller.ControllerPose
import com.pico.spatial.tracking.controller.ControllerTrackingData
import com.pico.spatial.tracking.eye.EyePose
import com.pico.spatial.tracking.eye.EyeTrackingData
import com.pico.spatial.tracking.hand.HandJoint.Index
import com.pico.spatial.tracking.hand.HandPinch
import com.pico.spatial.tracking.hand.HandPose
import com.pico.spatial.tracking.hand.HandTrackingData
import com.pico.spatial.tracking.hmd.HMDPose
import com.pico.spatial.tracking.hmd.HMDTrackingData
import java.util.concurrent.ConcurrentLinkedQueue
import kotlin.math.abs

object DebugInput {
    private val queue = ConcurrentLinkedQueue<String>()

    fun enqueue(cmd: String) {
        queue.add(cmd.trim().lowercase())
    }

    fun pollAll(): List<String> {
        val out = mutableListOf<String>()
        while (true) {
            val next = queue.poll() ?: break
            out.add(next)
        }
        return out
    }

    fun handleKey(event: KeyEvent): Boolean {
        if (event.action != KeyEvent.ACTION_DOWN) return false
        return when (event.keyCode) {
            KeyEvent.KEYCODE_R -> { enqueue("restart"); true }
            KeyEvent.KEYCODE_T -> { enqueue("skip_briefing"); true }
            KeyEvent.KEYCODE_L -> { enqueue("block_trolley"); true }
            KeyEvent.KEYCODE_1 -> { enqueue("demo_chase"); true }
            KeyEvent.KEYCODE_2 -> { enqueue("demo_strike"); true }
            KeyEvent.KEYCODE_3 -> { enqueue("demo_chair"); true }
            else -> false
        }
    }
}

object TrackingRig {
    private data class HandSnapshot(val data: HandTrackingData, val nanos: Long)

    @Volatile private var handSnapshot: HandSnapshot? = null
    @Volatile var action: ControllerActionData? = null
    @Volatile var hmdPose: HMDPose = HMDPose(Vector3(0f, TrainLayout.PLAYER_EYE_Y, 0f), Quat.identity())
    @Volatile var leftController: ControllerPose? = null
    @Volatile var rightController: ControllerPose? = null
    @Volatile var eyePose: EyePose? = null
    @Volatile var eyeValid: Boolean = false
    @Volatile var hmdValid: Boolean = false

    fun onHmd(data: HMDTrackingData) {
        hmdPose = data.hmdPose
        hmdValid = true
    }

    fun onControllers(data: ControllerTrackingData) {
        leftController = data.left
        rightController = data.right
    }

    fun onAction(data: ControllerActionData) {
        action = data
    }

    fun onEye(data: EyeTrackingData) {
        eyePose = data.eyePose
        eyeValid = data.eyePose.position.length() > 0.001f
    }

    fun onHands(data: HandTrackingData) {
        handSnapshot = HandSnapshot(data, System.nanoTime())
    }

    fun recentHands(): HandTrackingData? = handSnapshot?.takeIf {
        System.nanoTime() - it.nanos < 300_000_000L
    }?.data

    fun clear() {
        handSnapshot = null
        action = null
        leftController = null
        rightController = null
        eyePose = null
        eyeValid = false
        hmdValid = false
    }
}

internal class PinchLatch {
    var held = false
        private set

    fun update(strength: Float?): Boolean {
        if (strength == null || !strength.isFinite()) {
            held = false
        } else if (!held && strength >= 0.55f) {
            held = true
        } else if (held && strength < 0.32f) {
            held = false
        }
        return held
    }
}

internal data class BareHandInput(
    val visible: Boolean = false,
    val strafe: Float = 0f,
    val advance: Float = 0f,
    val turn: Float = 0f,
    val pinch: Boolean = false,
    val leftPinch: Boolean = false,
    val lanternRaise: Boolean = false,
    val blinkGesture: Boolean = false,
    val rayOrigin: Vector3? = null,
    val rayDirection: Vector3? = null,
    val pullPoint: Vector3? = null,
    val leftPos: Vector3? = null,
)

internal class HandControlDecoder {
    private val leftLatch = PinchLatch()
    private val rightLatch = PinchLatch()
    private var leftAnchor: Vector3? = null
    private var stickForward = Vector3(0f, 0f, -1f)
    private var stickRight = Vector3(1f, 0f, 0f)
    private var lastRay: Pair<Vector3, Vector3>? = null
    private var turnLatch = false

    fun decode(frame: HandTrackingData?, headPos: Vector3, headRot: Quat): BareHandInput {
        val left = frame?.left
        val right = frame?.right
        val leftPt = point(frame?.leftPinch, left)
        val rightPt = point(frame?.rightPinch, right)
        val leftHeld = leftLatch.update(strength(frame?.leftPinch, left))
        val rightHeld = rightLatch.update(strength(frame?.rightPinch, right))

        if (!leftHeld || leftPt == null) {
            leftAnchor = null
        } else if (leftAnchor == null) {
            leftAnchor = leftPt
            val fwd = headRot.rotateVector(Vector3(0f, 0f, -1f))
            val flat = Vector3(fwd.x, 0f, fwd.z)
            if (flat.length() > 0.05f) stickForward = flat.normalize()
            stickRight = Vector3(-stickForward.z, 0f, stickForward.x)
        }
        val delta = if (leftPt != null && leftAnchor != null) leftPt - leftAnchor!! else Vector3.ZERO
        // Short-travel virtual stick anchored at the left-pinch point (device-validated P0 model):
        // centered hand => 0, push along head-forward => +advance, pull back => -advance.
        val lateral = axis(Vector3.dot(delta, stickRight))
        val forward = axis(Vector3.dot(delta, stickForward))
        // Discoverable comfort snap-turn: drag the pinched left hand firmly into the OUTER
        // horizontal band with little forward component. Hysteresis keeps it engaged at the edge;
        // GameEngine repeats the 30° snap on its cooldown, so holding the edge turns continuously.
        if (!leftHeld) {
            turnLatch = false
        } else if (!turnLatch) {
            turnLatch = abs(lateral) >= TURN_AXIS_ON && abs(forward) <= TURN_FWD_MAX
        } else if (abs(lateral) < TURN_AXIS_OFF || abs(forward) > TURN_FWD_EXIT) {
            turnLatch = false
        }
        val turnActive = turnLatch && leftHeld

        // Raising open left palm near eye height triggers Ruby Storm Lantern Reveal Pulse!
        val lanternRaise = leftPt != null && !leftHeld && leftPt.y > headPos.y - 0.09f
        // Both hands pinched simultaneously while moving forward triggers Steam Blink Dash!
        val blinkGesture = leftHeld && rightHeld && delta.y > 0.06f

        if (right == null && frame?.rightAim?.isReady != true) {
            lastRay = null
        } else if (!rightHeld || lastRay == null) {
            lastRay = frame?.rightAim?.takeIf { it.isReady }?.aimPose?.let {
                it.position to it.rotation.rotateVector(Vector3(0f, 0f, -1f))
            } ?: right?.let {
                val tip = joint(it, Index.INDEX_TIP) ?: return@let null
                val knuckle = joint(it, Index.INDEX_PROXIMAL) ?: return@let null
                val dir = tip - knuckle
                if (dir.length() < 0.025f) null else tip to dir.normalize()
            }
        }

        return BareHandInput(
            visible = left != null || right != null || lastRay != null,
            strafe = if (turnActive) 0f else lateral * STRAFE_SCALE,
            advance = if (turnActive) 0f else forward,
            turn = if (turnActive) lateral else 0f,
            pinch = rightHeld,
            leftPinch = leftHeld,
            lanternRaise = lanternRaise,
            blinkGesture = blinkGesture,
            rayOrigin = lastRay?.first,
            rayDirection = lastRay?.second,
            pullPoint = rightPt,
            leftPos = leftPt,
        )
    }

    private fun axis(v: Float): Float {
        val mag = ((abs(v) - STICK_DEAD_M) / STICK_RANGE_M).coerceIn(0f, 1f)
        return if (v < 0f) -mag else mag
    }

    private companion object {
        const val STICK_DEAD_M = 0.029f
        const val STICK_RANGE_M = 0.11f
        // Outer horizontal band that becomes a snap-turn (normalized stick axes).
        const val TURN_AXIS_ON = 0.82f
        const val TURN_AXIS_OFF = 0.50f
        const val TURN_FWD_MAX = 0.60f
        const val TURN_FWD_EXIT = 0.82f
        const val STRAFE_SCALE = 0.85f
    }

    private fun joint(hand: HandPose?, idx: Index): Vector3? =
        hand?.handJoints?.firstOrNull { it.index == idx }?.position?.takeIf { it.isFinite() }

    private fun point(pinch: HandPinch?, hand: HandPose?): Vector3? =
        pinch?.takeIf { it.isReady }?.pinchPose?.position?.takeIf { it.isFinite() }
            ?: joint(hand, Index.INDEX_TIP)

    private fun strength(pinch: HandPinch?, hand: HandPose?): Float? {
        pinch?.takeIf { it.isReady }?.let { return it.pinchValue }
        val tip = joint(hand, Index.INDEX_TIP) ?: return null
        val thumb = joint(hand, Index.THUMB_TIP) ?: return null
        return ((0.052f - Vector3.distance(tip, thumb)) / 0.032f).coerceIn(0f, 1f)
    }
}
