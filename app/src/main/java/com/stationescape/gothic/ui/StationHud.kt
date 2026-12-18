package com.stationescape.gothic.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.rotate
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.pico.spatial.ui.design.Text
import com.stationescape.gothic.game.GameEngine
import com.stationescape.gothic.game.HealthState
import com.stationescape.gothic.game.SurvivorHudCard
import kotlinx.coroutines.delay

private val PANEL_BG = Color(0x7A090D12)
private val BRASS = Color(0xFFD6B463)
private val AMBER = Color(0xFFFFC46B)
private val ORANGE = Color(0xFFFF8234)
private val SIGNAL_RED = Color(0xFFE03528)
private val SIGNAL_GREEN = Color(0xFF3EB868)
private val CREAM = Color(0xFFEDE2CA)
private val MUTED = Color(0xFF9FB0BC)

class GothicHudState {
    var zoneName by mutableStateOf("3号 · 皇家邮车与押解室")
    var timer by mutableStateOf("04:00")
    var eliminated by mutableIntStateOf(0)
    var chaired by mutableIntStateOf(0)
    var ciphersDone by mutableIntStateOf(0)
    var gatesPowered by mutableStateOf(false)
    var maxGateProgress by mutableFloatStateOf(0f)
    var prompt by mutableStateOf("")
    var gazePressure by mutableFloatStateOf(0f)
    var gazeSource by mutableStateOf("HEAD")
    var gazeOnTarget by mutableStateOf(false)
    var gazeActionLabel by mutableStateOf("")
    var carryingName by mutableStateOf<String?>(null)
    var carryStruggle by mutableFloatStateOf(0f)
    var handsActive by mutableStateOf(false)
    var gameOver by mutableStateOf(false)
    var resultTitle by mutableStateOf("")
    var resultSub by mutableStateOf("")
    var routeLabel by mutableStateOf("")
    var routeBearing by mutableStateOf<Float?>(null)
    var playerDistrictIdx by mutableIntStateOf(2)
    var districtEscCounts by mutableStateOf(intArrayOf(0, 0, 0, 0, 0))
    var districtCipherFlags by mutableStateOf(booleanArrayOf(true, true, true, true, true))
    var lanternPulseReady by mutableStateOf(true)
    var dashReady by mutableStateOf(true)
    var presence by mutableIntStateOf(0)
    var presenceTier by mutableIntStateOf(0)
    var detentionActive by mutableStateOf(false)
    var detentionSecs by mutableIntStateOf(0)
    var bladeWipeTimer by mutableFloatStateOf(0f)
    var hunterStunTimer by mutableFloatStateOf(0f)
    var chaseTension by mutableFloatStateOf(0f)
    var redFlashAlpha by mutableFloatStateOf(0f)
    var comfortVignette by mutableFloatStateOf(0f)
    var eventBanner by mutableStateOf("")
    var survivorCards by mutableStateOf<List<SurvivorHudCard>>(emptyList())
}

