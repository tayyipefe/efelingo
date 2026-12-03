package com.efe.altyazitr

import android.accessibilityservice.AccessibilityService
import android.content.Intent
import android.view.KeyEvent
import android.view.accessibility.AccessibilityEvent

/** Watches for one key of the remote control while the game is open; every other key goes to the game. */
class KeyService : AccessibilityService() {
    private val settings by lazy { Settings(this) }

    override fun onKeyEvent(event: KeyEvent): Boolean {
        if (settings.key == 0 || event.keyCode != settings.key || !EyeService.works) return false
        if (event.action == KeyEvent.ACTION_DOWN && event.repeatCount == 0) {
            startService(Intent(this, EyeService::class.java).setAction(EyeService.WHOLE))
        }
        return true
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) = Unit
    override fun onInterrupt() = Unit
}
