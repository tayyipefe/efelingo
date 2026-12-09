// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr

import android.content.Context

/**
 * Where a phone takes the game's picture from: "ps5" (its own link to the PS5) or "screen" (recording this screen,
 * which Sony's own Remote Play turns black). The Google Play build never records the screen, so it does not ask
 * for that permission at all.
 */
object ScreenSource {
    /** "" when this build has neither way. */
    fun source(saved: String, ps5Link: Boolean, canRecord: Boolean): String = when {
        !canRecord -> if (ps5Link) "ps5" else ""
        !ps5Link -> "screen"
        else -> saved
    }

    /** False only in the Google Play build (src/play/res). */
    fun canRecord(context: Context): Boolean = context.resources.getBoolean(R.bool.records_screen)
}
