package com.stationescape.gothic.game

import com.pico.spatial.ui.platform.HandController
import com.pico.spatial.ui.platform.HandControllerHapticType
import com.pico.spatial.ui.platform.SpatialHandControllerHaptic

/**
 * Native PICO Spatial VR Controller Haptic Engine for Identity V combat & chase feedback.
 */
object GothicHaptics {
    @Volatile
    private var driver: SpatialHandControllerHaptic? = null

    fun attach(haptic: SpatialHandControllerHaptic?) {
        driver = haptic
    }

    fun detach() {
        driver = null
    }

    private fun pulse(controller: HandController, level: Int, freq: Int, durationMs: Int) {
        val h = driver ?: return
        try {
            val type = HandControllerHapticType(level, freq, durationMs).coerceToValidRange()
            h.feedback(type, controller)
        } catch (_: Throwable) {
            // Safe no-op when controllers are disconnected or in bare-hand mode.
        }
    }

    private fun pulseBoth(level: Int, freq: Int, durationMs: Int) {
        pulse(HandController.Right, level, freq, durationMs)
        pulse(HandController.Left, level, freq, durationMs)
    }

    fun gazeLockTick() = pulse(HandController.Right, 28, 180, 24)

    fun slashSwing() = pulse(HandController.Right, 46, 145, 48)

    fun hitNormal() = pulse(HandController.Right, 88, 165, 130)

    fun terrorShock() = pulseBoth(100, 200, 240)

    fun bladeWipe() = pulse(HandController.Right, 34, 220, 65)

    fun palletStun() = pulseBoth(100, 95, 300)

    fun palletBreak() = pulse(HandController.Right, 82, 125, 145)

    fun steamDash() = pulseBoth(68, 185, 95)

    fun lanternPulse() = pulse(HandController.Left, 58, 135, 115)

    fun pickupSurvivor() = pulseBoth(55, 120, 85)

    fun chairLock() = pulseBoth(92, 110, 175)

    fun heartbeat(intensity: Float) {
        val lvl = (20 + (intensity.coerceIn(0f, 1f) * 32f)).toInt()
        pulse(HandController.Left, lvl, 85, 42)
    }
}
