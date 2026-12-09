package com.efe.altyazitr.steady

/** How long the lines took from the PS5's picture to the screen that shows their Turkish. */
class LineTiming {
    private val last = ArrayDeque<Long>()

    @Synchronized fun add(ms: Long) {
        last.addLast(ms)
        while (last.size > KEPT) last.removeFirst()
    }

    /** "Son satır: 420 ms, ortalama 510 ms"; empty before the first line. */
    @Synchronized fun text(): String {
        if (last.isEmpty()) return ""
        return "Son satır: ${last.last()} ms, ortalama ${Math.round(last.average())} ms"
    }

    private companion object {
        const val KEPT = 20
    }
}
