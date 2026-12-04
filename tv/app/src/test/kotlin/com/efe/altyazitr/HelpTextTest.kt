package com.efe.altyazitr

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

    @Test fun theLaptopFileIsNamedOnlyOnTheTelevision() {
        assertFalse("TVye-Kur.bat" in HelpText.steps(readsPs5 = true, television = false))
        assertTrue("TVye-Kur.bat" in HelpText.steps(readsPs5 = false, television = true))
    }
}
