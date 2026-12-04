// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
package com.efe.altyazitr.play

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** A stream without a single subtitle for three minutes means the game's subtitles are off. */
class SubtitleOffTipTest {
    @Test
    fun tipAfterThreeQuietMinutes() {
        val tip = SubtitleOffTip()
        tip.streaming(0)
        assertFalse(tip.shouldTell(179_999))
        assertTrue(tip.shouldTell(180_001))
    }

    @Test
    fun tipResetsWhenALineComes() {
        val tip = SubtitleOffTip()
        tip.streaming(0)
        tip.line(100_000)
        assertFalse(tip.shouldTell(200_000))
    }

    @Test
    fun tipWaitsWhileThereIsNoPicture() {
        val tip = SubtitleOffTip()
        tip.streaming(0)
        tip.stopped()
        assertFalse(tip.shouldTell(500_000))
        tip.streaming(400_000)
        assertFalse(tip.shouldTell(500_000))
    }
}
