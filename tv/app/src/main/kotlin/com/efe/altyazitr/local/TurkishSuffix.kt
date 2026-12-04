// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
package com.efe.altyazitr.local

import java.util.Locale

/**
 * The Turkish suffix of a kept term. The machine puts a suffix on the placeholder name ("Zarmon'a"); the suffix is made
 * again for the real term in the same case: vowel harmony, buffer letters (Freya'ya), consonant assimilation (Kratos'ta),
 * an apostrophe after a proper name, a common noun joined and softened (kılıcı), and a many-word term ending in a high
 * vowel as a compound (Leviathan Baltası'nı).
 */
object TurkishSuffix {
    private val turkish = Locale("tr", "TR")
    private val vowels = setOf('a', 'e', 'ı', 'i', 'o', 'ö', 'u', 'ü')
    private val backVowels = setOf('a', 'ı', 'o', 'u')
    private val roundedVowels = setOf('o', 'u', 'ö', 'ü')
    private val highVowels = setOf('ı', 'i', 'u', 'ü')
    private val voiceless = setOf('f', 's', 't', 'k', 'ç', 'ş', 'h', 'p')
    /** A longer "suffix" is most likely none; it is left alone. */
    private const val MAX_SUFFIX_LENGTH = 12

    /** [term] with a suffix. [suffix] is the one the machine put on the placeholder (without apostrophe). */
    fun attach(term: String, suffix: String, apostrophe: Char = '\''): String {
        if (term.isEmpty() || suffix.isEmpty()) return term
        val body = suffix.lowercase(turkish).toMutableList()
        if (body.size > MAX_SUFFIX_LENGTH || !body.all { it.isLetter() }) return term + apostrophe + suffix

        val proper = term.first().isUpperCase()
        val lastWord = (term.split(' ').lastOrNull() ?: term).lowercase(turkish)
        val lastLetter = lastWord.lastOrNull { it.isLetter() } ?: ' '
        var lastVowel = lastWord.lastOrNull { it in vowels }
        // an abbreviation without vowels ("XP", "HP") is read by its letter names: front, ending in a vowel
        val endsWithVowel = lastVowel == null || lastLetter in vowels
        if (lastVowel == null) lastVowel = 'e'
        val compound = ' ' in term && lastLetter in highVowels && lastWord.length >= 3
        val isVoiceless = !endsWithVowel && lastLetter in voiceless

        // a leading buffer letter was for the placeholder ("Zarmon" ends in a consonant); it goes
        if (body.size >= 2 && body[0] == 'y' && (body[1] in vowels || body[1] == 'l')) body.removeAt(0)
        else if (body.size >= 3 && body[0] == 'n' && body[1] in highVowels && body[2] == 'n') body.removeAt(0)

        val genitive = body.size >= 2 && body[0] in highVowels && body[1] == 'n' && (body.size == 2 || body[2] !in vowels)
        val instrumental = body.size >= 2 && body[0] == 'l' && (body[1] == 'a' || body[1] == 'e') && !(body.size >= 3 && body[2] == 'r')
        var buffer = ""
        if (body[0] in vowels) {
            if (compound || (endsWithVowel && genitive)) buffer = "n" else if (endsWithVowel) buffer = "y"
        } else if (body[0] == 'd' || body[0] == 't') {
            if (compound) buffer = "n"
            body[0] = if (compound || !isVoiceless) 'd' else 't'
        } else if (instrumental && (endsWithVowel || compound)) {
            buffer = "y"
        }

        val harmonized = harmonize(body, lastVowel)
        if (proper) return term + apostrophe + buffer + harmonized
        val stem = if (buffer.isEmpty() && harmonized.first() in vowels) soften(term) else term
        return stem + buffer + harmonized
    }

    /** The a/e and ı/i/u/ü of the suffix follow the vowel before; "-ki" (Midgard'daki) does not change. */
    internal fun harmonize(body: List<Char>, lastVowel: Char): String {
        val output = StringBuilder()
        var previous = lastVowel
        for ((index, original) in body.withIndex()) {
            var c = original
            val invariantKi = c == 'i' && index > 0 && body[index - 1] == 'k' && index == body.size - 1
            if (!invariantKi && (c == 'a' || c == 'e')) {
                c = if (previous in backVowels) 'a' else 'e'
            } else if (!invariantKi && c in highVowels) {
                val back = previous in backVowels
                val rounded = previous in roundedVowels
                c = if (back) (if (rounded) 'u' else 'ı') else (if (rounded) 'ü' else 'i')
            }
            if (c in vowels) previous = c
            output.append(c)
        }
        return output.toString()
    }

    /** The last p/ç/k of a common noun softens before a suffix starting with a vowel; one-syllable words and t do not. */
    internal fun soften(term: String): String {
        if (term.length < 2) return term
        val last = term.last()
        val word = term.lowercase(turkish).split(' ').lastOrNull() ?: ""
        if (word.endsWith("nk")) return term.dropLast(1) + "g"
        if (word.count { it in vowels } < 2) return term
        return when (last) {
            'p' -> term.dropLast(1) + "b"
            'ç' -> term.dropLast(1) + "c"
            'k' -> term.dropLast(1) + "ğ"
            else -> term
        }
    }
}
