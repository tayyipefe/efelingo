package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class SightTest {
    // how large the pictures are ------------------------------------------------------------
    @Test fun aTelevisionIsReadAsItIs() = assertEquals(1920 to 1080, captureSize(1920, 1080, 1080))

    @Test fun aLargeScreenIsMadeSmaller() = assertEquals(1920 to 1080, captureSize(3840, 2160, 1080))

    @Test fun aLongPhoneKeepsTheHeightOfItsLetters() = assertEquals(2400 to 1080, captureSize(2400, 1080, 1080))

    /** The question "may it record?" can turn the phone upright just when the reading begins. */
    @Test fun aPhoneThatStandsUprightForAMomentIsReadLying() = assertEquals(2400 to 1080, captureSize(1080, 2400, 1080))

    // where the game is -----------------------------------------------------------------------
    @Test fun onATelevisionTheGameIsTheWholePicture() = assertEquals(Box(0f, 0f, 1f, 1f), gameArea(1920, 1080))

    @Test fun onALongPhoneTheGameStandsInTheMiddle() {
        val area = gameArea(2400, 1080)
        assertEquals(0.1f, area.x, 0.001f)
        assertEquals(0.8f, area.w, 0.001f)
        assertEquals(1f, area.h, 0.001f)
    }

    @Test fun onATallTabletTheBarsAreAboveAndBelow() {
        val area = gameArea(1440, 1080)
        assertEquals(0.75f, area.h, 0.001f)
        assertEquals(0.125f, area.y, 0.001f)
    }

    @Test fun aPlaceInTheGameIsFoundOnThePhone() {
        val box = Box(0.5f, 0.8f, 0.25f, 0.1f).within(Box(0.1f, 0f, 0.8f, 1f))
        assertEquals(0.5f, box.x, 0.001f)
        assertEquals(0.8f, box.y, 0.001f)
        assertEquals(0.2f, box.w, 0.001f)
    }

    // what was seen -----------------------------------------------------------------------------
    @Test fun beforeAnythingWasSeenItSaysWhatToDo() = assertTrue("Remote Play'i aç" in Sight().text())

    @Test fun aBlackGameIsTold() {
        val sight = Sight()
        sight.look(0.0, false, 1920, 1080)      // the home screen on the way to the game
        sight.look(3.0, true, 1920, 1080)
        sight.pause(40.0)                       // a black screen that stands still gives one picture only
        assertTrue("SİYAH" in sight.text())
    }

    @Test fun aBlackGameIsToldThoughTheWayToItWasSeen() {
        val sight = Sight()
        sight.look(0.0, false, 1920, 1080)      // Remote Play connects for half a minute
        sight.look(30.0, true, 1920, 1080)
        sight.pause(50.0)
        assertTrue("SİYAH" in sight.text())
    }

    @Test fun aGameThatIsSeenIsToldWithItsLastWords() {
        val sight = Sight()
        sight.look(0.0, true, 1920, 1080)       // a short black while the game loads
        sight.look(2.0, false, 1920, 1080)
        sight.read(85, listOf("CAL - Stay close."))
        sight.pause(30.0)
        val text = sight.text()
        assertTrue("SİYAH" !in text && "1920x1080" in text && "85 ms" in text && "Stay close." in text)
    }

    @Test fun theTimeInTheNotebookIsNotCounted() {
        val sight = Sight()
        sight.look(0.0, true, 1920, 1080)
        sight.pause(5.0)
        sight.look(500.0, false, 1920, 1080)    // minutes later, a second try
        sight.pause(520.0)
        assertTrue("SİYAH" !in sight.text())
    }

    @Test fun aNewTryAfterTheNotebookBeginsAgain() {
        val sight = Sight()
        sight.look(0.0, true, 1920, 1080)
        sight.pause(100.0)
        sight.look(120.0, false, 1600, 720)
        sight.pause(130.0)
        assertTrue("SİYAH" !in sight.text() && "1600x720" in sight.text())
    }

    @Test fun aSeenGameWithoutTextsIsToldToo() {
        val sight = Sight()
        sight.look(0.0, false, 1920, 1080)
        sight.read(80, emptyList())
        sight.pause(10.0)
        assertTrue("Henüz yazı okunmadı" in sight.text())
    }
}
