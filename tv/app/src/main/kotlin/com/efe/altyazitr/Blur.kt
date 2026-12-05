package com.efe.altyazitr

import java.util.Base64
import kotlin.math.ceil
import kotlin.math.floor
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

/**
 * A small picture of a place of the game, every cell the average colour of its piece: drawn big and soft behind the
 * Turkish, it is the game there, blurred, with the English only a smear. [rgb] holds three bytes a cell, row by row.
 */
class Blur(val width: Int, val height: Int, val rgb: ByteArray) {
    init { require(width > 0 && height > 0 && rgb.size == 3 * width * height) }

    /** The painter's soft picture of this blur, made once; nothing else touches it. */
    @Volatile var drawn: Any? = null

    fun color(x: Int, y: Int): Int {
        val i = 3 * (y.coerceIn(0, height - 1) * width + x.coerceIn(0, width - 1))
        return (0xFF shl 24) or ((rgb[i].toInt() and 0xFF) shl 16) or ((rgb[i + 1].toInt() and 0xFF) shl 8) or (rgb[i + 2].toInt() and 0xFF)
    }

    fun average(): Int {
        val cells = width * height
        fun part(k: Int): Int { var sum = 0L; for (n in 0 until cells) sum += rgb[3 * n + k].toInt() and 0xFF; return ((sum + cells / 2) / cells).toInt() }
        return (0xFF shl 24) or (part(0) shl 16) or (part(1) shl 8) or part(2)
    }

    fun encode(): String = Base64.getEncoder().encodeToString(rgb)

    /**
     * The picture [scale] times bigger, each cell running smoothly into the next, then blurred [radius] pixels more:
     * its width and its ARGB pixels.
     */
    fun soft(scale: Int, radius: Int): Pair<Int, IntArray> {
        val w = width * scale
        val h = height * scale
        val parts = Array(3) { FloatArray(w * h) }
        for (y in 0 until h) {
            val gy = ((y + 0.5f) / scale - 0.5f).coerceIn(0f, (height - 1).toFloat())
            val y0 = floor(gy).toInt()
            val y1 = min(y0 + 1, height - 1)
            val ty = gy - y0
            for (x in 0 until w) {
                val gx = ((x + 0.5f) / scale - 0.5f).coerceIn(0f, (width - 1).toFloat())
                val x0 = floor(gx).toInt()
                val x1 = min(x0 + 1, width - 1)
                val tx = gx - x0
                for (k in 0 until 3) {
                    fun at(cx: Int, cy: Int) = (rgb[3 * (cy * width + cx) + k].toInt() and 0xFF).toFloat()
                    val top = at(x0, y0) + (at(x1, y0) - at(x0, y0)) * tx
                    val bottom = at(x0, y1) + (at(x1, y1) - at(x0, y1)) * tx
                    parts[k][y * w + x] = top + (bottom - top) * ty
                }
            }
        }
        for (part in parts) {
            box(part, w, h, radius, across = true)
            box(part, w, h, radius, across = false)
        }
        val out = IntArray(w * h) { i ->
            (0xFF shl 24) or (level(parts[0][i]) shl 16) or (level(parts[1][i]) shl 8) or level(parts[2][i])
        }
        return w to out
    }

    override fun equals(other: Any?) = other is Blur && other.width == width && other.height == height && other.rgb.contentEquals(rgb)
    override fun hashCode() = 31 * (31 * width + height) + rgb.contentHashCode()

