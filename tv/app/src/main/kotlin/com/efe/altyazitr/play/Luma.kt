// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
package com.efe.altyazitr.play

import java.nio.Buffer
import java.nio.ByteBuffer

/** A copy of a PS5 frame's brightness: [width] x [height] bytes, row after row; [takenAtMs] on the elapsed clock. */
class LumaFrame(val pixels: ByteArray, val width: Int, val height: Int, val takenAtMs: Long)

/** The brightness plane of a decoded frame: reading needs nothing else. */
object Luma {
    /**
     * Copies the Y plane out of the decoder's [buffer] (valid only during the decoder's call), without the padding at
     * the end of each row. Writes into [reuse] when it has the size, else into a new array. Null when the buffer is
     * smaller than its format says or the stride is below the width: the frame is skipped, nothing is read past it.
     */
    fun copy(buffer: ByteBuffer, width: Int, height: Int, rowStride: Int, reuse: ByteArray?): ByteArray? {
        if (width <= 0 || height <= 0 || rowStride < width) return null
        if ((height - 1).toLong() * rowStride + width > buffer.limit()) return null
        val out = reuse?.takeIf { it.size == width * height } ?: ByteArray(width * height)
        val source = buffer.duplicate()
        if (rowStride == width) {
            at(source, 0)
            source.get(out, 0, width * height)
        } else {
            for (y in 0 until height) {
                at(source, y * rowStride)
                source.get(out, y * width, width)
            }
        }
        return out
    }

    /** Gray, opaque ARGB pixels for a Bitmap. */
    fun toArgb(luma: ByteArray, out: IntArray) {
        for (i in 0 until minOf(luma.size, out.size)) {
            val v = luma[i].toInt() and 0xFF
            out[i] = (0xFF shl 24) or (v shl 16) or (v shl 8) or v
        }
    }

    /** Through Buffer: ByteBuffer.position(int) returning ByteBuffer does not exist on older Android versions. */
    private fun at(buffer: Buffer, index: Int) {
        buffer.position(index)
    }
}
