package com.efe.altyazitr

import kotlin.math.max
import kotlin.math.min

/** One thing that was said. Times are seconds. */
class Talk(@Volatile var english: String, var box: Box, val bornAt: Double) {
    @Volatile var goneAt: Double? = null
    @Volatile var version = 1          // goes up when the sentence grows
    @Volatile var turkish: String? = null   // "" means that there is nothing to show
    var answered = 0
    var shownAt: Double? = null
    var over = false
    val rows get() = max(1, (box.h / 0.05f).toInt())
}

private const val SAME = 0.75f
private const val SETTLED = 0.9f
private const val OWN = 0.7f
private const val OWNS = 3
private const val GROWTH = 3
private const val MIN_PART = 8
private const val REVIVE = 5.0      // seconds an ended talk may come back when its words are read again
private val WHOLE = Regex("""[.!?…]['"”’)]*$""")

/** Turns readings of the screen into talks: waits until a text stands still, forgives a miss. */
class TalkTracker {
    /** The Turkish that stands on the screen is never read back; a picture may still show the one before. */
    @Volatile var own = ""
        set(value) {
            if (value.isNotEmpty() && value != owns.firstOrNull()) owns = (listOf(value) + owns).take(OWNS)
            field = value
        }
    @Volatile private var owns = emptyList<String>()

    private class Seen(var line: Line, val since: Double) {
        var talk: Talk? = null
        var missed = 0
        var missedSince = 0.0
        var sure = false
    }

    private val seen = mutableListOf<Seen>()
    /** Talks that a reread with another meaning ended a moment ago; the reading may find their words again. */
    private val ended = ArrayDeque<Talk>()

    /** Returns talks that are new or have more words than before. A slow device does not wait for a second look. */
    fun feed(lines: List<Line>, now: Double, slow: Boolean = false): List<Talk> {
        val out = mutableListOf<Talk>()
        val parts = joinTalks(lines.filter { !isOwn(it.text) }).filter { !isOwn(it.text) }
        val matched = mutableSetOf<Seen>()
        val fresh = mutableListOf<Seen>()
        while (ended.isNotEmpty() && now - (ended.first().goneAt ?: now) > REVIVE) ended.removeFirst()
        for (part in parts) {
            val found = seen.firstOrNull { it !in matched && same(it.line.text, part.text) }
            // "I can do it." read again as "I can't do it." is another sentence, not the same one grown
            val changed = found != null && meaningChanged(found.line.text, part.text)
            if (changed) {
                seen -= found!!
                found.talk?.let { talk -> if (talk.goneAt == null) talk.goneAt = now; ended.addLast(talk) }
            }
            val again = if (!changed) null
            else ended.lastOrNull { similarity(it.english, part.text) >= SETTLED && !meaningChanged(it.english, part.text) }
            val old = if (changed) null else found
            if (old == null) {
                fresh += Seen(part, now).also {
                    if (again != null) {           // an end mark that flickers is not a new talk each time
                        again.goneAt = null
                        ended -= again
                        it.talk = again
                    } else if (slow && WHOLE.containsMatchIn(part.text)) {
                        it.talk = Talk(part.text, part.box, now).also { new -> out += new }
                    }
                }
                continue
            }
            matched += old
            old.missed = 0
            val still = similarity(old.line.text, part.text) >= SETTLED && part.text.length - old.line.text.length <= 1
            val talk = old.talk
            old.line = part
            if (!still) continue
            if (talk == null) {
                old.talk = Talk(part.text, part.box, old.since).also { out += it }
            } else if (part.text.length - talk.english.length >= GROWTH) {
                talk.english = part.text
                talk.box = part.box
                talk.version++
                out += talk
            } else if (WHOLE.containsMatchIn(part.text) && similarity(talk.english, part.text) < SETTLED) {
                // another finished sentence with some of the same words: a second speaker ("Where are you going?")
                if (talk.goneAt == null) talk.goneAt = now
                old.talk = Talk(part.text, part.box, now).also { out += it }
            }
        }
        for (old in seen.filter { it !in matched }) {
            if (old.missed++ == 0) old.missedSince = now
            val replaced = fresh.any { it.line.box.overlap(old.line.box) > 0.2f }
            if (old.missed < 2 && !replaced) continue
            seen -= old
            // a short sentence may be read only once on a slow device
            val talk = old.talk ?: Talk(old.line.text, old.line.box, old.since).also { out += it }
            talk.goneAt = old.missedSince
        }
        seen += fresh
        return out
    }