    companion object {
        /** Most cells of the blur of one text: a few hundred bytes. */
        const val WIDEST = 32
        const val TALLEST = 12
        /** The blur of a whole frame behind a subtitle. */
        const val SHEET_WIDE = 80
        const val SHEET_TALL = 45

        /** Null for anything that is not [width] cells a row of three bytes each, or is bigger than allowed. */
        fun decode(width: Int, text: String?, widest: Int = WIDEST, tallest: Int = TALLEST): Blur? {
            if (text.isNullOrEmpty() || width !in 1..widest) return null
            val bytes = runCatching { Base64.getDecoder().decode(text) }.getOrNull() ?: return null
            if (bytes.isEmpty() || bytes.size % (3 * width) != 0) return null
            val height = bytes.size / (3 * width)
            return if (height in 1..tallest) Blur(width, height, bytes) else null
        }

        /** [region] of a picture of [picWidth] x [picHeight] ARGB [pixels], in [cols] x [rows] averaged cells. */
        fun of(pixels: IntArray, picWidth: Int, picHeight: Int, region: Box, cols: Int, rows: Int): Blur {
            val out = ByteArray(3 * cols * rows)
            for (j in 0 until rows) {
                val (y0, y1) = span(region.y + region.h * j / rows, region.y + region.h * (j + 1) / rows, picHeight)
                val sy = max(1, (y1 - y0) / 4)
                for (i in 0 until cols) {
                    val (x0, x1) = span(region.x + region.w * i / cols, region.x + region.w * (i + 1) / cols, picWidth)
                    val sx = max(1, (x1 - x0) / 4)
                    var r = 0L; var g = 0L; var b = 0L; var n = 0
                    var y = y0
                    while (y < y1) {
                        var x = x0
                        while (x < x1) {
                            val c = pixels[y * picWidth + x]
                            r += (c shr 16) and 0xFF; g += (c shr 8) and 0xFF; b += c and 0xFF; n++
                            x += sx
                        }
                        y += sy
                    }
                    val o = 3 * (j * cols + i)
                    out[o] = ((r + n / 2) / n).toInt().toByte()
                    out[o + 1] = ((g + n / 2) / n).toInt().toByte()
                    out[o + 2] = ((b + n / 2) / n).toInt().toByte()
                }
            }
            return Blur(cols, rows, out)
        }

        /** Where the blur of a text is taken: its place, with room around it and on the right for a longer Turkish. */
        fun around(box: Box, lineHeight: Float): Box {
            val line = if (lineHeight > 0f) lineHeight else box.h
            val pad = 0.5f * line
            val left = (box.x - pad).coerceIn(0f, 1f)
            val top = (box.y - 0.2f * box.h - pad).coerceIn(0f, 1f)
            val right = (box.right + max(0.25f * box.w, 0.06f) + pad).coerceIn(left, 1f)
            val bottom = (box.bottom + 0.2f * box.h + pad).coerceIn(top, 1f)
            return Box(left, top, right - left, bottom - top)
        }

        /** Cells about a third of a line tall: the letters melt, the colours stay. */
        fun cells(region: Box, lineHeight: Float, picWidth: Int, picHeight: Int): Pair<Int, Int> {
            val line = (if (lineHeight > 0f) lineHeight else region.h / 3f) * picHeight
            val cell = max(2f, line / 3f)
            val cols = ceil(region.w * picWidth / cell).toInt().coerceIn(2, WIDEST)
            val rows = ceil(region.h * picHeight / cell).toInt().coerceIn(2, TALLEST)
            return cols to rows
        }

        /** From a share to a pixel range of at least one pixel inside the picture. */
        private fun span(from: Float, to: Float, size: Int): Pair<Int, Int> {
            val a = floor(from * size).toInt().coerceIn(0, size - 1)
            val b = floor(to * size).toInt().coerceIn(a + 1, size)
            return a to b
        }

        private fun level(v: Float) = v.roundToInt().coerceIn(0, 255)

        /** A box blur of [part] along its rows ([across]) or its columns; the edges average what they have. */
        private fun box(part: FloatArray, w: Int, h: Int, radius: Int, across: Boolean) {
            if (radius <= 0) return
            val length = if (across) w else h
            val lines = if (across) h else w
            val line = FloatArray(length)
            for (l in 0 until lines) {
                for (p in 0 until length) line[p] = part[if (across) l * w + p else p * w + l]
                for (p in 0 until length) {
                    var sum = 0f
                    val a = max(0, p - radius)
                    val b = min(length - 1, p + radius)
                    for (q in a..b) sum += line[q]
                    part[if (across) l * w + p else p * w + l] = sum / (b - a + 1)
                }
            }
        }
    }
}
