package com.stationescape.gothic.platform

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.ApplicationInfo
import android.os.Bundle
import android.view.KeyEvent
import androidx.core.content.ContextCompat
import com.pico.spatial.ui.platform.stub.SpatialLaunchActivity
import com.stationescape.gothic.game.DebugInput

class LaunchActivity : SpatialLaunchActivity() {
    private val debugReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            val command = intent.getStringExtra("cmd") ?: return
            DebugInput.enqueue(command)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if ((applicationInfo.flags and ApplicationInfo.FLAG_DEBUGGABLE) != 0) {
            ContextCompat.registerReceiver(
                this,
                debugReceiver,
                IntentFilter("com.stationescape.gothic.DEBUG"),
                ContextCompat.RECEIVER_EXPORTED,
            )
        }
    }

    override fun onDestroy() {
        if ((applicationInfo.flags and ApplicationInfo.FLAG_DEBUGGABLE) != 0) {
            unregisterReceiver(debugReceiver)
        }
        super.onDestroy()
    }

    override fun dispatchKeyEvent(event: KeyEvent): Boolean {
        if (DebugInput.handleKey(event)) return true
        return super.dispatchKeyEvent(event)
    }
}
