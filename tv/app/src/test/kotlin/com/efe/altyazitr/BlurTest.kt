package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.math.abs

/** The blurred picture behind the Turkish: the English under it is only a soft smear of its colours. */
class BlurTest {
    private val red = 0xFFFF0000.toInt()
    private val blue = 0xFF0000FF.toInt()
    private fun redBlue(w: Int, h: Int) = IntArray(w * h) { if (it % w < w / 2) red else blue }
    private fun part(c: Int, shift: Int) = (c shr shift) and 0xFF

    @Test fun eachCellIsTheAverageOfItsPlace() {
        val blur = Blur.of(redBlue(8, 4), 8, 4, Box(0f, 0f, 1f, 1f), 2, 1)
        assertEquals(red, blur.color(0, 0))
        assertEquals(blue, blur.color(1, 0))
        val gray = Blur.of(intArrayOf(0xFF000000.toInt(), -1), 2, 1, Box(0f, 0f, 1f, 1f), 1, 1).color(0, 0)
        assertTrue(part(gray, 16) in 126..129)
    }

    @Test fun onlyThePlaceAskedIsTaken() {
        val blur = Blur.of(redBlue(8, 4), 8, 4, Box(0.5f, 0f, 0.5f, 1f), 3, 2)
        for (y in 0 until 2) for (x in 0 until 3) assertEquals(blue, blur.color(x, y))
    }

    @Test fun aPlaceAtTheEdgeOfThePictureDoesNotBreak() {
        val blur = Blur.of(redBlue(8, 4), 8, 4, Box(0.9f, 0.9f, 0.5f, 0.5f), 4, 4)
        assertEquals(4, blur.width)
        assertEquals(blue, blur.color(3, 3))
    }

    @Test fun itTravelsAsTextAndComesBackTheSame() {
        val blur = Blur.of(redBlue(8, 4), 8, 4, Box(0f, 0f, 1f, 1f), 4, 2)
        val back = Blur.decode(blur.width, blur.encode())
        assertEquals(blur, back)
        assertNotEquals(blur, Blur.of(redBlue(8, 4), 8, 4, Box(0f, 0f, 1f, 1f), 2, 4))
    }

    @Test fun strangeTextGivesNoBlur() {
        val text = Blur.of(redBlue(8, 4), 8, 4, Box(0f, 0f, 1f, 1f), 4, 2).encode()
        assertNull(Blur.decode(3, text))                 // 8 cells do not make rows of 3
        assertNull(Blur.decode(0, text))
        assertNull(Blur.decode(4, "not base64 at all!"))
        assertNull(Blur.decode(4, ""))
        assertNull(Blur.decode(4, null))
        assertNull(Blur.decode(Blur.WIDEST + 1, Blur(Blur.WIDEST + 1, 1, ByteArray(3 * (Blur.WIDEST + 1))).encode()))
    }

    @Test fun theBlurOfATextHasRoomForALongerTurkish() {
        val box = Box(0.3f, 0.5f, 0.2f, 0.04f)
        val around = Blur.around(box, 0.04f)
        assertTrue(around.x < box.x && around.y < box.y && around.bottom > box.bottom)
        assertTrue(around.right - box.right > box.x - around.x)       // the Turkish is written from the left
        val edge = Blur.around(Box(0.9f, 0.95f, 0.1f, 0.05f), 0.05f)
        assertTrue(edge.x >= 0f && edge.y >= 0f && edge.right <= 1.0001f && edge.bottom <= 1.0001f)
    }

    @Test fun aTextGetsCellsAboutAThirdOfItsLineTall() {
        val (cols, rows) = Blur.cells(Box(0f, 0f, 0.25f, 0.06f), 0.03f, 1280, 720)
        assertTrue(cols in 20..Blur.WIDEST)
        assertTrue(rows in 4..12)
        val (fewCols, fewRows) = Blur.cells(Box(0f, 0f, 0.001f, 0.001f), 0.001f, 1280, 720)
        assertTrue(fewCols >= 2 && fewRows >= 2)
        val (manyCols, manyRows) = Blur.cells(Box(0f, 0f, 1f, 1f), 0.01f, 1280, 720)
        assertTrue(manyCols <= Blur.WIDEST && manyRows <= Blur.TALLEST)
    }

    @Test fun theSoftPictureIsBiggerAndGoesSmoothlyFromColourToColour() {
        val blur = Blur.of(redBlue(8, 4), 8, 4, Box(0f, 0f, 1f, 1f), 2, 1)
        val (width, pixels) = blur.soft(4, 2)
        assertEquals(8, width)
        assertEquals(8 * 4, pixels.size)
        val row = (0 until width).map { part(pixels[width + it], 16) }
        assertTrue(row.first() > 200 && row.last() < 55)
        assertTrue(row.zipWithNext().all { (a, b) -> b <= a })            // red fades to blue, step by step
        assertTrue(row.any { it in 60..195 })
        pixels.forEach { assertEquals(255, it ushr 24) }
    }

    @Test fun aPlainBlurStaysPlain() {
        val blur = Blur.of(IntArray(16) { 0xFF336699.toInt() }, 4, 4, Box(0f, 0f, 1f, 1f), 3, 3)
        val (_, pixels) = blur.soft(4, 3)
        pixels.forEach { assertEquals(0xFF336699.toInt(), it) }
        assertEquals(0xFF336699.toInt(), blur.average())
    }

    @Test fun theSamplePictureOfTheAppearancePageIsSmallAndWhole() {
        val sample = Blur(2, 1, byteArrayOf(10, 20, 30, 40, 50, 60))
        assertEquals(0xFF0A141E.toInt(), sample.color(0, 0))
        assertTrue(abs(part(sample.average(), 16) - 25) <= 1)
    }
}
