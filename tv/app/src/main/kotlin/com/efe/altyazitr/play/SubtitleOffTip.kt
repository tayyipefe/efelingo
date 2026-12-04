// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
package com.efe.altyazitr.play

/**
 * The game's own subtitles are probably off: the PS5's picture comes, yet no subtitle was read for [quietMs].
 * Efelingo reads the subtitles on the screen, not the voices. Every line read starts the quiet time again; without a
 * picture nothing is told, since then the link is the problem and the status line says so.
 */
class SubtitleOffTip(private val quietMs: Long = 180_000) {
    private var since: Long? = null

    /** The picture comes; the first call starts the quiet time. */
    @Synchronized fun streaming(nowMs: Long) {
        if (since == null) since = nowMs
    }

    /** A subtitle was read. */
    @Synchronized fun line(nowMs: Long) {
        if (since != null) since = nowMs
    }

    /** The picture stopped coming. */
    @Synchronized fun stopped() {
        since = null
    }

    @Synchronized fun shouldTell(nowMs: Long): Boolean = since?.let { nowMs - it >= quietMs } ?: false

    companion object {
        const val TEXT = "Altyazı görünmüyor. Oyunda altyazıyı aç."
    }
}
