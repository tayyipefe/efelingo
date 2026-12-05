package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Test

/** The texts of a whole screen: a wrapped text is translated as one, the items of a menu one by one. */
class BlocksTest {
    private fun line(text: String, x: Float, y: Float, w: Float, h: Float = 0.04f) = Line(text, Box(x, y, w, h))

    @Test fun theWrappedLinesOfOneTextBecomeOneBlock() {
        val found = listOf(line("Kratos must find a way across the frozen", 0.1f, 0.50f, 0.50f), line("lake before the storm.", 0.1f, 0.545f, 0.28f))
        val block = blocks(found).single()
        assertEquals("Kratos must find a way across the frozen lake before the storm.", block.text)
        assertEquals(0.04f, block.lineHeight, 1e-4f)
        assertEquals(0.585f, block.box.bottom, 1e-4f)
        assertEquals(0.6f, block.box.right, 1e-4f)
    }

    @Test fun theItemsOfAMenuStayApart() {
        val found = listOf(line("Continue", 0.1f, 0.40f, 0.12f), line("New Game", 0.1f, 0.445f, 0.13f), line("Load a saved game", 0.1f, 0.49f, 0.2f))
        assertEquals(listOf("Continue", "New Game", "Load a saved game"), blocks(found).map { it.text })
    }

    @Test fun textsFarApartStayApart() {
        val found = listOf(line("Kratos must find a way across the frozen", 0.1f, 0.30f, 0.50f), line("lake before the storm comes down.", 0.1f, 0.60f, 0.45f))
        assertEquals(2, blocks(found).size)
    }

    @Test fun aTitleOverItsTextStaysApart() {
        val found = listOf(line("The Lake of Nine and its frozen shores", 0.1f, 0.30f, 0.6f, 0.07f), line("Kratos must find a way across the frozen", 0.1f, 0.375f, 0.5f, 0.035f))
        assertEquals(2, blocks(found).size)
    }

    @Test fun twoColumnsStayApart() {
        val found = listOf(line("Kratos must find a way across the lake", 0.05f, 0.30f, 0.35f), line("Atreus waits for his father at the gate", 0.55f, 0.345f, 0.35f))
        assertEquals(2, blocks(found).size)
    }

    @Test fun aLineOnItsOwnKeepsItsHeight() {
        val block = blocks(listOf(line("Options", 0.1f, 0.4f, 0.1f, 0.05f))).single()
        assertEquals(0.05f, block.lineHeight, 1e-6f)
    }
}
