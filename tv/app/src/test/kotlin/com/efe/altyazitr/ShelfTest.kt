package com.efe.altyazitr

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.util.Base64

class ShelfTest {
    private var decoded = 0
    private val shelf = Shelf { bytes -> decoded++; String(bytes).takeIf { it != "broken" } }

    private fun piece(name: String, data: String? = null, box: List<Double> = listOf(0.1, 0.2, 0.3, 0.1)) =
        JSONObject().put("name", name).put("box", JSONArray(box)).apply {
            data?.let { put("data", Base64.getEncoder().encodeToString(it.toByteArray())) }
        }

    private fun take(vararg pieces: JSONObject) = shelf.take(JSONArray(pieces.toList()))

    @Test fun aNewPictureIsShownInItsPlace() {
        val (shown, missing) = take(piece("a", "picture a"))
        assertEquals("picture a", shown.single().picture)
        assertEquals(Box(0.1f, 0.2f, 0.3f, 0.1f), shown.single().box)
        assertTrue(missing.isEmpty())
    }

    @Test fun aKnownPictureNeedsOnlyItsName() {
        take(piece("a", "picture a"))
        val (shown, missing) = take(piece("a"), piece("b", "picture b"))
        assertEquals(listOf("picture a", "picture b"), shown.map { it.picture })
        assertTrue(missing.isEmpty())
        assertEquals(2, decoded)
    }

    @Test fun anUnknownPictureIsAskedFor() {
        val (shown, missing) = take(piece("a"))
        assertTrue(shown.isEmpty())
        assertEquals(listOf("a"), missing)
    }

    @Test fun whatIsNotShownAnyMoreIsThrownAway() {
        take(piece("a", "picture a"))
        assertTrue(take().first.isEmpty())
        assertEquals(listOf("a"), take(piece("a")).second)
    }

    @Test fun nonsenseIsLeftOut() {
        val (shown, missing) = take(piece("a", "broken"), piece("b", "picture b", listOf(0.1, 0.2)), piece("c", "picture c"),
            JSONObject().put("name", "d").put("box", JSONArray(listOf(0, 0, 1, 1))).put("data", "***"))
        assertEquals(listOf("picture c"), shown.map { it.picture })
        assertTrue(missing.isEmpty())
    }

    @Test fun thereIsALimit() {
        val many = Array(200) { piece("p$it", "x") }
        assertEquals(Shelf.MOST, take(*many).first.size)
    }
}