@Composable
fun rememberGothicHudState(): GothicHudState {
    val state = remember { GothicHudState() }
    LaunchedEffect(Unit) {
        while (true) {
            val src = GameEngine.hud
            if (state.zoneName != src.zoneName) state.zoneName = src.zoneName
            if (state.timer != src.timerText) state.timer = src.timerText
            if (state.eliminated != src.eliminated) state.eliminated = src.eliminated
            if (state.chaired != src.chaired) state.chaired = src.chaired
            if (state.ciphersDone != src.ciphersDone) state.ciphersDone = src.ciphersDone
            if (state.gatesPowered != src.gatesPowered) state.gatesPowered = src.gatesPowered
            val qGate = (src.maxGateProgress * 25f).toInt() / 25f
            if (state.maxGateProgress != qGate) state.maxGateProgress = qGate
            if (state.prompt != src.prompt) state.prompt = src.prompt
            val qVig = (src.comfortVignette * 20f).toInt() / 20f
            if (state.comfortVignette != qVig) state.comfortVignette = qVig
            val qGaze = (src.gazePressure * 24f).toInt() / 24f
            if (state.gazePressure != qGaze) state.gazePressure = qGaze
            if (state.gazeSource != src.gazeSource) state.gazeSource = src.gazeSource
            if (state.gazeOnTarget != src.gazeOnTarget) state.gazeOnTarget = src.gazeOnTarget
            if (state.gazeActionLabel != src.gazeActionLabel) state.gazeActionLabel = src.gazeActionLabel
            if (state.carryingName != src.carryingName) state.carryingName = src.carryingName
            val qStruggle = (src.carryStruggle * 20f).toInt() / 20f
            if (state.carryStruggle != qStruggle) state.carryStruggle = qStruggle
            if (state.handsActive != src.handsActive) state.handsActive = src.handsActive
            if (state.gameOver != src.gameOver) state.gameOver = src.gameOver
            if (state.resultTitle != src.resultTitle) state.resultTitle = src.resultTitle
            if (state.resultSub != src.resultSubtitle) state.resultSub = src.resultSubtitle
            if (state.routeLabel != src.routeLabel) state.routeLabel = src.routeLabel
            val qBearing = src.routeBearingDeg?.let { ((it / 6f).toInt() * 6).toFloat() }
            if (state.routeBearing != qBearing) state.routeBearing = qBearing
            if (state.playerDistrictIdx != src.playerDistrictIdx) state.playerDistrictIdx = src.playerDistrictIdx
            if (!state.districtEscCounts.contentEquals(src.districtEscCounts)) state.districtEscCounts = src.districtEscCounts
            if (!state.districtCipherFlags.contentEquals(src.districtCipherFlags)) state.districtCipherFlags = src.districtCipherFlags
            if (state.lanternPulseReady != src.lanternPulseReady) state.lanternPulseReady = src.lanternPulseReady
            if (state.dashReady != src.dashReady) state.dashReady = src.dashReady
            if (state.presence != src.presence) state.presence = src.presence
            if (state.presenceTier != src.presenceTier) state.presenceTier = src.presenceTier
            if (state.detentionActive != src.detentionActive) state.detentionActive = src.detentionActive
            if (state.detentionSecs != src.detentionSecs) state.detentionSecs = src.detentionSecs
            val qWipe = (src.bladeWipeTimer * 10f).toInt() / 10f
            if (state.bladeWipeTimer != qWipe) state.bladeWipeTimer = qWipe
            val qStun = (src.hunterStunTimer * 10f).toInt() / 10f
            if (state.hunterStunTimer != qStun) state.hunterStunTimer = qStun
            val qTension = (src.chaseTension * 10f).toInt() / 10f
            if (state.chaseTension != qTension) state.chaseTension = qTension
            val qFlash = (src.redFlashAlpha * 12f).toInt() / 12f
            if (state.redFlashAlpha != qFlash) state.redFlashAlpha = qFlash
            if (state.eventBanner != src.eventBanner) state.eventBanner = src.eventBanner
            if (state.survivorCards != src.survivorCards) state.survivorCards = src.survivorCards
            delay(if (src.gazeOnTarget || src.redFlashAlpha > 0.02f) 55 else 135)
        }
    }
    return state
}

@Composable
fun StatusHudPanel(ui: GothicHudState) {
    if (ui.gameOver) return
    val borderCol = when {
        ui.detentionActive -> SIGNAL_RED
        ui.chaseTension > 0.55f -> SIGNAL_RED.copy(alpha = 0.85f)
        else -> BRASS.copy(alpha = 0.72f)
    }
    Column(
        modifier = Modifier
            .fillMaxSize()
            .clip(RoundedCornerShape(16.dp))
            .background(PANEL_BG)
            .border(1.5.dp, borderCol, RoundedCornerShape(16.dp))
            .padding(horizontal = 16.dp, vertical = 9.dp),
        verticalArrangement = Arrangement.SpaceBetween,
    ) {
        // Row 1: Hunter Title + Timer + Match Objective
        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Column(modifier = Modifier.weight(1.3f)) {
                val tierText = when (ui.presenceTier) {
                    2 -> "存在感二阶 · 全图红灯"
                    1 -> "存在感一阶 · 蒸汽瞬闪"
                    else -> "存在感 ${ui.presence}/1000"
                }
                Text(
                    text = if (ui.detentionActive) "🔥 挽留一刀斩 (${ui.detentionSecs}s)" else tierText,
                    color = if (ui.detentionActive) SIGNAL_RED else BRASS,
                    fontSize = 15.sp,
                    fontWeight = FontWeight.Bold,
                )
                Text(text = ui.zoneName, color = CREAM, fontSize = 14.sp, fontWeight = FontWeight.Medium)
            }
            Text(
                text = ui.timer,
                color = if (ui.gatesPowered || ui.detentionActive) SIGNAL_RED else AMBER,
                fontSize = 32.sp,
                fontWeight = FontWeight.Bold,
            )
            Column(
                modifier = Modifier.weight(1.3f),
                horizontalAlignment = Alignment.End,
            ) {
                Text(
                    text = "淘汰 ${ui.eliminated}/3 · 密码机 ${ui.ciphersDone}/5",
                    color = if (ui.eliminated >= 2) SIGNAL_GREEN else CREAM,
                    fontSize = 15.sp,
                    fontWeight = FontWeight.SemiBold,
                )
                Text(
                    text = if (ui.gatesPowered) "电闸通电 · 开启 ${(ui.maxGateProgress * 100).toInt()}%" else "7大区域 · 11板区 · 8狂欢椅 · 7翻窗",
                    color = if (ui.gatesPowered) SIGNAL_RED else AMBER,
                    fontSize = 13.sp,
                )
            }
        }

        // Row 2: Identity V Survivor Status Cards!
        SurvivorStatusCardsRow(ui.survivorCards)

        // Row 3: 4-Carriage Tactical Minimap
        CarriageMinimapBar(ui)

        // Row 4: Gaze / Presence + Skills + Compass
        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            PresenceAndGazeChip(ui)
            VrAbilityChips(ui)
            if (ui.routeLabel.isNotEmpty()) {
                CompassChip(ui.routeLabel, ui.routeBearing ?: 0f)
            }
        }
    }
}

