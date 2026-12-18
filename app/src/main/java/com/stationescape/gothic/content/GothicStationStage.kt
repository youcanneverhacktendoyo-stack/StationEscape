package com.stationescape.gothic.content

import android.app.Activity
import android.content.pm.PackageManager
import android.util.Log
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.platform.LocalContext
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import com.pico.spatial.core.ecs.AnchorComponent
import com.pico.spatial.core.ecs.AttachmentPanelComponent
import com.pico.spatial.core.ecs.Entity
import com.pico.spatial.core.math.Vector3
import com.pico.spatial.tracking.DataProvider
import com.pico.spatial.tracking.controller.ControllerTrackingData
import com.pico.spatial.tracking.controller.ControllerTrackingProvider
import com.pico.spatial.tracking.eye.EyeTrackingData
import com.pico.spatial.tracking.eye.EyeTrackingProvider
import com.pico.spatial.tracking.hand.HandTrackingData
import com.pico.spatial.tracking.hand.HandTrackingProvider
import com.pico.spatial.tracking.hmd.HMDTrackingData
import com.pico.spatial.tracking.hmd.HMDTrackingProvider
import com.pico.spatial.ui.foundation.content.SpatialView
import com.pico.spatial.ui.foundation.content.panelSize
import com.pico.spatial.ui.platform.LengthUnit
import com.pico.spatial.ui.platform.LocalHandControllerHaptic
import com.pico.spatial.ui.platform.LocalStageUpperLimbRenderModelManager
import com.pico.spatial.ui.platform.ability.UpperLimbRenderMode
import com.stationescape.gothic.game.GothicHaptics
import com.stationescape.gothic.game.AssetLoader
import com.stationescape.gothic.game.GameEngine
import com.stationescape.gothic.game.StationWorld
import com.stationescape.gothic.game.StationWorldFactory
import com.stationescape.gothic.game.TrackingRig
import com.stationescape.gothic.ui.ComfortVignettePanel
import com.stationescape.gothic.ui.PromptHudPanel
import com.stationescape.gothic.ui.ResultHudPanel
import com.stationescape.gothic.ui.ReticleHudPanel
import com.stationescape.gothic.ui.StatusHudPanel
import com.stationescape.gothic.ui.rememberGothicHudState
import androidx.compose.runtime.withFrameNanos

private const val STAGE_TAG = "GothicStation"
private const val EYE_PERMISSION = "com.picovr.permission.EYE_TRACKING"
private const val HAND_PERMISSION = "com.picovr.permission.HAND_TRACKING"

private const val PANEL_STATUS = "gothic-hud-status"
private const val PANEL_PROMPT = "gothic-hud-prompt"
private const val PANEL_RETICLE = "gothic-hud-reticle"
private const val PANEL_RESULT = "gothic-hud-result"
private const val PANEL_VIGNETTE = "gothic-hud-vignette"

