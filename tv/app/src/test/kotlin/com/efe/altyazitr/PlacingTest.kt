package com.efe.altyazitr

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Test

/** The Turkish is dragged on a drawn television; where it is left is where it stands over the game. */
class PlacingTest {
    private val english = Box(0.2f, 0.7f, 0.6f, 0.05f)
    private val tall = 0.06f

    private fun shownAt(place: Place, over: Box? = english) = place.top(over, null, tall)!!

    @Test fun draggedUnderTheEnglishItStaysThatFarUnderIt() {
        val place = Placing.dragged(follow = true, top = 0.80f, tall = tall, english = english)
        assertEquals("below", place.kind)
        assertEquals(0.80f, shownAt(place), 1e-4f)
    }

    @Test fun draggedOverTheEnglishItGoesAboveIt() {
        val place = Placing.dragged(follow = true, top = 0.55f, tall = tall, english = english)
        assertEquals("above", place.kind)
        assertEquals(0.55f, shownAt(place), 1e-4f)
    }

    @Test fun followingNeverCoversTheEnglish() {
        val place = Placing.dragged(follow = true, top = 0.72f, tall = tall, english = english)
        assertEquals(english.bottom + Place.GAP, shownAt(place), 1e-4f)
    }

    @Test fun followingStaysOnTheScreen() {
        val place = Placing.dragged(follow = true, top = 0.98f, tall = tall, english = english)
        assertNotNull(place.top(english, null, tall))
        assertEquals(Place.LOWEST - tall, shownAt(place), 1e-4f)
    }

    @Test fun aFixedPlaceStaysWhereItWasLeftWhereverTheEnglishIs() {
        val place = Placing.dragged(follow = false, top = 0.3f, tall = tall, english = english)
        assertEquals("fixed", place.kind)
        assertEquals(0.3f, shownAt(place), 1e-4f)
        assertEquals(0.3f, shownAt(place, Box(0.1f, 0.1f, 0.5f, 0.05f)), 1e-4f)
    }

    @Test fun theArrowsCarryTheTurkishOverTheEnglish() {
        val under = Place("below", 0f)
        val top = shownAt(under)
        val over = Placing.nudged(under, follow = true, top = top, tall = tall, by = -0.02f, english = english)
        assertEquals(Place("above", 0f), over)
        assertEquals(under, Placing.nudged(over, follow = true, top = shownAt(over), tall = tall, by = 0.02f, english = english))
    }

    @Test fun theArrowsMoveAFixedPlaceStepByStep() {
        val place = Placing.dragged(follow = false, top = 0.3f, tall = tall, english = english)
        assertEquals(0.32f, shownAt(Placing.nudged(place, follow = false, top = 0.3f, tall = tall, by = 0.02f, english = english)), 1e-4f)
    }

    @Test fun theOldTopAndBottomChoicesBecomeFixedPlaces() {
        assertEquals(Place("fixed", 1f), Place.saved("bottom", 0f))
        assertEquals(Place("fixed", 0f), Place.saved("top", 0.4f))
        assertEquals(Place("below", 0.1f), Place.saved("below", 0.1f))
    }

    @Test fun theSizeStaysBetweenSmallAndHuge() {
        assertEquals(Placing.SMALLEST, Placing.sized(20))
        assertEquals(Placing.LARGEST, Placing.sized(400))
        assertEquals(110, Placing.sized(108))
    }

    @Test fun theRowSaysWhereAndHowBig() {
        assertEquals("İngilizceyi takip eder, orta", Placing.label("below", 100))
        assertEquals("Sabit yerde, çok büyük", Placing.label("fixed", 155))
        assertEquals("İngilizceyi takip eder, küçük", Placing.label("above", 80))
    }

    @Test fun aLookTravelsToTheTelevision() {
        val look = Look(125, "paper", true)
        assertEquals(look, Look.from(look.into(JSONObject().put("turkish", "Merhaba"))))
    }

    @Test fun aSenderWithoutALookLeavesTheTelevisionItsOwn() =
        assertEquals(Look(), Look.from(JSONObject().put("turkish", "Merhaba").put("english", "Hello")))

    @Test fun aStrangeLookIsIgnored() =
        assertEquals(Look(), Look.from(JSONObject().put("size", 999).put("style", "neon")))

    @Test fun theColoursTravelToTheTelevision() {
        val look = Look(110, "soft", false, "yellow", "cyan", TalkColors.NONE)
        assertEquals(look, Look.from(look.into(JSONObject().put("turkish", "Merhaba"))))
    }

    @Test fun aStrangeColourIsIgnored() =
        assertEquals(Look(), Look.from(JSONObject().put("textColor", "neon").put("nameColor", 5).put("boxColor", "paper")))
}
