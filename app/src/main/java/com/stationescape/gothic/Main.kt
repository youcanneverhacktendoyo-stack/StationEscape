package com.stationescape.gothic

import com.pico.spatial.ui.design.PicoTheme
import com.pico.spatial.ui.foundation.dsl.Immersion
import com.pico.spatial.ui.foundation.dsl.SpatialAppScope
import com.pico.spatial.ui.foundation.dsl.Stage
import com.pico.spatial.ui.platform.ability.UpperLimbRenderMode
import com.stationescape.gothic.content.GothicStationStage

fun mainApp(scope: SpatialAppScope) =
    with(scope) {
        Stage(
            id = "GothicStationStage",
            immersion = Immersion(100, 100, 100),
            upperLimbRenderMode = UpperLimbRenderMode.Hidden,
        ) {
            PicoTheme {
                GothicStationStage()
            }
        }
    }
