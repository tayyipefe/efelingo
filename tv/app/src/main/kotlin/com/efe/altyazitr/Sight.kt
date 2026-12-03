package com.efe.altyazitr

import kotlin.math.max
import kotlin.math.min

private const val SHAPE = 16f / 9f          // the picture of a PlayStation
private const val SHAPE_SLACK = 0.005f

/** How large the pictures are: always lying, as the question of Android may turn a phone upright for a moment. */
fun captureSize(wide: Int, tall: Int, lines: Int): Pair<Int, Int> {
    val long = max(wide, tall)
    val short = min(wide, tall)
    val scale = min(1f, lines.toFloat() / short)
    return (long * scale).toInt() / 16 * 16 to (short * scale).toInt() / 2 * 2
}

/** The game without the bars beside it, as shares of the picture. */
fun gameArea(wide: Int, tall: Int): Box {
    val shape = wide.toFloat() / tall
    if (kotlin.math.abs(shape / SHAPE - 1) < SHAPE_SLACK) return Box(0f, 0f, 1f, 1f)
    if (shape > SHAPE) return (SHAPE / shape).let { Box((1 - it) / 2, 0f, it, 1f) }
    return (shape / SHAPE).let { Box(0f, (1 - it) / 2, 1f, it) }
}

/** A place in the game as a place on the whole picture. */
fun Box.within(area: Box) = Box(area.x + x * area.w, area.y + y * area.h, w * area.w, h * area.h)

/** What the reading saw since the notebook was left, for the player who comes back to it. */
class Sight {
    private var begun = false
    private var paused = true
    private var black = false
    private var since = 0.0
    private var blackSeconds = 0.0
    private var seenSeconds = 0.0
    private var size = ""
    private var ms = 0L
    private var readings = 0
    private var lastText = ""

    /** A new picture came. One that stands still stays true until the next. */
    @Synchronized fun look(now: Double, black: Boolean, wide: Int, tall: Int) {
        if (paused) {                       // a new try
            blackSeconds = 0.0
            seenSeconds = 0.0
            readings = 0
            lastText = ""
            paused = false
            begun = true
        } else count(now)
        since = now
        this.black = black
        size = "${wide}x$tall"
    }

    @Synchronized fun pause(now: Double) {
        if (paused) return
        count(now)
        paused = true
    }

    @Synchronized fun read(ms: Long, lines: List<String>) {
        this.ms = ms
        readings++
        if (lines.isNotEmpty()) lastText = lines.joinToString(" / ")
    }

    private fun count(now: Double) {
        if (black) blackSeconds += now - since else seenSeconds += now - since
    }

    @Synchronized fun text(): String {
        if (!begun) return "Henüz görüntü yok. PS Remote Play'i aç, yarım dakika oyna, sonra buraya dön."
        val all = (blackSeconds + seenSeconds).toInt()
        // the way to the game is seen even when the game itself is black
        if (blackSeconds >= SURELY_BLACK && blackSeconds > seenSeconds / 3) return "Görüntü SİYAH: $all saniyenin ${blackSeconds.toInt()} saniyesi siyah geldi."
        val words = if (lastText.isEmpty()) "Henüz yazı okunmadı." else "Son okunan: ${lastText.take(LONGEST)}"
        return "Görüntü geliyor: $size, $all saniye. Bir okuma $ms ms, $readings kez okundu.\n$words"
    }

    private companion object {
        const val LONGEST = 120
        const val SURELY_BLACK = 5.0
    }
}
