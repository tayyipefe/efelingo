// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
package com.efe.altyazitr.local

import com.efe.altyazitr.Engine
import com.efe.altyazitr.splitSpeaker
import java.util.Locale
import java.util.concurrent.ConcurrentHashMap

/**
 * The device's own machine (ML Kit) used the way CouchSubs uses it: sentence by sentence, a short sentence with the one
 * before as context, game phrases made plain, terms and names kept, safe Turkish fixes after. Its answers are kept.
 */
class PhoneEngine(
    private val machine: (String) -> String,
    private val glossary: () -> Glossary = { Glossary.Empty },
    private val guard: SpeakerNameGuard = SpeakerNameGuard(),
    clock: () -> Long = System::currentTimeMillis,
) : Engine {
    override val name = "Telefon"
    private val recent = RecentLines(clock)
    /** Every word of every speaker (lower case); an all-capitals sentence keeps their capital. */
    private val names = ConcurrentHashMap.newKeySet<String>()

    /** A text is null when the machine failed on it. A single text gets the line shown before as its context. */
    override fun translate(texts: List<String>): List<String?> =
        texts.map { text -> runCatching { line(text, alone = texts.size == 1) }.getOrNull() }

    /** Learns a speaker's name ("OLD MAN" → "old", "man"); its names are kept inside sentences too. */
    fun noteSpeaker(name: String) {
        name.split(' ').filter { it.length >= 2 }.forEach { names.add(it.lowercase(Locale.ROOT)) }
        guard.learn(name)
    }

    private fun line(text: String, alone: Boolean): String {
        val (speaker, body) = splitSpeaker(text)
        speaker?.let(::noteSpeaker)
        // the context of a short sentence: the sentence before it, or the last one of the line shown before
        val previousLine = if (alone) recent.shown(body) else null
        val pieces = Sentences.pieces(body)
        for (label in pieces.mapNotNull(Sentences::labelName)) noteSpeaker(label)
        var previous = previousLine?.let { Sentences.split(it).lastOrNull() }
        val translations = pieces.map { piece ->
            if (!piece.translate) null
            else {
                val context = if (isShort(piece.text)) previous else null
                sentence(piece.text, context).also { previous = piece.text }
            }
        }
        // the way of address looks at the whole line ("Sana söyledim. Bekle!")
        val final = TurkishPostEdit.register(translations)
        val joined = pieces.indices.joinToString("") { final[it] ?: pieces[it].text }
        return if (speaker != null) "$speaker: $joined" else joined
    }

    /** One sentence: first with its context (when given), then alone, and without kept terms when a term got lost. */
    private fun sentence(sentence: String, context: String?): String {
        // names learned from speaker labels are kept inside sentences too ("Price, get down!")
        val terms = glossary().keepingNames(guard.protected, if (context == null) sentence else context + "\n" + sentence)
        val known = names.toSet() + terms.capitalWords
        fun prepare(text: String) = GameEnglish.plain(Sentences.normalizeCase(text, known))
        val apostrophe = if ('’' in sentence) '’' else '\''

        if (context != null) {
            val hidden = TermProtector.protect(prepare(context) + SEPARATOR + prepare(sentence), terms)
            val tail = hidden.text.substringAfterLast(SEPARATOR)
            val expected = hidden.slots.filter { tail.contains(it.placeholder) }
            val after = afterSeparator(machine(hidden.text), sentence)
            val restored = after?.let { TermProtector.restore(it, expected, hidden.slots, apostrophe) }
            if (restored != null) return TurkishPostEdit.apply(sentence, restored)
        }

        val single = TermProtector.protect(prepare(sentence), terms)
        val translated = machine(single.text)
        if (single.slots.isEmpty()) return TurkishPostEdit.apply(sentence, translated)
        TermProtector.restore(translated, single.slots, single.slots, apostrophe)?.let { return TurkishPostEdit.apply(sentence, it) }
        // the machine dropped a placeholder: a whole translation without the term is better than one missing a part
        return TurkishPostEdit.apply(sentence, machine(prepare(sentence)))
    }

    companion object {
        /** A sentence with fewer words than this is translated together with the sentence before. */
        const val SHORT_LINE_WORDS = 4
        /** Between the context and the short sentence. */
        const val SEPARATOR = " *** "
        private const val SEPARATOR_CORE = "***"

        fun isShort(sentence: String): Boolean {
            val words = sentence.split(Regex("\\s+")).count { word -> word.any { it.isLetter() } }
            return words in 1 until SHORT_LINE_WORDS
        }

        /** The part after the separator; null when it is not there exactly once, a side has no letter, or it is too long. */
        fun afterSeparator(output: String, source: String): String? {
            val first = output.indexOf(SEPARATOR_CORE)
            if (first < 0 || output.indexOf(SEPARATOR_CORE, first + SEPARATOR_CORE.length) >= 0) return null
            val before = output.substring(0, first)
            val after = output.substring(first + SEPARATOR_CORE.length).trim()
            // stars stuck together ("****") are unclear too
            if (after.startsWith("*") || before.endsWith("*")) return null
            if (before.none { it.isLetter() } || after.none { it.isLetter() }) return null
            if (after.length > 3 * source.length + 20) return null
            return after
        }
    }
}

/**
 * The line shown last: the context of a short line. The same line read again gets the same context (its Turkish does
 * not change on the screen); a context line shown long ago is no context.
 */
class RecentLines(private val clock: () -> Long = System::currentTimeMillis) {
    private data class Last(val text: String, val context: String?, val seen: Long)

    private var last: Last? = null

    /** Notes that the line is shown; gives the line shown before it (or null). */
    @Synchronized
    fun shown(text: String): String? {
        val now = clock()
        val previous = last
        if (previous != null && previous.text == text) {
            last = previous.copy(seen = now)
            return previous.context
        }
        val context = previous?.takeIf { now - it.seen <= MAX_AGE_MS }?.text
        last = Last(text, context, now)
        return context
    }

    companion object {
        const val MAX_AGE_MS = 20_000L
    }
}
