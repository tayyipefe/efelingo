package com.efe.altyazitr.play

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.math.abs

/** The small blurred picture of a whole PS5 frame, made from its brightness and colour planes. */
class LumaSheetTest {
    private fun red(c: Int) = (c shr 16) and 0xFF
    private fun blue(c: Int) = c and 0xFF
    private fun near(want: Int, got: Int) = assertTrue("$want ~ $got", abs(want - got) <= 4)

    @Test fun aPlainFrameGivesAPlainSheetOfTheSameColour() {
        val one = IntArray(4).also { Luma.toArgb(ByteArray(4) { 63 }, byteArrayOf(102, 240.toByte()), 2, 2, it) }[0]
        val sheet = Luma.sheet(ByteArray(16 * 8) { 63 }, ByteArray(2 * 8 * 4) { if (it < 32) 102 else 240.toByte() }, 16, 8, 4, 2)
        assertEquals(4, sheet.width)
        assertEquals(2, sheet.height)
        for (y in 0 until 2) for (x in 0 until 4) assertEquals(one, sheet.color(x, y))
    }

    @Test fun theLeftHalfRedAndTheRightHalfBlueStayApart() {
        val w = 16
        val h = 8
        val luma = ByteArray(w * h) { if (it % w < w / 2) 63 else 32 }
        val cw = w / 2
        val ch = h / 2
        val chroma = ByteArray(2 * cw * ch)
        for (i in 0 until cw * ch) {
            val left = i % cw < cw / 2
            chroma[i] = (if (left) 102 else 240).toByte()
            chroma[cw * ch + i] = (if (left) 240 else 118).toByte()
        }
        val sheet = Luma.sheet(luma, chroma, w, h, 2, 1)
        near(255, red(sheet.color(0, 0)))
        near(0, blue(sheet.color(0, 0)))
        near(255, blue(sheet.color(1, 0)))
        near(0, red(sheet.color(1, 0)))
    }

    @Test fun withoutColourTheSheetIsGray() {
        val sheet = Luma.sheet(ByteArray(16) { 126 }, ByteArray(1), 4, 4, 2, 2)
        val c = sheet.color(1, 1)
        assertEquals(red(c), blue(c))
    }
}
