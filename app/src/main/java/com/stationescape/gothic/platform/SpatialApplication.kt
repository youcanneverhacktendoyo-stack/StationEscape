package com.stationescape.gothic.platform

import android.app.Application
import com.pico.spatial.ui.foundation.dsl.launch
import com.stationescape.gothic.mainApp

class SpatialApplication : Application() {
    override fun onCreate() {
        super.onCreate()
        launch(::mainApp)
    }
}
