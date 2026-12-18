package com.stationescape.gothic.game

import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioTrack
import android.util.Log
import com.pico.spatial.core.math.Vector3
import java.util.concurrent.CopyOnWriteArrayList
import java.util.concurrent.atomic.AtomicBoolean
import kotlin.math.PI
import kotlin.math.exp
import kotlin.math.sin
import kotlin.math.sqrt

enum class GothicSfx {
    PUNCH_SWING,
    PUNCH_HIT,
    LANTERN_FLARE,
    KEY_JINGLE,
    VAULT_SLAM,
    TROLLEY_CLATTER,
    STEAM_VENT,
    FOOTSTEP_WOOD,
    FOOTSTEP_STONE,
    WHISTLE_ALARM,
    DASH_WHOOSH,
    BLADE_WIPE,
    TERROR_SHOCK,
    CALIBRATION_ALARM,
    PALLET_STUN,
    CHAIR_ELIMINATE,
    HEARTBEAT,
    PALLET_BREAK,
    SURVIVOR_GASP,
    WINDOW_VAULT,
    CROW_CAW,
}

/**
 * Self-contained procedural 3D stereo spatial audio engine for 19th-century Victorian train ambience & SFX.
 * Synthesizes 22.05 kHz stereo PCM waveforms in memory and mixes them with 3D distance attenuation & stereo panning.
 */
object GothicAudioEngine {
    private const val TAG = "GothicAudio"
    private const val SAMPLE_RATE = 22050
    private const val CHUNK_FRAMES = 512

    private class ActiveVoice(
        val pcm: FloatArray,
        var cursor: Int = 0,
        val gainL: Float,
        val gainR: Float,
    )

    private val bank = HashMap<GothicSfx, FloatArray>()
    private val voices = CopyOnWriteArrayList<ActiveVoice>()
    private val running = AtomicBoolean(false)
    private var audioThread: Thread? = null

    @Volatile var boilerPressure: Float = 0f
    @Volatile var tensionLevel: Float = 0f

    fun start() {
        if (!running.compareAndSet(false, true)) return
        if (bank.isEmpty()) synthesizeBank()
        audioThread = Thread(::mixLoop, "GothicAudioMixer").apply {
            isDaemon = true
            start()
        }
    }

    fun stop() {
        running.set(false)
        voices.clear()
        audioThread = null
    }

    fun playUi(sfx: GothicSfx, volume: Float = 0.7f) {
        val pcm = bank[sfx] ?: return
        if (voices.size > 14) voices.removeAt(0)
        voices.add(ActiveVoice(pcm, 0, volume, volume))
    }

    fun playSpatial(
        sfx: GothicSfx,
        soundPos: Vector3,
        listenerPos: Vector3,
        listenerRight: Vector3,
        volume: Float = 0.85f,
        maxDist: Float = 26f,
    ) {
        val pcm = bank[sfx] ?: return
        val dx = soundPos.x - listenerPos.x
        val dy = soundPos.y - listenerPos.y
        val dz = soundPos.z - listenerPos.z
        val dist = sqrt(dx * dx + dy * dy + dz * dz)
        if (dist > maxDist) return
        val atten = (1f / (1f + dist * 0.14f)).coerceIn(0.08f, 1f) * volume
        val invD = if (dist > 0.05f) 1f / dist else 0f
        val pan = ((dx * listenerRight.x + dz * listenerRight.z) * invD).coerceIn(-1f, 1f)
        val gainL = atten * sqrt(((1f - pan) * 0.5f).coerceIn(0.05f, 1f))
        val gainR = atten * sqrt(((1f + pan) * 0.5f).coerceIn(0.05f, 1f))
        if (voices.size > 14) voices.removeAt(0)
        voices.add(ActiveVoice(pcm, 0, gainL, gainR))
    }

