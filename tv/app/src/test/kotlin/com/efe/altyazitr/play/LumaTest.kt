// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
package com.efe.altyazitr.play

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNotSame
import org.junit.Assert.assertNull
import org.junit.Assert.assertSame
import org.junit.Test
import java.nio.ByteBuffer

/** The brightness plane of a decoded PS5 frame, copied out of the decoder's buffer. */
class LumaTest {
    /** Pixel (x, y) is x + y; the bytes past the width in each row are padding (0x7f). */
    private fun plane(width: Int, height: Int, stride: Int): ByteBuffer {
        val buffer = ByteBuffer.allocateDirect(stride * height)
        for (y in 0 until height) for (x in 0 until stride) buffer.put(y * stride + x, if (x < width) (y + x).toByte() else 0x7f)
        return buffer
    }

    @Test
    fun copiesRowsWithoutTheStridePadding() {
        val pixels = Luma.copy(plane(64, 48, 80), 64, 48, 80, null)!!
        assertEquals(64 * 48, pixels.size)
        assertEquals(0.toByte(), pixels[0])
        assertEquals(63.toByte(), pixels[63])
        assertEquals((47 + 10).toByte(), pixels[47 * 64 + 10])
    }

    /** The decoder's position is not the start of the picture; the copy always starts at byte 0. */
    @Test
    fun readsFromTheStartWhateverThePosition() {
        val source = plane(64, 48, 80)
        source.position(100)
        assertArrayEquals(Luma.copy(plane(64, 48, 80), 64, 48, 80, null), Luma.copy(source, 64, 48, 80, null))
    }

    /** A buffer smaller than its format says: the copy does not run past it, the frame is skipped. */
    @Test
    fun skipsAFrameTooSmallForItsStride() {
        assertNull(Luma.copy(ByteBuffer.allocateDirect(64 * 10), 64, 48, 64, null))
        // the last row needs only the width, not a whole stride
        assertNotNull(Luma.copy(ByteBuffer.allocateDirect(80 * 47 + 64), 64, 48, 80, null))
        assertNull(Luma.copy(ByteBuffer.allocateDirect(80 * 47 + 63), 64, 48, 80, null))
        assertNull(Luma.copy(ByteBuffer.allocateDirect(16), 0, 0, 0, null))
    }

    @Test
    fun rejectsStrideBelowWidth() {
        assertNull(Luma.copy(ByteBuffer.allocateDirect(4096), 64, 48, 32, null))
    }

    /** The previous copy's array is written over when it fits; an array of another size is not used. */
    @Test
    fun reusesTheGivenArrayWhenItFits() {
        val source = plane(64, 48, 64)
        val old = ByteArray(64 * 48) { 3 }
        val reused = Luma.copy(source, 64, 48, 64, old)!!
        assertSame(old, reused)
        assertArrayEquals(Luma.copy(source, 64, 48, 64, null), reused)
        assertNotSame(old, Luma.copy(source, 64, 47, 64, old))
    }

    @Test
    fun grayBecomesOpaqueArgb() {
        val out = IntArray(1)
        Luma.toArgb(byteArrayOf(0x80.toByte()), out)
        assertEquals(0xFF808080.toInt(), out[0])
        val ends = IntArray(2)
        Luma.toArgb(byteArrayOf(0, 0xFF.toByte()), ends)
        assertEquals(0xFF000000.toInt(), ends[0])
        assertEquals(0xFFFFFFFF.toInt(), ends[1])
    }
}
