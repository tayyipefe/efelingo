// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
package com.efe.altyazitr.local

import java.util.Locale

/** A kept term: its placeholder, its English and the Turkish put in its place. */
data class Slot(val placeholder: String, val english: String, val turkish: String)

/** A text whose terms stand behind placeholders. */
data class Protected(val text: String, val slots: List<Slot>)

/**
 * Keeps glossary terms away from the machine. A term becomes a made-up proper name ("Zarmon") before translation; the
 * machine leaves a proper name alone and puts its suffix after an apostrophe. After translation the name is found, the
 * Turkish term goes in its place and the suffix is made again for the term. A name missing from the translation makes
 * the result untrustworthy (null).
 */
object TermProtector {
    private val turkish = Locale("tr", "TR")

    /** No word in Turkish or English, no i/I, ending in a consonant, with back vowels. */
    val placeholders = listOf("Zarmon", "Velkor", "Dorvan", "Kelmar", "Tolvar", "Brandur", "Halvor", "Feldor")

    /** Puts placeholders for the terms; a placeholder that already occurs in [text] is not used. */
    fun protect(text: String, glossary: Glossary): Protected {
        val matches = glossary.find(text)
        if (matches.isEmpty()) return Protected(text, emptyList())
        val free = placeholders.filter { !text.contains(it, ignoreCase = true) }.toMutableList()
        val byTerm = mutableMapOf<String, Slot>()
        val output = StringBuilder()
        val used = mutableListOf<Slot>()
        var position = 0
        for (match in matches) {
            val key = match.english.lowercase(Locale.ROOT)
            var slot = byTerm[key]
            if (slot == null) {
                // with no name left the other terms are not kept; the machine translates them itself
                if (free.isEmpty()) continue
                slot = Slot(free.removeAt(0), match.english, match.turkish)
                byTerm[key] = slot
            }
            output.append(text, position, match.start).append(slot.placeholder)
            position = match.start + match.length
            if (slot !in used) used.add(slot)
        }
        output.append(text, position, text.length)
        return Protected(output.toString(), used)
    }

    /** Puts the Turkish terms back; every one of [slots] must be in [output], none of the others in [all]. */
    fun restore(output: String, slots: List<Slot>, all: List<Slot> = emptyList(), apostrophe: Char = '\''): String? {
        if (slots.isEmpty() && all.isEmpty()) return output
        for (slot in all) if (slot !in slots && pattern(slot.placeholder).containsMatchIn(output)) return null
        var text = output
        for (slot in slots) {
            val found = pattern(slot.placeholder).findAll(text).toList()
            if (found.isEmpty()) return null
            val builder = StringBuilder(text)
            for (match in found.asReversed()) {
                val suffix = match.groups[1]?.value ?: match.groups[2]?.value ?: ""
                var term = TurkishSuffix.attach(slot.turkish, suffix, apostrophe)
                if (startsSentence(text, match.range.first)) term = capitalize(term)
                builder.replace(match.range.first, match.range.last + 1, term)
            }
            text = builder.toString()
        }
        return text
    }

    /** The placeholder and the suffix after it: with an apostrophe ("Zarmon'a", "Zarmon 'a") or joined ("Zarmona"). */
    private fun pattern(placeholder: String) =
        Regex("(?<![\\p{L}\\p{N}])$placeholder(?:\\s?['’`´](\\p{L}+)|(\\p{L}+))?(?![\\p{L}\\p{N}])", RegexOption.IGNORE_CASE)

    /** The start of the text or of a sentence (only spaces, quotes, dashes or a sentence end before it). */
    private fun startsSentence(text: String, index: Int): Boolean {
        var i = index - 1
        while (i >= 0) {
            val c = text[i]
            if (c.isWhitespace() || c in "\"“'‘(-–—¡¿") { i--; continue }
            return c in ".!?…"
        }
        return true
    }

    private fun capitalize(term: String): String {
        val first = term.firstOrNull() ?: return term
        if (!first.isLowerCase()) return term
        return first.toString().uppercase(turkish) + term.substring(1)
    }
}
