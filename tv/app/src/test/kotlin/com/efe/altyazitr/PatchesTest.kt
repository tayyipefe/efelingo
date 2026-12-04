package com.efe.altyazitr

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** The translated texts of a whole screen go from the phone to the television. */
class PatchesTest {
    @Test fun theTranslatedTextsReachTheTelevisionAsTheyWere() {
        val patches = listOf(Patch("Devam et", Box(0.1f, 0.2f, 0.3f, 0.05f), -16777216), Patch("Ayarlar", Box(0.1f, 0.3f, 0.2f, 0.05f), -1))
        assertEquals(patches, Patches.from(Patches.toJson(patches)))
    }

    @Test fun theEnglishStaysOnThePhone() {
        val json = Patches.toJson(listOf(Patch("Devam et", Box(0.1f, 0.2f, 0.3f, 0.05f), 0, "Continue")))
        assertTrue("Continue" !in json.toString())
    }

    @Test fun aBrokenPieceIsLeftOut() {
        val json = JSONArray()
            .put(JSONObject().put("turkish", "Devam et").put("box", JSONArray(listOf(0.1, 0.2, 0.3, 0.05))).put("bg", 0))
            .put(JSONObject().put("turkish", "Kutusuz"))
            .put(JSONObject().put("turkish", "").put("box", JSONArray(listOf(0.1, 0.2, 0.3, 0.05))))
            .put("çöp")
        assertEquals(listOf("Devam et"), Patches.from(json).map { it.turkish })
    }

    @Test fun aScreenCarriesAtMostSixtyShortTexts() {
        val many = List(80) { Patch("x".repeat(500), Box(0f, 0f, 0.1f, 0.1f), 0) }
        val came = Patches.from(Patches.toJson(many))
        assertEquals(Patches.MOST, came.size)
        assertEquals(Patches.LONGEST, came.first().turkish.length)
    }

    @Test fun nothingComesFromNothing() = assertEquals(emptyList<Patch>(), Patches.from(null))
}