    private fun mixLoop() {
        val minBuf = AudioTrack.getMinBufferSize(
            SAMPLE_RATE,
            AudioFormat.CHANNEL_OUT_STEREO,
            AudioFormat.ENCODING_PCM_16BIT,
        ).coerceAtLeast(CHUNK_FRAMES * 4)

        val track = try {
            AudioTrack.Builder()
                .setAudioAttributes(
                    AudioAttributes.Builder()
                        .setUsage(AudioAttributes.USAGE_GAME)
                        .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                        .build()
                )
                .setAudioFormat(
                    AudioFormat.Builder()
                        .setSampleRate(SAMPLE_RATE)
                        .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                        .setChannelMask(AudioFormat.CHANNEL_OUT_STEREO)
                        .build()
                )
                .setBufferSizeInBytes(minBuf * 2)
                .setTransferMode(AudioTrack.MODE_STREAM)
                .build()
        } catch (t: Throwable) {
            Log.w(TAG, "AudioTrack init unavailable: ${t.message}")
            running.set(false)
            return
        }

        val outBuf = ShortArray(CHUNK_FRAMES * 2)
        var phaseChug = 0.0
        var phaseRumble = 0.0
        var phaseHeart = 0.0
        var phaseOrgan = 0.0
        var phaseChase = 0.0
        var chaseStep = 0
        var chaseBeat = 0.0
        val chaseNotes = doubleArrayOf(293.66, 311.13, 349.23, 440.0, 466.16, 440.0, 349.23, 311.13)
        var noiseState = 1337
        var lpNoise = 0f

        try {
            track.play()
            while (running.get()) {
                val pressure = boilerPressure.coerceIn(0f, 1f)
                val tension = tensionLevel.coerceIn(0f, 1f)
                val chugHz = 1.65 + pressure * 2.8
                val ambGain = 0.055f + pressure * 0.095f
                val heartHz = 1.05 + tension * 1.45

                for (i in 0 until CHUNK_FRAMES) {
                    // Procedural rhythmic steam locomotive chug + warm boiler simmer
                    noiseState = noiseState * 1664525 + 1013904223
                    val white = ((noiseState ushr 16) and 0x7FFF) / 16384f - 1f
                    lpNoise += (white - lpNoise) * (0.045f + pressure * 0.055f)

                    phaseChug += chugHz / SAMPLE_RATE
                    if (phaseChug >= 1.0) phaseChug -= 1.0
                    val chugEnv = exp(-phaseChug * 6.5).toFloat()

                    phaseRumble += (52.0 + pressure * 24.0) / SAMPLE_RATE
                    if (phaseRumble >= 1.0) phaseRumble -= 1.0
                    val rumble = sin(phaseRumble * 2.0 * PI).toFloat() * 0.35f

                    // Identity V signature chase heartbeat (lub-dub accelerates with proximity!)
                    var heartSig = 0f
                    if (tension > 0.05f) {
                        phaseHeart += heartHz / SAMPLE_RATE
                        if (phaseHeart >= 1.0) phaseHeart -= 1.0
                        val lub = exp(-phaseHeart * 22.0).toFloat() * sin(phaseHeart * 2.0 * PI * 54.0).toFloat()
                        val d2 = (phaseHeart - 0.24).coerceAtLeast(0.0)
                        val dub = if (phaseHeart >= 0.24) exp(-d2 * 26.0).toFloat() * sin(d2 * 2.0 * PI * 46.0).toFloat() * 0.72f else 0f
                        heartSig = (lub + dub) * tension * 0.34f
                    }

                    var mixL = (lpNoise * (0.45f + 0.85f * chugEnv) + rumble) * ambGain + heartSig
                    var mixR = mixL

                    // Mix active 3D spatial voices
                    for (v in voices) {
                        val idx = v.cursor
                        if (idx < v.pcm.size) {
                            val s = v.pcm[idx]
                            mixL += s * v.gainL
                            mixR += s * v.gainR
                            v.cursor = idx + 1
                        }
                    }

                    outBuf[i * 2] = (mixL.coerceIn(-0.98f, 0.98f) * 32767f).toInt().toShort()
                    outBuf[i * 2 + 1] = (mixR.coerceIn(-0.98f, 0.98f) * 32767f).toInt().toShort()
                }
                voices.removeAll { it.cursor >= it.pcm.size }
                track.write(outBuf, 0, outBuf.size)
            }
        } catch (t: Throwable) {
            Log.w(TAG, "Audio loop stopped: ${t.message}")
        } finally {
            runCatching { track.stop() }
            runCatching { track.release() }
        }
    }

