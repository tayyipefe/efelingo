// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-05
package com.efe.altyazitr

import kotlin.math.max

/**
 * Rules for the phone's screen while it reads the PS5. A screen that turns off stops the app and the
 * low-latency Wi-Fi, which drops the PS5, so it stays on; when the Turkish goes to the TV it may turn black.
 */
class ScreenDimmer {
    var isDimmed = false
        private set
    var count = 0
        private set
    private var kept = 0f
    private var autoDone = false

    /** Turns the screen black, keeping [brightness] to give back; false when not allowed or already black. */
    fun dim(brightness: Float, allowed: Boolean): Boolean {
        if (!allowed || isDimmed) return false
        kept = brightness
        isDimmed = true
        count++
        return true
    }

    /** The PS5's picture came in: darkens once per session when [auto] is on. */
    fun streamingStarted(auto: Boolean, allowed: Boolean, brightness: Float): Boolean {
        if (!auto || !allowed || autoDone) return false
        autoDone = true
        return dim(brightness, allowed = true)
    }

    /** Lights the screen; returns the brightness kept, or null when it was not black. [stopped]: reading ended. */
    fun wake(stopped: Boolean): Float? {
        if (stopped) autoDone = false
        if (!isDimmed) return null
        isDimmed = false
        return kept
    }

    /** Where the faint hint stands, as parts of the width and height; moves each time against burn-in. */
    val hintSpot: Pair<Float, Float> get() = HINT_SPOTS[max(0, count - 1) % HINT_SPOTS.size]

    companion object {
        const val DIMMED_BRIGHTNESS = 0.01f
        const val HINT_MS = 4000L
        private val HINT_SPOTS = listOf(
            0.5f to 0.5f, 0.3f to 0.3f, 0.7f to 0.7f, 0.7f to 0.3f, 0.3f to 0.7f, 0.5f to 0.2f, 0.5f to 0.8f,
        )

        fun keepOn(working: Boolean, readsPs5: Boolean) = working && readsPs5

        fun allowed(working: Boolean, readsPs5: Boolean, task: String) = keepOn(working, readsPs5) && task == "reader"
    }
}
