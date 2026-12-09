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

private const val BLACK = 4f
private const val LIT_SHARE = 0.02f         // the line and the clock of a phone stay lit over a black game

fun isBlack(cells: FloatArray): Boolean = cells.count { it >= BLACK } <= cells.size * LIT_SHARE

/** The last pictures, with some time between them. */
class Album<T>(private val every: Double, private val most: Int) {
    private var pictures = listOf<T>()
    private var last = Double.NEGATIVE_INFINITY

    @Synchronized fun offer(now: Double, make: () -> T) {
        if (now - last < every) return
        last = now
        pictures = (pictures + make()).takeLast(most)
    }

    @Synchronized fun clear() {
        pictures = emptyList()
        last = Double.NEGATIVE_INFINITY
    }

    @Synchronized fun all() = pictures
}

/** What the reading saw since the notebook was left, for the player who comes back to it. */
class Sight {
    private var begun = false
    private var rested = true       // the notebook was open, so the next picture begins a new try
    private var running = false
    private var black = false
    private var since = 0.0
    private var blackSeconds = 0.0
    private var seenSeconds = 0.0
    private var size = ""
    private var ms = 0L
    private var readings = 0
    private var lastText = ""

    /** A new picture came; one that stands still stays true until the next. Tells whether a new try begins. */
    @Synchronized fun look(now: Double, black: Boolean, wide: Int, tall: Int): Boolean {
        val fresh = rested
        if (fresh) {
            blackSeconds = 0.0
            seenSeconds = 0.0
            readings = 0
            lastText = ""
            rested = false
            begun = true
        } else if (running) count(now)
        running = true
        since = now
        this.black = black
        size = "${wide}x$tall"
        return fresh
    }

    /** Nothing of the game can be seen now, for example as the phone stands upright. */
    @Synchronized fun pause(now: Double) {
        if (running) count(now)
        running = false
    }

    /** The notebook is open. */
    @Synchronized fun rest(now: Double) {
        pause(now)
        rested = true
    }

    @Synchronized fun read(ms: Long, lines: List<String>) {
        this.ms = ms
        readings++
        if (lines.isNotEmpty()) lastText = lines.joinToString(" / ")
    }

    private fun count(now: Double) {
        if (black) blackSeconds += now - since else seenSeconds += now - since
    }

    private val all get() = (blackSeconds + seenSeconds).toInt()

    /** Seconds, black seconds, readings. */
    @Synchronized fun numbers() = listOf(all, blackSeconds.toInt(), readings)

    /** [fromPs5]: the picture comes straight from the PS5, so nothing has to be opened beside Efelingo. */
    @Synchronized fun text(fromPs5: Boolean = false): String {
        if (!begun) return if (fromPs5) "Henüz görüntü yok. BAŞLAT'a bas; PS5'ten görüntü gelince burada yazar."
        else "Henüz görüntü yok. PS Remote Play'i aç, yarım dakika oyna, sonra buraya dön."
        val dark = "${blackSeconds.toInt()} saniyesi siyah"
        // the way to the game is seen even when the game itself is black
        if (blackSeconds >= SURELY_BLACK && blackSeconds > seenSeconds / 3) return "Görüntü SİYAH: $all saniyenin $dark geldi."
        val words = if (lastText.isEmpty()) "Henüz yazı okunmadı." else "Son okunan: ${lastText.take(LONGEST)}"
        return "Görüntü geliyor: $size, $all saniye ($dark). Bir okuma $ms ms, $readings kez okundu.\n$words"
    }

    private companion object {
        const val LONGEST = 120
        const val SURELY_BLACK = 5.0
    }
}