    private fun synthesizeBank() {
        var rng = 98765
        fun rand(): Float {
            rng = rng * 1664525 + 1013904223
            return ((rng ushr 16) and 0x7FFF) / 16384f - 1f
        }
        fun synth(durSec: Float, fn: (t: Float, n: Float) -> Float): FloatArray {
            val count = (SAMPLE_RATE * durSec).toInt().coerceAtLeast(64)
            return FloatArray(count) { i -> fn(i.toFloat() / SAMPLE_RATE, rand()) }
        }

        // Brass Ticket Punch Hit: metallic ring + punch thud
        bank[GothicSfx.PUNCH_HIT] = synth(0.32f) { t, n ->
            val env = exp(-t * 14f)
            val thud = sin(2.0 * PI * (120.0 - t * 180.0).coerceAtLeast(45.0) * t).toFloat() * exp(-t * 18f) * 0.7f
            val brass = (sin(2.0 * PI * 1480.0 * t) + 0.6 * sin(2.0 * PI * 2240.0 * t)).toFloat() * exp(-t * 22f) * 0.45f
            (thud + brass + n * 0.35f * exp(-t * 45f)) * env
        }

        // Fast melee swing air whoosh
        bank[GothicSfx.PUNCH_SWING] = synth(0.18f) { t, n ->
            val env = sin(PI * (t / 0.18f)).toFloat().coerceAtLeast(0f)
            (n * 0.45f + sin(2.0 * PI * (240.0 + t * 420.0) * t).toFloat() * 0.15f) * env * 0.65f
        }

        // Red Lantern Reveal Pulse: warm Victorian glass chime + rising shimmer
        bank[GothicSfx.LANTERN_FLARE] = synth(0.55f) { t, _ ->
            val env = exp(-t * 4.8f) * (1f - exp(-t * 40f))
            val f1 = sin(2.0 * PI * 523.25 * t).toFloat() * 0.45f
            val f2 = sin(2.0 * PI * 783.99 * t).toFloat() * 0.32f
            val f3 = sin(2.0 * PI * 1046.5 * t).toFloat() * 0.22f
            (f1 + f2 + f3) * env
        }

        // Brass Key Jingle: triple bright metallic clink
        bank[GothicSfx.KEY_JINGLE] = synth(0.36f) { t, _ ->
            val p1 = exp(-t * 24f)
            val p2 = if (t > 0.08f) exp(-(t - 0.08f) * 24f) else 0f
            val p3 = if (t > 0.16f) exp(-(t - 0.16f) * 20f) else 0f
            val ring = (sin(2.0 * PI * 2640.0 * t) + 0.7 * sin(2.0 * PI * 3520.0 * t) + 0.5 * sin(2.0 * PI * 4410.0 * t)).toFloat()
            ring * (p1 + p2 * 0.85f + p3 * 0.7f) * 0.28f
        }

        // Heavy Cast-Iron Detention Vault Slam + Bolt Lock
        bank[GothicSfx.VAULT_SLAM] = synth(0.65f) { t, n ->
            val slam = (sin(2.0 * PI * 78.0 * t).toFloat() * 0.8f + n * 0.6f) * exp(-t * 10f)
            val clang = (sin(2.0 * PI * 420.0 * t) + 0.7 * sin(2.0 * PI * 690.0 * t)).toFloat() * exp(-t * 7.5f) * 0.5f
            val bolt = if (t > 0.24f) sin(2.0 * PI * 1120.0 * (t - 0.24f)).toFloat() * exp(-(t - 0.24f) * 28f) * 0.55f else 0f
            (slam + clang + bolt).coerceIn(-1f, 1f) * 0.85f
        }

        // Dining Service Trolley Wooden Shove + Silver Dish Rattle
        bank[GothicSfx.TROLLEY_CLATTER] = synth(0.45f) { t, n ->
            val env = exp(-t * 5.5f)
            val wood = (n * 0.55f + sin(2.0 * PI * 165.0 * t).toFloat() * 0.4f) * env
            val dish = sin(2.0 * PI * 1880.0 * t).toFloat() * exp(-t * 16f) * 0.35f
            (wood + dish) * 0.75f
        }

        // Pressurized Steam Valve Vent Hiss
        bank[GothicSfx.STEAM_VENT] = synth(0.35f) { t, n ->
            val env = sin(PI * (t / 0.35f)).toFloat().coerceAtLeast(0f)
            n * env * 0.55f
        }

        // Wooden carriage floor footstep
        bank[GothicSfx.FOOTSTEP_WOOD] = synth(0.09f) { t, n ->
            val env = exp(-t * 42f)
            (sin(2.0 * PI * 135.0 * t).toFloat() * 0.75f + n * 0.35f) * env * 0.55f
        }

        // Cobblestone platform footstep
        bank[GothicSfx.FOOTSTEP_STONE] = synth(0.08f) { t, n ->
            val env = exp(-t * 55f)
            (sin(2.0 * PI * 210.0 * t).toFloat() * 0.5f + n * 0.55f) * env * 0.5f
        }

        // 19th-Century Dual-Tone Steam Locomotive Whistle
        bank[GothicSfx.WHISTLE_ALARM] = synth(0.95f) { t, n ->
            val env = (1f - exp(-t * 16f)) * exp(-((t - 0.55f).coerceAtLeast(0f)) * 5.2f)
            val w1 = sin(2.0 * PI * 440.0 * t).toFloat()
            val w2 = sin(2.0 * PI * 554.37 * t).toFloat()
            val w3 = sin(2.0 * PI * 659.25 * t).toFloat()
            ((w1 + w2 * 0.85f + w3 * 0.65f) * 0.28f + n * 0.08f) * env
        }

        // VR Dash / Lunge air burst
        bank[GothicSfx.DASH_WHOOSH] = synth(0.24f) { t, n ->
            val env = exp(-t * 9f) * (1f - exp(-t * 45f))
            (n * 0.5f + sin(2.0 * PI * (180.0 - t * 280.0).coerceAtLeast(60.0) * t).toFloat() * 0.3f) * env * 0.7f
        }

        // Identity V Hunter Blade-Wipe metallic shimmer
        bank[GothicSfx.BLADE_WIPE] = synth(0.42f) { t, n ->
            val env = sin(PI * (t / 0.42f)).toFloat().coerceAtLeast(0f) * exp(-t * 2.2f)
            val scrape = (sin(2.0 * PI * (1900.0 + t * 1400.0) * t) + 0.5 * sin(2.0 * PI * 3200.0 * t)).toFloat() * 0.28f
            (scrape + n * 0.22f) * env * 0.75f
        }

        // Identity V Terror Shock (恐惧震慑): dramatic bass slam + eerie Gothic tritone bell
        bank[GothicSfx.TERROR_SHOCK] = synth(0.85f) { t, n ->
            val slam = sin(2.0 * PI * (95.0 - t * 65.0).coerceAtLeast(36.0) * t).toFloat() * exp(-t * 6.5f) * 0.9f
            val bell = (sin(2.0 * PI * 622.25 * t) + 0.85 * sin(2.0 * PI * 880.0 * t) + 0.65 * sin(2.0 * PI * 1244.5 * t)).toFloat() * exp(-t * 3.8f) * 0.36f
            (slam + bell + n * 0.35f * exp(-t * 20f)).coerceIn(-1f, 1f) * 0.92f
        }

        // Cipher Calibration Fail (爆点警报): sharp brass crack + warning chime
        bank[GothicSfx.CALIBRATION_ALARM] = synth(0.55f) { t, n ->
            val crack = n * exp(-t * 32f) * 0.7f
            val chime = (sin(2.0 * PI * 987.77 * t) + 0.8 * sin(2.0 * PI * 1396.91 * t)).toFloat() * exp(-t * 6.0f) * 0.45f
            (crack + chime).coerceIn(-1f, 1f) * 0.85f
        }

        // Pallet / Trolley Stun (砸板眩晕): heavy crunch + dizzy ringing
        bank[GothicSfx.PALLET_STUN] = synth(0.75f) { t, n ->
            val crunch = (n * 0.75f + sin(2.0 * PI * 110.0 * t).toFloat() * 0.7f) * exp(-t * 11f)
            val ring = sin(2.0 * PI * 2450.0 * t).toFloat() * exp(-t * 3.0f) * 0.24f
            (crunch + ring).coerceIn(-1f, 1f) * 0.88f
        }

        // Rocket Chair / Iron Vault Elimination (淘汰放飞): grim cathedral bell + steam hiss
        bank[GothicSfx.CHAIR_ELIMINATE] = synth(1.1f) { t, n ->
            val bell = (sin(2.0 * PI * 220.0 * t) + 0.7 * sin(2.0 * PI * 329.63 * t) + 0.5 * sin(2.0 * PI * 523.25 * t)).toFloat() * exp(-t * 2.4f) * 0.45f
            val steam = n * (1f - exp(-t * 12f)) * exp(-t * 2.8f) * 0.35f
            (bell + steam).coerceIn(-1f, 1f) * 0.9f
        }

        // Identity V Chase Heartbeat (心跳声): low-end lub-dub pulse
        bank[GothicSfx.HEARTBEAT] = synth(0.32f) { t, _ ->
            val lub = sin(2.0 * PI * 54.0 * t).toFloat() * exp(-t * 24f)
            val t2 = (t - 0.13f).coerceAtLeast(0f)
            val dub = if (t >= 0.13f) sin(2.0 * PI * 46.0 * t2).toFloat() * exp(-t2 * 28f) * 0.78f else 0f
            (lub + dub).coerceIn(-1f, 1f) * 0.92f
        }

        // Pallet Break / Smash (踩板碎裂): crisp wood splinter crack + heavy boot thump
        bank[GothicSfx.PALLET_BREAK] = synth(0.42f) { t, n ->
            val thump = sin(2.0 * PI * (120.0 - t * 140.0).coerceAtLeast(45.0) * t).toFloat() * exp(-t * 16f) * 0.85f
            val crack1 = n * exp(-t * 28f) * 0.9f
            val t2 = (t - 0.08f).coerceAtLeast(0f)
            val crack2 = if (t >= 0.08f) n * exp(-t2 * 22f) * 0.65f else 0f
            (thump + crack1 + crack2).coerceIn(-1f, 1f) * 0.92f
        }

        // Survivor Hit Gasp / Dramatic Violin Sting (受击惊呼弦乐)
        bank[GothicSfx.SURVIVOR_GASP] = synth(0.38f) { t, n ->
            val env = (1f - exp(-t * 45f)) * exp(-t * 8.5f)
            val sting = (sin(2.0 * PI * (580.0 - t * 320.0) * t) + 0.5 * sin(2.0 * PI * (870.0 - t * 410.0) * t)).toFloat() * 0.42f
            (sting + n * 0.18f) * env * 0.82f
        }

        // Gothic Window Vault (翻窗): stone boot scrape + landing thud
        bank[GothicSfx.WINDOW_VAULT] = synth(0.36f) { t, n ->
            val scrape = n * exp(-t * 14f) * 0.55f
            val t2 = (t - 0.16f).coerceAtLeast(0f)
            val thud = if (t >= 0.16f) sin(2.0 * PI * 92.0 * t2).toFloat() * exp(-t2 * 22f) * 0.85f else 0f
            (scrape + thud).coerceIn(-1f, 1f) * 0.86f
        }

        // Eerie Gothic Crow Caw (乌鸦叫声)
        bank[GothicSfx.CROW_CAW] = synth(0.55f) { t, n ->
            val env = (1f - exp(-t * 28f)) * exp(-((t - 0.18f).coerceAtLeast(0f)) * 7.5f)
            val f = 740.0 - t * 240.0
            val rasp = (sin(2.0 * PI * f * t) + 0.6 * sin(2.0 * PI * (f * 1.48) * t) + 0.35 * n).toFloat()
            (rasp * 0.35f * env).coerceIn(-1f, 1f) * 0.65f
        }
    }
}
