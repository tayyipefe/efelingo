// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr

/**
 * The lines waiting for the teacher: the ones wanted last go first (the line on the screen), each line is asked once,
 * and the teacher waits between questions, longer while the game's subtitles are being read so that their own
 * Gemini answers come first. A failed question pauses the teacher for a while; its lines may be asked again later.
 */
class TeachQueue(private val clock: () -> Long = System::currentTimeMillis) {
    private val lines = ArrayList<String>()
    private val tried = HashSet<String>()
    private var lastAsked = Long.MIN_VALUE / 2
    private var pausedUntil = Long.MIN_VALUE / 2

    @Synchronized fun want(english: List<String>) {
        for (line in english.asReversed()) {
            val key = squeeze(line)
            if (key in tried) continue
            lines.removeAll { squeeze(it) == key }
            lines.add(0, line)
        }
    }

    /** Takes out up to [count] lines to ask now. */
    @Synchronized fun next(count: Int): List<String> {
        val taken = lines.take(count)
        lines.subList(0, taken.size).clear()
        taken.forEach { tried += squeeze(it) }
        return taken
    }

    @Synchronized fun waiting(): Boolean = lines.isNotEmpty()

    /** How long to wait before the next question. */
    @Synchronized fun waitBefore(busy: Boolean): Long = maxOf(0L, lastAsked + (if (busy) BUSY_GAP else GAP) - clock())

    @Synchronized fun asked() { lastAsked = clock() }

    /** The question for these lines failed: they may be asked again after the pause; the others wait no more. */
    @Synchronized fun failed(asked: List<String>, limit: Boolean) {
        asked.forEach { tried -= squeeze(it) }
        lines.clear()
        pausedUntil = clock() + if (limit) LIMIT_PAUSE else PAUSE
    }

    @Synchronized fun paused(): Boolean = clock() < pausedUntil

    companion object {
        const val GAP = 4_000L
        const val BUSY_GAP = 30_000L
        const val PAUSE = 30_000L
        /** After Gemini said too many questions were asked (429). */
        const val LIMIT_PAUSE = 120_000L
        /** Lines in one question. */
        const val BATCH = 6
    }
}
