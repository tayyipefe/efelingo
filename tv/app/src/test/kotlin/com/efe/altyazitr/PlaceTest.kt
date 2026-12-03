package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class PlaceTest {
    private val english = Box(0.25f, 0.80f, 0.5f, 0.06f)

    @Test fun belowStandsRightUnderTheEnglish() {
        val top = Place("below").top(english, null, 0.06f)!!
        assertTrue(top > english.bottom && top < english.bottom + 0.03f)
    }

    @Test fun belowNeverCoversTheEnglishWhenThereIsNoRoom() {
        assertNull(Place("below").top(Box(0.25f, 0.88f, 0.5f, 0.08f), null, 0.06f))
    }

    @Test fun aboveEndsBeforeTheEnglish() {
        val top = Place("above").top(english, null, 0.06f)!!
        assertTrue(top + 0.06f < english.y && top + 0.06f > english.y - 0.03f)
    }

    @Test fun aboveKeepsRoomForALongerSentence() {
        assertEquals(Place("above").top(english, null, 0.06f)!! - 0.1f, Place("above").top(english, 0.70f, 0.06f)!!, 0.001f)
    }

    @Test fun aMoveShiftsIt() {
        val usual = Place("below").top(english, null, 0.04f)!!
        assertEquals(usual + 0.03f, Place("below", 0.03f).top(english, null, 0.04f)!!, 0.001f)
        assertEquals(usual - 0.005f, Place("below", -0.005f).top(english, null, 0.04f)!!, 0.001f)
    }

    @Test fun aFixedPlaceDoesNotCareAboutTheEnglish() {
        assertEquals(0f, Place("fixed", 0f).top(english, null, 0.06f)!!, 0.001f)
        assertEquals(0.94f, Place("fixed", 1f).top(null, null, 0.06f)!!, 0.001f)
    }

    @Test fun everyPlaceStaysOnTheScreen() {
        for (kind in listOf("below", "above", "fixed", "top", "bottom")) for (move in listOf(-5f, 0f, 5f)) for (box in listOf(null, english)) {
            val top = Place(kind, move).top(box, null, 0.2f) ?: continue
            assertTrue("$kind $move $top", top >= 0f && top + 0.2f <= 1f)
        }
    }

    @Test fun withoutAPlaceOfTheEnglishItStandsAtTheBottom() {
        for (kind in listOf("below", "above")) assertTrue(Place(kind).top(null, null, 0.06f)!! > 0.8f)
    }

    @Test fun whatTheLaptopSendsIsChecked() {
        assertEquals(Place("fixed", 0.4f), Place.sent("fixed", 0.4))
        assertEquals(Place("below", 1f), Place.sent("below", 99.0))
        assertEquals(Place("below", 0f), Place.sent("below", Double.NaN))
        assertNull(Place.sent("anything", 0.0))
        assertNull(Place.sent("", 0.0))
    }
}
