package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** The Yardım page tells the steps of the way this device really works. */
class HelpTextTest {
    @Test fun aPhoneReadingThePs5IsNotSentToRemotePlay() {
        val text = HelpText.steps(readsPs5 = true, television = false)
        assertFalse(text, "Remote Play" in text)
        assertTrue(text, "Başla sayfasındaki adımları" in text)
    }

    @Test fun aPhoneReadingTheScreenStillOpensRemotePlay() =
        assertTrue("Remote Play" in HelpText.steps(readsPs5 = false, television = false))

    @Test fun noLaptopFileOrAdbCommandIsNamedForAStoreUser() {
        val texts = listOf(true, false).flatMap { reads -> listOf(true, false).map { tv -> HelpText.steps(reads, tv) } } +
            HelpText.OVERLAY_HIDDEN
        for (text in texts) {
            assertFalse(text, "TVye-Kur.bat" in text)
            assertFalse(text, "adb" in text)
            assertFalse(text, "laptop" in text.lowercase())
        }
    }

    @Test fun theTelevisionIsToldThatThePhoneGivesThePermission() {
        val steps = HelpText.steps(readsPs5 = false, television = true)
        assertTrue(steps, "Televizyonu bul" in steps)
        assertTrue(HelpText.OVERLAY_HIDDEN, "Televizyonu bul" in HelpText.OVERLAY_HIDDEN)
        assertTrue(HelpText.OVERLAY_HIDDEN, "Her zaman izin ver" in HelpText.OVERLAY_HIDDEN)
    }

    @Test fun whileTheTelevisionShowsTheGameItsNoteSaysHowToGoBack() {
        assertEquals("Çalışıyor", HelpText.note("Çalışıyor", screenPlaying = false))
        val note = HelpText.note("Çalışıyor", screenPlaying = true)
        assertTrue(note, note.startsWith("Çalışıyor"))
        assertTrue(note, "Geri" in note)
    }
}
