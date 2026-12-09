// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Test

/** Where the game's picture comes from; the Google Play build never records the screen. */
class ScreenSourceTest {
    @Test fun aBuildThatCannotRecordAlwaysReadsThePs5() {
        assertEquals("ps5", ScreenSource.source("screen", ps5Link = true, canRecord = false))
        assertEquals("ps5", ScreenSource.source("ps5", ps5Link = true, canRecord = false))
    }

    @Test fun withoutThePs5LinkTheScreenIsRecorded() =
        assertEquals("screen", ScreenSource.source("ps5", ps5Link = false, canRecord = true))

    @Test fun otherwiseThePlayersChoiceStands() {
        assertEquals("screen", ScreenSource.source("screen", ps5Link = true, canRecord = true))
        assertEquals("ps5", ScreenSource.source("ps5", ps5Link = true, canRecord = true))
    }

    @Test fun nothingToReadWithNeitherWay() =
        assertEquals("", ScreenSource.source("ps5", ps5Link = false, canRecord = false))
}
