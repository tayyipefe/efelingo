package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class SightTest {
    // before the first picture -------------------------------------------------------------
    @Test fun readingTheScreenWaitsForRemotePlay() = assertTrue("PS Remote Play" in Sight().text(fromPs5 = false))

    @Test fun readingThePs5DoesNotSendToRemotePlay() {
        val text = Sight().text(fromPs5 = true)
        assertTrue(text, "PS Remote Play" !in text && "BAŞLAT" in text)
    }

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
        sight.rest(40.0)                       // a black screen that stands still gives one picture only
        assertTrue("SİYAH" in sight.text())
    }

    @Test fun aBlackGameIsToldThoughTheWayToItWasSeen() {
        val sight = Sight()
        sight.look(0.0, false, 1920, 1080)      // Remote Play connects for half a minute
        sight.look(30.0, true, 1920, 1080)
        sight.rest(50.0)
        assertTrue("SİYAH" in sight.text())
    }

    @Test fun aGameThatIsSeenIsToldWithItsLastWords() {
        val sight = Sight()
        sight.look(0.0, true, 1920, 1080)       // a short black while the game loads
        sight.look(2.0, false, 1920, 1080)
        sight.read(85, listOf("CAL - Stay close."))
        sight.rest(30.0)
        val text = sight.text()
        assertTrue("SİYAH" !in text && "1920x1080" in text && "85 ms" in text && "Stay close." in text)
    }

    @Test fun theTimeInTheNotebookIsNotCounted() {
        val sight = Sight()
        sight.look(0.0, true, 1920, 1080)
        sight.rest(5.0)
        sight.look(500.0, false, 1920, 1080)    // minutes later, a second try
        sight.rest(520.0)
        assertTrue("SİYAH" !in sight.text())
    }

    @Test fun aNewTryAfterTheNotebookBeginsAgain() {
        val sight = Sight()
        sight.look(0.0, true, 1920, 1080)
        sight.rest(100.0)
        sight.look(120.0, false, 1600, 720)
        sight.rest(130.0)
        assertTrue("SİYAH" !in sight.text() && "1600x720" in sight.text())
    }

    @Test fun aSeenGameWithoutTextsIsToldToo() {
        val sight = Sight()
        sight.look(0.0, false, 1920, 1080)
        sight.read(80, emptyList())
        sight.rest(10.0)
        assertTrue("Henüz yazı okunmadı" in sight.text())
    }

    @Test fun anUprightPhoneIsNotCountedAndLosesNothing() {
        val sight = Sight()
        sight.look(0.0, true, 1920, 1080)
        sight.pause(20.0)                       // the list of programs on the way back
        sight.look(60.0, false, 1920, 1080)     // a blink of the notebook before it is there
        sight.rest(61.0)
        assertTrue("SİYAH" in sight.text())
        assertEquals(21, sight.numbers()[0])
        assertEquals(20, sight.numbers()[1])
    }

    @Test fun theBlackSecondsAreAlwaysTold() {
        val sight = Sight()
        sight.look(0.0, true, 1920, 1080)
        sight.look(4.0, false, 1920, 1080)
        sight.rest(60.0)
        assertTrue("4 saniyesi siyah" in sight.text())
    }

    @Test fun itTellsWhetherATryBegins() {
        val sight = Sight()
        assertTrue(sight.look(0.0, false, 1920, 1080))
        assertTrue(!sight.look(1.0, false, 1920, 1080))
        sight.pause(2.0)
        assertTrue(!sight.look(3.0, false, 1920, 1080))
        sight.rest(4.0)
        assertTrue(sight.look(5.0, false, 1920, 1080))
    }

    // is it black? ------------------------------------------------------------------------------
    @Test fun aBlackPictureWithTheLineOfThePhoneIsBlack() =
        assertTrue(isBlack(FloatArray(1024) { if (it in 990..1005) 200f else 0f }))

    @Test fun aNightIsNotBlack() = assertTrue(!isBlack(FloatArray(1024) { 9f }))

    @Test fun aSubtitleOnBlackIsNotBlack() =
        assertTrue(!isBlack(FloatArray(1024) { if (it in 900..930) 60f else 0f }))

    // the last pictures -------------------------------------------------------------------------
    @Test fun theAlbumKeepsTheLastOnesWithTimeBetween() {
        val album = Album<String>(5.0, 4)
        for (second in 0..29) album.offer(second.toDouble()) { "p$second" }
        assertEquals(listOf("p10", "p15", "p20", "p25"), album.all())
    }

    @Test fun aNewTryEmptiesTheAlbum() {
        val album = Album<String>(5.0, 4)
        album.offer(0.0) { "old" }
        album.clear()
        album.offer(1.0) { "new" }
        assertEquals(listOf("new"), album.all())
    }
}