@Composable
fun GothicStationStage() {
    val worldHolder = remember { arrayOfNulls<StationWorld>(1) }
    val hudRoots = remember { mutableListOf<Entity>() }
    val resultAnchorHolder = remember { arrayOfNulls<Entity>(1) }
    val vignetteAnchorHolder = remember { arrayOfNulls<Entity>(1) }
    val hudUi = rememberGothicHudState()

    val statusSize = panelSize(0.48f, 0.112f, LengthUnit.Meters)
    val promptSize = panelSize(0.48f, 0.052f, LengthUnit.Meters)
    val reticleSize = panelSize(0.22f, 0.12f, LengthUnit.Meters)
    val resultSize = panelSize(0.68f, 0.38f, LengthUnit.Meters)
    val vignetteSize = panelSize(1.50f, 1.15f, LengthUnit.Meters)

    val context = LocalContext.current
    val controllerHaptic = LocalHandControllerHaptic.current
    val upperLimbManager = LocalStageUpperLimbRenderModelManager.current
    LaunchedEffect(upperLimbManager) {
        val res = upperLimbManager.setUpperLimbRenderMode(UpperLimbRenderMode.Hidden)
        Log.i(STAGE_TAG, "setUpperLimbRenderMode(Hidden) -> $res")
    }
    LaunchedEffect(Unit) {
        val activity = context as? Activity ?: return@LaunchedEffect
        val needed = listOf(EYE_PERMISSION, HAND_PERMISSION).filter {
            ContextCompat.checkSelfPermission(activity, it) != PackageManager.PERMISSION_GRANTED
        }
        if (needed.isNotEmpty()) {
            ActivityCompat.requestPermissions(activity, needed.toTypedArray(), 7201)
        }
    }

    LaunchedEffect(hudUi.gameOver) {
        resultAnchorHolder[0]?.enabled = hudUi.gameOver
    }
    LaunchedEffect(hudUi.comfortVignette > 0.02f) {
        vignetteAnchorHolder[0]?.enabled = hudUi.comfortVignette > 0.02f
    }

    // VSync-locked Choreographer frame loop (eliminates delay(16) frame-pacing jitter!).
    // Cap only pathological gaps at 50ms (matches GameEngine's own clamp): capping at 33ms would
    // silently slow-motion the whole simulation and make the QA FPS readout flat 30 whenever the
    // Spatial runtime renders the stereo scene below 30fps.
    LaunchedEffect(Unit) {
        var lastNanos = 0L
        while (true) {
            withFrameNanos { frameNanos ->
                if (lastNanos != 0L) {
                    val dt = ((frameNanos - lastNanos) / 1_000_000_000f).coerceIn(0.001f, 0.05f)
                    GameEngine.tick(dt)
                }
                lastNanos = frameNanos
            }
        }
    }

    val hmdProvider = remember { HMDTrackingProvider() }
    val controllerProvider = remember { ControllerTrackingProvider() }
    val eyeProvider = remember { EyeTrackingProvider() }
    val handProvider = remember { HandTrackingProvider() }

    val hmdListener = remember { DataProvider.DataListener<HMDTrackingData> { TrackingRig.onHmd(it) } }
    val ctrlListener = remember { DataProvider.DataListener<ControllerTrackingData> { TrackingRig.onControllers(it) } }
    val eyeListener = remember { DataProvider.DataListener<EyeTrackingData> { TrackingRig.onEye(it) } }
    val handListener = remember { DataProvider.DataListener<HandTrackingData> { TrackingRig.onHands(it) } }
    val actionListener = remember {
        ControllerTrackingProvider.ControllerActionListener { TrackingRig.onAction(it) }
    }

    DisposableEffect(Unit) {
        GothicHaptics.attach(controllerHaptic)
        hmdProvider.addListener(hmdListener)
        hmdProvider.start()

        controllerProvider.addListener(ctrlListener)
        controllerProvider.addControllerActionListener(actionListener)
        controllerProvider.start()

        eyeProvider.addListener(eyeListener)
        eyeProvider.start()

        handProvider.addListener(handListener)
        handProvider.start()

        onDispose {
            hmdProvider.removeListener(hmdListener)
            hmdProvider.stop()
            controllerProvider.removeControllerActionListener(actionListener)
            controllerProvider.removeListener(ctrlListener)
            controllerProvider.stop()
            eyeProvider.removeListener(eyeListener)
            eyeProvider.stop()
            handProvider.removeListener(handListener)
            handProvider.stop()

            GothicHaptics.detach()
            GameEngine.detach()
            hudRoots.forEach { it.destroy(true) }
            hudRoots.clear()
            worldHolder[0]?.dispose()
            worldHolder[0] = null
        }
    }

    SpatialView(
        initial = { content, attachments ->
            fun anchorPanel(id: String, offset: Vector3) {
                val anchor = Entity()
                anchor.components.set(AnchorComponent().apply { positionOffset = offset })
                attachments.entity(id)?.let { anchor.addChild(it) }
                content.addEntity(anchor)
                hudRoots.add(anchor)
            }

            anchorPanel(PANEL_STATUS, Vector3(0f, 0.345f, -1.04f))
            anchorPanel(PANEL_PROMPT, Vector3(0f, -0.345f, -1.02f))
            anchorPanel(PANEL_RETICLE, Vector3(0f, 0f, -0.78f))
            val resAnchor = Entity()
            resAnchor.components.set(AnchorComponent().apply { positionOffset = Vector3(0f, 0f, -0.85f) })
            attachments.entity(PANEL_RESULT)?.let { resAnchor.addChild(it) }
            resAnchor.enabled = false
            content.addEntity(resAnchor)
            hudRoots.add(resAnchor)
            resultAnchorHolder[0] = resAnchor
            val vigAnchor = Entity()
            vigAnchor.components.set(AnchorComponent().apply { positionOffset = Vector3(0f, 0f, -0.62f) })
            attachments.entity(PANEL_VIGNETTE)?.let { vigAnchor.addChild(it) }
            vigAnchor.enabled = false
            content.addEntity(vigAnchor)
            hudRoots.add(vigAnchor)
            vignetteAnchorHolder[0] = vigAnchor

            if (worldHolder[0] == null) {
                val assets = AssetLoader()
                try {
                    assets.loadAll()
                    val built = StationWorldFactory.build(assets)
                    worldHolder[0] = built
                    content.addEntity(built.root)
                    GameEngine.attach(built)
                    Log.i(STAGE_TAG, "GothicStation 3D world attached")
                } finally {
                    assets.disposeTemplates()
                }
            } else {
                worldHolder[0]?.let { content.addEntity(it.root) }
            }
        },
        attachments = {
            AttachmentPanel(
                id = PANEL_STATUS,
                size = statusSize,
                alignment = AttachmentPanelComponent.Alignment.CENTER,
            ) { StatusHudPanel(hudUi) }

            AttachmentPanel(
                id = PANEL_PROMPT,
                size = promptSize,
                alignment = AttachmentPanelComponent.Alignment.CENTER,
            ) { PromptHudPanel(hudUi) }

            AttachmentPanel(
                id = PANEL_RETICLE,
                size = reticleSize,
                alignment = AttachmentPanelComponent.Alignment.CENTER,
            ) { ReticleHudPanel(hudUi) }

            AttachmentPanel(
                id = PANEL_RESULT,
                size = resultSize,
                alignment = AttachmentPanelComponent.Alignment.CENTER,
            ) { ResultHudPanel(hudUi) }

            AttachmentPanel(
                id = PANEL_VIGNETTE,
                size = vignetteSize,
                alignment = AttachmentPanelComponent.Alignment.CENTER,
            ) { ComfortVignettePanel(hudUi) }
        },
    )
}
