package com.efe.altyazitr

/**
 * Her şeyi çevir: the whole PS5 picture is read again when it changed and [every] seconds passed, and its texts go
 * over the game without a press. Texts that stay are sent again every [keep] seconds, so the television keeps them;
 * texts that went away are taken away once. Only the reading loop's thread uses it.
 */
class LiveScreen(private val every: Double = EVERY, private val keep: Double = KEEP) {
    private var readAt = Double.NEGATIVE_INFINITY
    private var sentAt = Double.NEGATIVE_INFINITY
    private var sent: List<Patch> = emptyList()
    private val took = ArrayDeque<Long>()

    fun ready(now: Double) = now - readAt >= every

    fun read(now: Double, ms: Long) {
        readAt = now
        took.addLast(ms)
        while (took.size > 3) took.removeFirst()
    }

    /** The phone cannot keep up: its last three whole readings took more than [SLOW_MS] on average. */
    val slow get() = took.size >= 3 && took.average() > SLOW_MS

    /**
     * The texts worth a patch: words, not Turkish, and not the subtitles, which get their own Turkish below. The
     * wrapped lines of one text come as one, so it is translated whole and its Turkish fills the same place.
     */
    fun texts(found: List<Line>, talks: List<Line>): List<Block> {
        // [talks] are all the lines read where the subtitles stand; a menu or a hint there is no talk and stays here
        val said = joinTalks(talks)
        return blocks(found.filter { line ->
            line.text.count(Char::isLetter) >= 3 && !looksTurkish(line.text) && said.none { it.box.overlap(line.box) > 0.3f }
        }).take(Patches.MOST)
    }

    /** Whether [patches] go out now. */
    fun send(now: Double, patches: List<Patch>): Boolean {
        val due = patches != sent || (patches.isNotEmpty() && now - sentAt >= keep)
        if (due) {
            sent = patches
            sentAt = now
        }
        return due
    }

    companion object {
        const val EVERY = 2.0
        const val KEEP = 4.0
        /** How long the television keeps live texts that are not sent again. */
        const val HOLD = 9.0
        const val SLOW_MS = 1500.0
    }
}
