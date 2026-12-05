package com.efe.altyazitr.play

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.nio.ByteBuffer

/** The colour of a PS5 frame for the Ekranı çevir picture: the half-size U and V planes after the brightness. */
class LumaColourTest {
    private fun red(argb: Int) = (argb shr 16) and 0xFF
    private fun green(argb: Int) = (argb shr 8) and 0xFF
    private fun blue(argb: Int) = argb and 0xFF

    private fun one(y: Int, u: Int, v: Int): Int {
        val out = IntArray(4)
        Luma.toArgb(ByteArray(4) { y.toByte() }, byteArrayOf(u.toByte(), v.toByte()), 2, 2, out)
        return out[0]
    }

    private fun near(want: Int, got: Int) = assertTrue("$want ~ $got", kotlin.math.abs(want - got) <= 3)

    @Test fun blackAndWhiteStayBlackAndWhite() {
        assertEquals(0xFF000000.toInt(), one(16, 128, 128))
        assertEquals(0xFFFFFFFF.toInt(), one(235, 128, 128))
        val gray = one(126, 128, 128)
        assertEquals(red(gray), green(gray))
        assertEquals(green(gray), blue(gray))
    }

    /** Red, green and blue of the HD video (BT.709, the narrow range the decoder hands over). */
    @Test fun theMainColoursComeBack() {
        one(63, 102, 240).let { near(255, red(it)); near(0, green(it)); near(0, blue(it)) }
        one(173, 42, 26).let { near(0, red(it)); near(255, green(it)); near(0, blue(it)) }
        one(32, 240, 118).let { near(0, red(it)); near(0, green(it)); near(255, blue(it)) }
    }

    @Test fun everyColourSampleCoversTwoByTwoPixels() {
        // 4 x 2 picture: the left half red, the right half blue
        val out = IntArray(8)
        Luma.toArgb(byteArrayOf(63, 63, 32, 32, 63, 63, 32, 32), byteArrayOf(102, 240.toByte(), 240.toByte(), 118), 4, 2, out)
        for (i in listOf(0, 1, 4, 5)) assertTrue(red(out[i]) > 240 && blue(out[i]) < 15)
        for (i in listOf(2, 3, 6, 7)) assertTrue(blue(out[i]) > 240 && red(out[i]) < 15)
        out.forEach { assertEquals(255, it ushr 24) }
    }

    @Test fun anOddSizeStaysInsideTheColourPlanes() {
        val out = IntArray(9)
        Luma.toArgb(ByteArray(9) { 126 }, byteArrayOf(128.toByte(), 128.toByte()), 3, 3, out)
        out.forEach { assertEquals(255, it ushr 24) }
    }

    @Test fun tooLittleColourGivesGray() {
        val out = IntArray(4)
        Luma.toArgb(ByteArray(4) { 126 }, ByteArray(1), 2, 2, out)
        assertEquals(red(out[0]), blue(out[0]))
    }

    @Test fun theColourPlanesAreCopiedFromAfterTheBrightness() {
        val buffer = ByteBuffer.allocateDirect(4 * 2 + 2 * 2)
        for (i in 0 until 8) buffer.put(i, 1)
        buffer.put(8, 10); buffer.put(9, 11); buffer.put(10, 20); buffer.put(11, 21)
        buffer.position(5)
        val chroma = Luma.copyChroma(buffer, 4, 2)!!
        assertEquals(listOf<Byte>(10, 11, 20, 21), chroma.toList())
    }

    @Test fun aShortBufferHasNoColour() = assertNull(Luma.copyChroma(ByteBuffer.allocateDirect(4 * 2 + 3), 4, 2))
}
