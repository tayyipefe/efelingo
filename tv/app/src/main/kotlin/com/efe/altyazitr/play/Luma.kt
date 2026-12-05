// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-05
package com.efe.altyazitr.play

import com.efe.altyazitr.Blur
import java.nio.Buffer
import java.nio.ByteBuffer

/**
 * A copy of a PS5 frame's brightness: [width] x [height] bytes, row after row; [takenAtMs] on the elapsed clock.
 * [chroma], only when a colour picture was asked for: the half-size U plane, then the V plane.
 */
class LumaFrame(val pixels: ByteArray, val width: Int, val height: Int, val takenAtMs: Long, val chroma: ByteArray? = null)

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

    /**
     * The half-size U and V planes the decoder packs right after the [width] x [height] brightness (each row
     * width / 2 bytes); null when the buffer is too short for them.
     */
    fun copyChroma(buffer: ByteBuffer, width: Int, height: Int): ByteArray? {
        val size = 2 * (width / 2) * (height / 2)
        if (width <= 0 || height <= 0 || size == 0) return null
        val start = width.toLong() * height
        if (start + size > buffer.limit()) return null
        val out = ByteArray(size)
        val source = buffer.duplicate()
        at(source, start.toInt())
        source.get(out, 0, size)
        return out
    }

    /**
     * Colour, opaque ARGB pixels from the brightness and its half-size U then V planes, as the decoder hands them over
     * (BT.709 HD video in the narrow 16-235 range). Gray when [chroma] is too short.
     */
    fun toArgb(luma: ByteArray, chroma: ByteArray, width: Int, height: Int, out: IntArray) {
        val cw = width / 2
        val ch = height / 2
        if (cw == 0 || ch == 0 || chroma.size < 2 * cw * ch) { toArgb(luma, out); return }
        val vStart = cw * ch
        val count = minOf(luma.size, out.size, width * height)
        for (y in 0 until height) {
            val row = minOf(y / 2, ch - 1) * cw
            for (x in 0 until width) {
                val i = y * width + x
                if (i >= count) return
                val c = row + minOf(x / 2, cw - 1)
                val l = 298 * ((luma[i].toInt() and 0xFF) - 16)
                val d = (chroma[c].toInt() and 0xFF) - 128
                val e = (chroma[vStart + c].toInt() and 0xFF) - 128
                val r = level((l + 459 * e + 128) shr 8)
                val g = level((l - 55 * d - 136 * e + 128) shr 8)
                val b = level((l + 541 * d + 128) shr 8)
                out[i] = (0xFF shl 24) or (r shl 16) or (g shl 8) or b
            }
        }
    }

    private fun level(v: Int) = if (v < 0) 0 else if (v > 255) 255 else v

    /**
     * The whole frame in [cols] x [rows] cells, each the average of its brightness and colour: the blurred picture
     * behind a subtitle on the television. Gray when the colour planes are missing.
     */
    fun sheet(luma: ByteArray, chroma: ByteArray, width: Int, height: Int, cols: Int, rows: Int): Blur {
        val cw = width / 2
        val ch = height / 2
        val coloured = cw > 0 && ch > 0 && chroma.size >= 2 * cw * ch
        val out = ByteArray(3 * cols * rows)
        for (j in 0 until rows) {
            val y0 = (j * height / rows).coerceIn(0, height - 1)
            val y1 = ((j + 1) * height / rows).coerceIn(y0 + 1, height)
            for (i in 0 until cols) {
                val x0 = (i * width / cols).coerceIn(0, width - 1)
                val x1 = ((i + 1) * width / cols).coerceIn(x0 + 1, width)
                val step = maxOf(1, (x1 - x0) / 4, (y1 - y0) / 4)
                var sum = 0L; var n = 0
                var y = y0
                while (y < y1) { var x = x0; while (x < x1) { sum += luma[y * width + x].toInt() and 0xFF; n++; x += step }; y += step }
                val l = 298 * ((sum / n).toInt() - 16)
                var d = 0
                var e = 0
                if (coloured) {
                    var su = 0L; var sv = 0L; var m = 0
                    var cy = minOf(y0 / 2, ch - 1)
                    while (cy <= minOf((y1 - 1) / 2, ch - 1)) {
                        var cx = minOf(x0 / 2, cw - 1)
                        while (cx <= minOf((x1 - 1) / 2, cw - 1)) {
                            su += chroma[cy * cw + cx].toInt() and 0xFF
                            sv += chroma[cw * ch + cy * cw + cx].toInt() and 0xFF
                            m++
                            cx += maxOf(1, step / 2)
                        }
                        cy += maxOf(1, step / 2)
                    }
                    d = (su / m).toInt() - 128
                    e = (sv / m).toInt() - 128
                }
                val o = 3 * (j * cols + i)
                out[o] = level((l + 459 * e + 128) shr 8).toByte()
                out[o + 1] = level((l - 55 * d - 136 * e + 128) shr 8).toByte()
                out[o + 2] = level((l + 541 * d + 128) shr 8).toByte()
            }
        }
        return Blur(cols, rows, out)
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
