// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
package com.efe.altyazitr.local

import com.efe.altyazitr.GamePack
import java.util.Locale

/**
 * The terms the phone keeps while it translates: a game's terms become the given Turkish, its names stay as written.
 * A match ignores case, takes whole words only, and the longer term comes first.
 */
class Glossary private constructor(private val terms: Map<String, Term>) {
    /** A term found in a text: where it is (UTF-16), its English and its Turkish. */
    data class TermMatch(val start: Int, val length: Int, val english: String, val turkish: String)

    internal data class Term(val english: String, val turkish: String, val exact: Boolean)

    /** Longest first; the search goes in this order. */
    private val ordered: List<Term> = terms.values.sortedWith(compareByDescending<Term> { it.english.length }.thenBy { it.english })

    /** Words that keep their capital (lower case); given to [Sentences.normalizeCase] as names. */
    val capitalWords: Set<String> = buildSet {
        // names kept only as written are common words too, so they do not get a capital
        for (term in ordered) if (!term.exact && term.english.any { it.isUpperCase() })
            for (word in term.english.split(' ')) if (word.length >= 2) add(word.lowercase(Locale.ROOT))
    }

    /**
     * The glossary with the names learned from speaker labels, kept only as written. Only names that occur in [text]
     * are added; a term the glossary has stays as it is. Without a name to add the glossary itself comes back.
     */
    fun keepingNames(names: Collection<String>, text: String): Glossary {
        val present = SpeakerNameGuard.occurring(names, text, exact = false).filter { it.lowercase(Locale.ROOT) !in terms }
        if (present.isEmpty()) return this
        val merged = terms.toMutableMap()
        for (name in present) add(merged, name, name, exact = true)
        return Glossary(merged)
    }

    /** The Turkish of a term; null when it is none. */
    fun turkish(english: String): String? = terms[collapse(english).lowercase(Locale.ROOT)]?.turkish

    /** The terms in a text: whole words, longer terms first, no overlapping shorter one; in the order of the text. */
    fun find(text: String): List<TermMatch> {
        if (ordered.isEmpty() || text.isEmpty()) return emptyList()
        val found = mutableListOf<TermMatch>()
        for (term in ordered) {
            var start = 0
            while (start < text.length) {
                val index = text.indexOf(term.english, start, ignoreCase = !term.exact)
                if (index < 0) break
                val end = index + term.english.length
                if (isBoundary(text, index - 1) && isBoundary(text, end) && found.none { index < it.start + it.length && it.start < end })
                    found.add(TermMatch(index, term.english.length, term.english, term.turkish))
                start = index + 1
            }
        }
        return found.sortedBy { it.start }
    }

    private fun isBoundary(text: String, index: Int): Boolean =
        index < 0 || index >= text.length || !text[index].isLetterOrDigit()

    companion object {
        val Empty = Glossary(emptyMap())

        /** A game pack's terms (English → Turkish) and its names, which stay as they are written. */
        fun of(pack: GamePack): Glossary {
            val terms = mutableMapOf<String, Term>()
            for (key in pack.terms.keys.sorted()) add(terms, key, pack.terms.getValue(key))
            for (name in pack.names) add(terms, name, name)
            return if (terms.isEmpty()) Empty else Glossary(terms)
        }

        private fun add(terms: MutableMap<String, Term>, english: String, turkish: String, exact: Boolean = false) {
            val en = collapse(english)
            val tr = collapse(turkish)
            // a term without letters would match everywhere; there are few placeholders, so very long terms are left out
            if (en.none { it.isLetter() } || tr.isEmpty() || en.length > 80) return
            terms[en.lowercase(Locale.ROOT)] = Term(en, tr, exact)
        }

        private fun collapse(text: String) = text.split(Regex("\\s+")).filter { it.isNotEmpty() }.joinToString(" ")
    }
}
