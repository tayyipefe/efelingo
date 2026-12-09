// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
package com.efe.altyazitr.steady

/**
 * Cyrillic and Greek letters that look like Latin ones and that reading puts in a Latin letter's place ("Мар" → "Map",
 * "Cop: С'mon…" → "Cop: C'mon…").
 */
object LatinLookalikes {
    private val map = mapOf(
        'А' to 'A', 'В' to 'B', 'Е' to 'E', 'К' to 'K', 'М' to 'M', 'Н' to 'H', 'О' to 'O', 'Р' to 'P', 'С' to 'C',
        'Т' to 'T', 'Х' to 'X', 'а' to 'a', 'е' to 'e', 'о' to 'o', 'р' to 'p', 'с' to 'c', 'х' to 'x', 'у' to 'y',
        'Α' to 'A', 'Β' to 'B', 'Ε' to 'E', 'Ζ' to 'Z', 'Η' to 'H', 'Ι' to 'I', 'Κ' to 'K', 'Μ' to 'M', 'Ν' to 'N',
        'Ο' to 'O', 'Ρ' to 'P', 'Τ' to 'T', 'Υ' to 'Y', 'Χ' to 'X', 'ο' to 'o',
    )

    /** Every letter of the table as its Latin twin. */
    internal fun latin(text: String): String = text.map { map[it] ?: it }.joinToString("")

    /**
     * A subtitle line whose letters are mostly Latin (at least four Latin letters for each other one) gets the
     * look-alikes as Latin letters; a Russian or Greek line stays as it is.
     */
    fun fold(text: String): String {
        var latinLetters = 0
        var otherLetters = 0
        for (c in text) {
            if (!c.isLetter()) continue
            if (c.code < 0x250) latinLetters++ else otherLetters++
        }
        return if (otherLetters > 0 && latinLetters >= 4 * otherLetters) latin(text) else text
    }
}