@Composable
private fun SurvivorStatusCardsRow(cards: List<SurvivorHudCard>) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        for (c in cards) {
            val (stateText, stateCol, bgCol) = when (c.health) {
                HealthState.HEALTHY -> Triple("健康", SIGNAL_GREEN, Color(0x99101E18))
                HealthState.INJURED -> Triple("受伤", ORANGE, Color(0xB328190E))
                HealthState.DOWNED -> Triple("倒地", SIGNAL_RED, Color(0xCC331010))
                HealthState.CHAIRED -> Triple("挂椅 ${(c.chairProgress * 100).toInt()}%", SIGNAL_RED, Color(0xD93C0D0D))
                HealthState.ELIMINATED -> Triple("☠ 已淘汰", MUTED, Color(0x88151A1F))
            }
            Column(
                modifier = Modifier
                    .weight(1f)
                    .clip(RoundedCornerShape(8.dp))
                    .background(bgCol)
                    .border(1.dp, stateCol.copy(alpha = 0.78f), RoundedCornerShape(8.dp))
                    .padding(horizontal = 8.dp, vertical = 4.dp),
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        text = buildString {
                            append(c.name)
                            if (c.carryingKey) append(" 🔑")
                            if (c.beingChased) append(" 👁")
                        },
                        color = CREAM,
                        fontSize = 13.sp,
                        fontWeight = FontWeight.Bold,
                    )
                    Text(
                        text = stateText,
                        color = stateCol,
                        fontSize = 12.sp,
                        fontWeight = FontWeight.Bold,
                    )
                }
                if (c.health == HealthState.CHAIRED) {
                    Spacer(modifier = Modifier.height(3.dp))
                    Box(
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(5.dp)
                            .clip(RoundedCornerShape(3.dp))
                            .background(Color(0xFF2B1B1B))
                    ) {
                        Box(
                            modifier = Modifier
                                .fillMaxWidth(c.chairProgress.coerceIn(0f, 1f))
                                .fillMaxSize()
                                .background(SIGNAL_RED)
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun CarriageMinimapBar(ui: GothicHudState) {
    val carNames = listOf("西货运", "专列", "中央厅", "东花园", "北站台")
    val carIndices = listOf(0, 1, 2, 3, 4)
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(5.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        for (slot in carIndices.indices) {
            val ci = carIndices[slot]
            val here = ui.playerDistrictIdx == ci
            val escCount = ui.districtEscCounts.getOrElse(ci) { 0 }
            val hasKey = ui.districtCipherFlags.getOrElse(ci) { false }
            val borderCol = when {
                here -> AMBER
                escCount > 0 -> SIGNAL_RED.copy(alpha = 0.85f)
                else -> BRASS.copy(alpha = 0.35f)
            }
            val bgCol = if (here) Color(0xCC2A1E10) else Color(0x99101920)
            Row(
                modifier = Modifier
                    .weight(1f)
                    .clip(RoundedCornerShape(7.dp))
                    .background(bgCol)
                    .border(1.dp, borderCol, RoundedCornerShape(7.dp))
                    .padding(horizontal = 7.dp, vertical = 2.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                Text(
                    text = if (here) "★ ${carNames[slot]}" else carNames[slot],
                    color = if (here) AMBER else CREAM.copy(alpha = 0.85f),
                    fontSize = 11.sp,
                    fontWeight = if (here) FontWeight.Bold else FontWeight.Medium,
                )
                Row(horizontalArrangement = Arrangement.spacedBy(3.dp)) {
                    if (hasKey) Text(text = "⚡", fontSize = 10.sp)
                    if (escCount > 0) {
                        Text(text = "●$escCount", color = SIGNAL_RED, fontSize = 11.sp, fontWeight = FontWeight.Bold)
                    }
                }
            }
        }
    }
}

@Composable
private fun PresenceAndGazeChip(ui: GothicHudState) {
    Row(
        modifier = Modifier
            .clip(RoundedCornerShape(9.dp))
            .background(Color(0x99101920))
            .padding(horizontal = 8.dp, vertical = 3.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        val statusDot = when {
            ui.hunterStunTimer > 0f -> SIGNAL_RED
            ui.bladeWipeTimer > 0f -> ORANGE
            ui.gazeOnTarget -> AMBER
            else -> MUTED
        }
        Box(
            modifier = Modifier
                .size(8.dp)
                .clip(CircleShape)
                .background(statusDot)
        )
        Spacer(modifier = Modifier.width(6.dp))
        val statusText = when {
            ui.hunterStunTimer > 0f -> "眩晕 ${"%.1f".format(ui.hunterStunTimer)}s"
            ui.bladeWipeTimer > 0f -> "擦刀 ${"%.1f".format(ui.bladeWipeTimer)}s"
            ui.carryingName != null -> "牵起 ${ui.carryingName} ${(ui.carryStruggle * 100).toInt()}%"
            else -> "存在感 ${(ui.presence / 25)}%"
        }
        Text(text = statusText, color = if (ui.bladeWipeTimer > 0f || ui.hunterStunTimer > 0f) ORANGE else CREAM, fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
    }
}

@Composable
private fun VrAbilityChips(ui: GothicHudState) {
    Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        Text(
            text = if (ui.lanternPulseReady) "红灯透视✓" else "充能中",
            color = if (ui.lanternPulseReady) SIGNAL_RED else CREAM.copy(alpha = 0.45f),
            fontSize = 12.sp,
            fontWeight = FontWeight.SemiBold,
        )
        Text(
            text = if (ui.dashReady) (if (ui.presenceTier >= 1) "B瞬闪✓" else "B冲刺✓") else "冷却",
            color = if (ui.dashReady) AMBER else CREAM.copy(alpha = 0.45f),
            fontSize = 12.sp,
            fontWeight = FontWeight.SemiBold,
        )
    }
}

@Composable
private fun CompassChip(label: String, bearingDeg: Float) {
    Row(
        modifier = Modifier
            .clip(RoundedCornerShape(9.dp))
            .background(Color(0x99101920))
            .padding(horizontal = 8.dp, vertical = 3.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Canvas(modifier = Modifier.size(16.dp)) {
            rotate(degrees = -bearingDeg) {
                drawLine(
                    color = AMBER,
                    start = Offset(size.width * 0.5f, size.height * 0.85f),
                    end = Offset(size.width * 0.5f, size.height * 0.15f),
                    strokeWidth = 2.4f,
                )
                drawCircle(color = AMBER, radius = 2.8f, center = Offset(size.width * 0.5f, size.height * 0.18f))
            }
        }
        Spacer(modifier = Modifier.width(5.dp))
        Text(text = label, color = CREAM, fontSize = 12.sp)
    }
}

@Composable
fun ReticleHudPanel(ui: GothicHudState) {
    if (ui.gameOver) return
    val color = when {
        ui.hunterStunTimer > 0f -> SIGNAL_RED
        ui.bladeWipeTimer > 0f -> ORANGE
        ui.gazePressure > 0.72f -> SIGNAL_RED
        ui.gazeOnTarget -> AMBER
        else -> CREAM.copy(alpha = 0.72f)
    }
    Column(
        modifier = Modifier.fillMaxSize(),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        if (ui.eventBanner.isNotEmpty()) {
            Text(
                text = ui.eventBanner,
                color = Color.White,
                fontSize = 15.sp,
                fontWeight = FontWeight.Bold,
                modifier = Modifier
                    .clip(RoundedCornerShape(10.dp))
                    .background(Color(0xD98E1410))
                    .border(1.2.dp, AMBER, RoundedCornerShape(10.dp))
                    .padding(horizontal = 10.dp, vertical = 3.dp),
            )
            Spacer(modifier = Modifier.height(6.dp))
        }
        Canvas(modifier = Modifier.size(58.dp)) {
            val stroke = 2.6f
            drawCircle(color = color.copy(alpha = 0.55f), radius = size.minDimension * 0.40f, style = Stroke(width = stroke))
            drawCircle(color = color, radius = 3.0f)
            if (ui.gazePressure > 0.02f) {
                drawArc(
                    color = color,
                    startAngle = -90f,
                    sweepAngle = 360f * ui.gazePressure,
                    useCenter = false,
                    topLeft = Offset(4f, 4f),
                    size = Size(size.width - 8f, size.height - 8f),
                    style = Stroke(width = 6.0f),
                )
            }
        }
        val subLabel = when {
            ui.hunterStunTimer > 0f -> "💥 砸板眩晕 (${"%.1f".format(ui.hunterStunTimer)}s)"
            ui.bladeWipeTimer > 0f -> "🔪 擦刀硬直 (${"%.1f".format(ui.bladeWipeTimer)}s)"
            ui.gazeActionLabel.isNotEmpty() -> ui.gazeActionLabel
            else -> ""
        }
        if (subLabel.isNotEmpty()) {
            Spacer(modifier = Modifier.height(4.dp))
            Text(
                text = subLabel,
                color = if (ui.gazePressure > 0.72f || ui.hunterStunTimer > 0f) SIGNAL_RED else AMBER,
                fontSize = 13.sp,
                fontWeight = FontWeight.Bold,
                modifier = Modifier
                    .clip(RoundedCornerShape(8.dp))
                    .background(Color(0xCC0D141B))
                    .border(1.dp, color.copy(alpha = 0.75f), RoundedCornerShape(8.dp))
                    .padding(horizontal = 8.dp, vertical = 2.dp),
            )
        }
    }
}

@Composable
fun PromptHudPanel(ui: GothicHudState) {
    if (ui.gameOver || ui.prompt.isEmpty()) return
    Box(
        modifier = Modifier
            .fillMaxSize()
            .clip(RoundedCornerShape(12.dp))
            .background(if (ui.redFlashAlpha > 0.1f) Color(0xE84B1010) else PANEL_BG)
            .border(1.dp, if (ui.detentionActive) SIGNAL_RED else BRASS.copy(alpha = 0.55f), RoundedCornerShape(12.dp))
            .padding(horizontal = 16.dp, vertical = 8.dp),
        contentAlignment = Alignment.Center,
    ) {
        Text(text = ui.prompt, color = CREAM, fontSize = 14.sp, fontWeight = FontWeight.Medium, maxLines = 1)
    }
}

@Composable
fun ResultHudPanel(ui: GothicHudState) {
    if (!ui.gameOver) return
    Box(
        modifier = Modifier
            .fillMaxSize()
            .clip(RoundedCornerShape(22.dp))
            .background(Color(0xF20D151C))
            .border(2.dp, BRASS.copy(alpha = 0.85f), RoundedCornerShape(22.dp))
            .padding(horizontal = 28.dp, vertical = 22.dp),
        contentAlignment = Alignment.Center,
    ) {
        Column(
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Text(
                text = ui.resultTitle,
                color = if (ui.resultTitle.contains("监管者")) AMBER else SIGNAL_RED,
                fontSize = 42.sp,
                fontWeight = FontWeight.Bold,
            )
            Text(text = ui.resultSub, color = CREAM, fontSize = 21.sp)
            Spacer(modifier = Modifier.height(6.dp))
            Text(
                text = if (ui.handsActive) "右手捏合重新开始" else "按手柄 A 键重新开始",
                color = MUTED,
                fontSize = 18.sp,
            )
        }
    }
}


@Composable
fun ComfortVignettePanel(ui: GothicHudState) {
    val alpha = ui.comfortVignette.coerceIn(0f, 0.85f)
    if (alpha < 0.02f) return
    Canvas(modifier = Modifier.fillMaxSize()) {
        val radius = size.maxDimension * (0.72f - alpha * 0.24f)
        drawRect(
            brush = Brush.radialGradient(
                colorStops = arrayOf(
                    0.0f to Color.Transparent,
                    0.52f to Color.Transparent,
                    0.82f to Color.Black.copy(alpha = alpha * 0.72f),
                    1.0f to Color.Black.copy(alpha = (alpha * 1.15f).coerceAtMost(0.92f)),
                ),
                center = center,
                radius = radius.coerceAtLeast(10f),
            ),
        )
    }
}