    fun clear(now: Double) {
        for (old in seen) old.talk?.let { if (it.goneAt == null) it.goneAt = now }
        seen.clear()
        ended.clear()
    }

    private fun isOwn(text: String): Boolean =
        looksTurkish(text) || owns.any { own -> similarity(squeeze(text), squeeze(own)) >= OWN ||
            squeeze(text).let { it.length >= MIN_PART && it in squeeze(own) } }

    private fun same(a: String, b: String): Boolean {
        if (similarity(a, b) >= SAME) return true
        val one = squeeze(a)
        val two = squeeze(b)
        return min(one.length, two.length) >= MIN_PART && (two.startsWith(one) || one.startsWith(two))
    }
}

private const val MARGIN = 0.25       // between two looks at the screen
private const val SHORTEST = 1.0      // every Turkish stays at least this long
private const val PATIENCE = 6.0      // without an answer before the next talk may go first
private const val CATCH_UP = 2.0      // when the next talk waits longer, reading time is enough
private const val TOO_LATE = 8.0      // after its English is gone a Turkish is only in the way
private const val FORGET = 40

fun readingTime(text: String): Double = 0.8 + 0.045 * text.length

/** Decides whose Turkish stands on the screen: as long as the English did, one after the other. */
class Conversation {
    private val talks = mutableListOf<Talk>()
    private var current: Talk? = null

    @Synchronized fun add(talk: Talk) {
        if (talk in talks) return
        talks += talk
        if (talks.size > FORGET) talks.removeAll { it.over && it !== current }
    }

    @Synchronized fun answer(talk: Talk, turkish: String, version: Int) {
        if (version < talk.answered) return
        if (turkish.isEmpty() && talk.turkish != null) return
        talk.answered = version
        talk.turkish = turkish
    }

    @Synchronized fun clear() {
        talks.clear()
        current = null
    }

    @Synchronized fun show(now: Double): Talk? {
        current?.let { if (isOver(it, now)) { it.over = true; current = null } }
        if (current == null) current = next(now)?.also { it.shownAt = now }
        return current
    }

    private fun following(talk: Talk): Talk? =
        talks.firstOrNull { it.bornAt > talk.bornAt && it.turkish?.isEmpty() != true }

    private fun next(now: Double): Talk? {
        for (talk in talks) {
            if (talk.over || talk.shownAt != null) continue
            val turkish = talk.turkish
            if (now - (talk.goneAt ?: now) > TOO_LATE) {
                talk.over = true
            } else if (turkish == null) {
                if (now - talk.bornAt < PATIENCE) return null   // its turn comes first
            } else if (turkish.isEmpty()) {
                talk.over = true
            } else {
                return talk
            }
        }
        return null
    }

    private fun isOver(talk: Talk, now: Double): Boolean {
        val following = following(talk)
        val gone = talk.goneAt
        if (gone == null && following == null) return false
        val shown = now - talk.shownAt!!
        var end = gone ?: now
        if (following != null) end = min(end, max(following.bornAt, talk.bornAt))
        var need = max(SHORTEST, end - talk.bornAt + MARGIN)
        val reading = readingTime(talk.turkish!!)
        val waiting = next(now)
        if (waiting == null) return gone != null && shown >= max(need, reading)
        if (now - waiting.bornAt > CATCH_UP) need = max(SHORTEST, min(need, reading))
        return shown >= need
    }
}
