// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-05
package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** The phone's screen stays on while the PS5 is read, and may turn black while the Turkish goes to the TV. */
class ScreenDimmerTest {
    @Test fun theScreenStaysOnOnlyWhileThePs5IsRead() {
        assertTrue(ScreenDimmer.keepOn(working = true, readsPs5 = true))
        assertFalse(ScreenDimmer.keepOn(working = true, readsPs5 = false))
        assertFalse(ScreenDimmer.keepOn(working = false, readsPs5 = true))
    }

    @Test fun itDarkensOnlyWhenTheTurkishIsNotOnThisPhone() {
        assertTrue(ScreenDimmer.allowed(working = true, readsPs5 = true, task = "reader"))
        assertFalse(ScreenDimmer.allowed(working = true, readsPs5 = true, task = "solo"))
        assertFalse(ScreenDimmer.allowed(working = false, readsPs5 = true, task = "reader"))
    }

    @Test fun darkeningIsRefusedWhenNotAllowedOrAlreadyDark() {
        val dimmer = ScreenDimmer()
        assertFalse(dimmer.dim(0.6f, allowed = false))
        assertTrue(dimmer.dim(0.6f, allowed = true))
        assertFalse(dimmer.dim(0.6f, allowed = true))
        assertTrue(dimmer.isDimmed)
    }

    @Test fun wakingGivesTheBrightnessBack() {
        val dimmer = ScreenDimmer()
        assertNull(dimmer.wake(stopped = false))
        dimmer.dim(-1f, allowed = true)
        assertEquals(-1f, dimmer.wake(stopped = false)!!, 0f)
        assertFalse(dimmer.isDimmed)
    }

    @Test fun theFirstPictureDarkensOncePerSession() {
        val dimmer = ScreenDimmer()
        assertTrue(dimmer.streamingStarted(auto = true, allowed = true, brightness = 0.5f))
        dimmer.wake(stopped = false)
        assertFalse(dimmer.streamingStarted(auto = true, allowed = true, brightness = 0.5f))
        dimmer.wake(stopped = true)
        assertTrue(dimmer.streamingStarted(auto = true, allowed = true, brightness = 0.5f))
    }

    @Test fun theFirstPictureLeavesTheScreenWhenTheSettingIsOff() =
        assertFalse(ScreenDimmer().streamingStarted(auto = false, allowed = true, brightness = 0.5f))

    @Test fun theHintMovesEachTime() {
        val dimmer = ScreenDimmer()
        dimmer.dim(0.5f, allowed = true)
        val first = dimmer.hintSpot
        dimmer.wake(stopped = false)
        dimmer.dim(0.5f, allowed = true)
        assertNotEquals(first, dimmer.hintSpot)
    }
}
