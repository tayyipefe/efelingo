package com.efe.altyazitr

import kotlin.math.abs
import kotlin.math.max

/**
 * What lies behind an English text of the game, for its Turkish: the colours just above and just below it, from
 * left to right, to wipe the English with, and the colour of its letters. [pixel] gives an ARGB colour of the picture.
 */
object Backdrop {
    const val STEPS = 12

    fun edges(pixel: (Int, Int) -> Int, width: Int, height: Int, box: Box): Pair<List<Int>, List<Int>> {
        val above = ((box.y * height).toInt() - 2).coerceIn(0, height - 1)
        val below = ((box.bottom * height).toInt() + 2).coerceIn(0, height - 1)
        fun row(y: Int) = (0 until STEPS).map { n ->
            val x = ((box.x + box.w * (n + 0.5f) / STEPS) * width).toInt().coerceIn(0, width - 1)
            middle(listOf(x - 1, x, x + 1).map { pixel(it.coerceIn(0, width - 1), y) })
        }
        return row(above) to row(below)
    }

    /** The letters' colour: the samples farthest from the background around them; null when no letters stand out. */
    fun ink(pixel: (Int, Int) -> Int, width: Int, height: Int, box: Box, top: List<Int>, bottom: List<Int>): Int? {
        if (top.size != STEPS || bottom.size != STEPS) return null
        val samples = ArrayList<Pair<Int, Int>>(ACROSS * DOWN)
        for (j in 0 until DOWN) for (i in 0 until ACROSS) {
            val fx = (i + 0.5f) / ACROSS
            val fy = (j + 0.5f) / DOWN
            val x = ((box.x + fx * box.w) * width).toInt().coerceIn(0, width - 1)
            val y = ((box.y + fy * box.h) * height).toInt().coerceIn(0, height - 1)
            val n = (fx * STEPS).toInt().coerceIn(0, STEPS - 1)
            val color = pixel(x, y)
            samples += color to distance(color, mix(top[n], bottom[n], fy))
        }
        val far = samples.sortedByDescending { it.second }.take(max(1, samples.size / 5))
        if (far[far.size / 2].second < STANDS_OUT) return null
        return middle(far.map { it.first })
    }

    /** Each part (red, green, blue) on its own: its middle value; always opaque. */
    fun middle(colors: List<Int>): Int {
        if (colors.isEmpty()) return 0xFF000000.toInt()
        fun part(shift: Int) = colors.map { (it shr shift) and 0xFF }.sorted()[colors.size / 2]
        return (0xFF shl 24) or (part(16) shl 16) or (part(8) shl 8) or part(0)
    }

    private fun mix(a: Int, b: Int, t: Float): Int {
        fun part(shift: Int) = (((a shr shift) and 0xFF) + (((b shr shift) and 0xFF) - ((a shr shift) and 0xFF)) * t).toInt()
        return (0xFF shl 24) or (part(16) shl 16) or (part(8) shl 8) or part(0)
    }

    private fun distance(a: Int, b: Int) =
        abs(((a shr 16) and 0xFF) - ((b shr 16) and 0xFF)) + abs(((a shr 8) and 0xFF) - ((b shr 8) and 0xFF)) + abs((a and 0xFF) - (b and 0xFF))

    private const val ACROSS = 24
    private const val DOWN = 8
    private const val STANDS_OUT = 90
}
