// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class TvHomeTest {
    @Test fun aStoppedScreenAsksForBaslatFirst() {
        val said = TvHome.state("screen", playing = false, laptopName = "")
        assertTrue(said.startsWith("Bekliyor"))
        assertTrue("BAŞLAT" in said)
    }

    @Test fun aWorkingScreenSaysTheSubtitlesComeOverTheGame() {
        val said = TvHome.state("screen", playing = true, laptopName = "")
        assertTrue(said.startsWith("Açık"))
        assertTrue("DURDUR" in said)
    }

    @Test fun aKnownLaptopIsNamed() = assertTrue("Salon" in TvHome.state("screen", playing = true, laptopName = "Salon"))

    @Test fun anotherTaskTellsWhereItIsChanged() {
        val said = TvHome.state("solo", playing = false, laptopName = "")
        assertTrue("Tek başına" in said)
        assertTrue(TvHome.MORE in said)
    }

    @Test fun theCodeIsShownDigitByDigit() = assertEquals(listOf("4", "8", "2", "7"), TvHome.digits("4827"))

    @Test fun anOddCodeIsShownWhole() = assertEquals(listOf("48a"), TvHome.digits("48a"))

    @Test fun theAddressIsSpaced() = assertEquals("Adres: 192 . 168 . 1 . 24", TvHome.address("192.168.1.24"))

    @Test fun noNetworkIsSaidAsItIs() = assertEquals("Adres: ağa bağlı değil", TvHome.address("ağa bağlı değil"))
}
