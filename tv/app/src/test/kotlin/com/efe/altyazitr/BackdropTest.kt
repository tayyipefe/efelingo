package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** The English is wiped with the colours around it, and the Turkish takes the colour of its letters. */
class BackdropTest {
    private val wide = 100
    private val tall = 50
    private val box = Box(0.2f, 0.4f, 0.6f, 0.2f)        // x 20..80, y 20..30
    private val white = 0xFFFFFFFF.toInt()
    private fun red(c: Int) = (c shr 16) and 0xFF
    private fun blue(c: Int) = c and 0xFF

    /** Blue on the left to red on the right, white letters in the box. */
    private fun game(x: Int, y: Int): Int {
        if (x in 22..78 && y in 21..29 && (x + y) % 3 == 0) return white
        val r = x * 255 / 99
        return (0xFF shl 24) or (r shl 16) or (255 - r)
    }

    @Test fun theEdgesFollowTheBackgroundFromLeftToRight() {
        val (top, bottom) = Backdrop.edges(::game, wide, tall, box)
        assertEquals(Backdrop.STEPS, top.size)
        assertEquals(Backdrop.STEPS, bottom.size)
        assertTrue(red(top.first()) < red(top.last()))
        assertTrue(blue(bottom.first()) > blue(bottom.last()))
        (top + bottom).forEach { assertTrue(it != white) }
    }

    @Test fun theLettersKeepTheirColour() {
        val (top, bottom) = Backdrop.edges(::game, wide, tall, box)
        assertEquals(white, Backdrop.ink(::game, wide, tall, box, top, bottom))
    }

    @Test fun aBoxWithoutLettersHasNoInk() {
        val plain = { _: Int, _: Int -> 0xFF808080.toInt() }
        val (top, bottom) = Backdrop.edges(plain, wide, tall, box)
        assertNull(Backdrop.ink(plain, wide, tall, box, top, bottom))
    }

    @Test fun aBoxAtTheEdgeOfThePictureStaysInside() {
        val edge = Box(0f, 0f, 1f, 0.1f)
        val (top, bottom) = Backdrop.edges(::game, wide, tall, edge)
        assertEquals(Backdrop.STEPS, top.size)
        Backdrop.ink(::game, wide, tall, edge, top, bottom)
        Backdrop.edges(::game, wide, tall, Box(0.9f, 0.95f, 0.2f, 0.2f))
    }

    @Test fun theMiddleColourIsTheMedianOfEachPart() =
        assertEquals((0xFF shl 24) or (20 shl 16) or (30 shl 8) or 40,
            Backdrop.middle(listOf(0xFF0A1428.toInt(), 0xFF141E28.toInt(), 0xFFFFFFFF.toInt(), 0xFF1E1E28.toInt(), 0xFF14281E.toInt())))
}
