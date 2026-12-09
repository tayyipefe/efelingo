// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
package com.efe.altyazitr.steady

/** Whether a line ends with a full stop, "!", "?" or "…" (closing quotes and brackets do not count). */
internal fun endsSentence(raw: String): Boolean {
    val text = raw.trim().trimEnd('"', '\'', '”', '’', '»', ')', ']')
    return text.isNotEmpty() && text.last() in ".!?…"
}

/**
 * In fancy fonts and in fading or flickering subtitles, reading turns some words into a mix of letters, digits and
 * symbols ("ou$3e", "waters2aljd"). Pieces with a symbol inside or letters and digits woven together go; junk stuck to a
 * real word is cut off it. Usual forms like "PS5", "R2", "2nd", "100m", "$500" stay.
 */
object OcrNoise {
    private const val SYMBOLS = "$@#%^*_=|\\~<>{}¢£¥§©®°±µ¶¤"
    private val leadingNumber = Regex("^\\d+(?:m|km|ft|yd)?[.?!:;]?$")
    private val usual = Regex(
        "^(?:[A-Za-z]{1,4}\\d{1,4}|\\d+(?:st|nd|rd|th|s|k|K|m|km|kg|cm|mm|p|x|fps|hp|HP|XP|xp|v|V|D|d)|[xX]\\d{1,3}|\\d+[.,]\\d+[A-Za-z]{0,3}|\\d{1,2}[:.]\\d{2}(?:am|pm|AM|PM)?)$"
    )

    fun clean(line: String): String {
        val kept = mutableListOf<String>()
        val tokens = line.split(Regex("\\s+")).filter { it.isNotEmpty() }
        for ((index, token) in tokens.withIndex()) {
            val (lead, core, trail) = split(token)
            // "'II" at the start of speech is "I'll" ([isMisreadIll])
            if (trail.isEmpty() && isMisreadIll(lead, core) && index + 1 < tokens.size &&
                tokens[index + 1].firstOrNull { it.isLetter() }?.isLowerCase() == true &&
                (kept.isEmpty() || kept.last().last() in ":.?!…")
            ) {
                kept.add(lead.dropLast(1) + "I'll")
                continue
            }
            // a lone "l" or "|" is mostly a misread "I"; without a small word after it and without ?/! it may be the
            // subtitle box's edge
            val pronoun = misreadI(core)
            if (pronoun != null) {
                val next = if (index + 1 < tokens.size) tokens[index + 1].firstOrNull { it.isLetter() } ?: '\u0000' else '\u0000'
                val endsQuestionOrExclamation = trail.any { it == '?' || it == '!' }
                if (pronoun != "I" || next.isLowerCase() || endsQuestionOrExclamation) kept.add(lead + pronoun + trail)
                continue
            }
            // only marks like "?!", ".", ",": invented at the line's start or after a finished sentence; one that fell
            // off a word is stuck back to it ("going ?!")
            if (core.isEmpty() && isStrayPunctuation(token)) {
                if (kept.isNotEmpty() && kept.last().last() !in ".?!…,;:") kept[kept.size - 1] = kept.last() + token
                continue
            }
            // only symbols ("_", "~", "="): the lost letters of a coloured word on a light ground
            if (isSymbolOnly(core)) {
                if (trail.isNotEmpty() && kept.isNotEmpty()) kept[kept.size - 1] = kept.last() + trail
                continue
            }
            val fixed = cleanCore(core)
            if (fixed != null) kept.add(lead + fixed + trail)
            // the marks after thrown-away junk belong to the sentence ("ou$3e," keeps the comma)
            else if (trail.isNotEmpty() && kept.isNotEmpty()) kept[kept.size - 1] = kept.last() + trail
        }
        // the number of a gauge next to the subtitle sticks to the line's start ("9? We'll lose", "23m CESARE: Here!")
        if (kept.size >= 3 && leadingNumber.matches(kept[0]) && kept[1][0].isUpperCase()) kept.removeAt(0)
        return withoutLeadingMark(kept.joinToString(" "))
    }

    /** Upright strokes that a speaker's mark is read as ("II", "ll", "|", "1", "!"). */
    private const val STROKES = "Il|1i!¦"
    /** Marks stuck to the reading of a speaker's mark (";I..", ".1", "I'll"). */
    private const val MARK_PUNCTUATION = ".,;:'’`"
    private const val BULLETS = "•·●○◦▪■□►▶◆◇"
    /** Dash, underscore and double quote stuck to the mark (".1-", "1_•", "lil.--", "Ill..\""). */
    private const val MARK_JUNK = "-_\"“”–—"
    /** A single small letter that is the reading of an icon; letters that are words ("a", "o", "y", "u", "i", "l") are not. */
    private const val GLYPH_LETTERS = "bcdefghjkmnpqrstvwxz"

    /**
     * A speaker's mark at the line's start, read as text, goes: some games put a bar or a dot left of the speaker's
     * subtitle and reading made it "II", "ill .1", ";I..", "I'll", "0", "•" ("II Let's go."). Only up to the first few
     * pieces, followed by a sentence starting with a capital that has a word in small letters ("II Fast Furious" stays).
     * "II" inside the line ("Mafia II") stays; a lone "I" goes only as the reading of a coloured name ([nameMark]);
     * "0"/"O"/"1" only when the sentence ends with a mark.
     */
    fun withoutLeadingMark(line: String): String {
        val tokens = line.split(Regex("\\s+")).filter { it.isNotEmpty() }
        // an opening bracket stuck to the speaker's name ("[Billy: Holy shit.")
        if (tokens.size > 1 && isBracketedLabel(tokens[0])) return (listOf(tokens[0].drop(1)) + tokens.drop(1)).joinToString(" ")
        var marks = if (tokens.size >= 3 && tokens[0] == "I" && tokens[1] == "I") 2 else 0
        var digit = false
        while (marks < 4 && marks < tokens.size - 1) {
            val kind = leadingMark(tokens[marks]) ?: nameMark(tokens, marks) ?: break
            digit = digit || kind
            marks++
        }
        if (marks == 0) return line
        // "Yr. Y o, what's up": the "Y" after a name's crumb starts a word that goes on in small letters ("Yo")
        if (marks > 1 && tokens[marks - 1] == "Y" && tokens[marks].firstOrNull { it.isLetter() }?.isLowerCase() == true) marks--
        val rest = tokens.drop(marks)
        val first = rest[0]
        val letter = first.firstOrNull { it.isLetter() } ?: return line
        if (!letter.isUpperCase() || first.trimStart('"', '\'', '“', '‘', '(', '[', '¿', '¡').firstOrNull() != letter) return line
        val speaker = first.endsWith(':')
        if (!speaker && first.none { it.isLowerCase() } && first.count { it.isLetter() } > 1) return line
        if (rest.size > 1 && !speaker && rest.drop(1).none { word -> word.firstOrNull { it.isLetter() }?.isLowerCase() == true }) return line
        if (digit && !endsSentence(line)) return line
        return rest.joinToString(" ")
    }

    /** Whether the piece is the reading of a speaker's mark: not null; true for a digit or a circle ("0", "O", "1"). */
    private fun leadingMark(token: String): Boolean? {
        if (token.all { it in BULLETS }) return false
        if (token == "0" || token == "O") return true
        if (token.length == 1 && token[0] in GLYPH_LETTERS) return false
        val strokes = token.filter { it !in MARK_PUNCTUATION && it !in BULLETS && it !in MARK_JUNK }
        if (strokes.isEmpty() || strokes.length > 3 || !strokes.all { it in STROKES }) return null
        // a lone "I" is the pronoun; with a mark before it (";I..") it is a mark. A quoted "I" and a stuttered "I-I" stay.
        if (strokes == "I" && (token[0] == 'I' || token[0] == '"' || token[0] == '“')) return null
        if (isStutter(token)) return null
        // a "1" with a dash, underscore, quote or bullet stuck to it is a mark, not a number: no sentence end is needed
        val junk = token.any { it in BULLETS || it in MARK_JUNK }
        return !junk && strokes.all { it == '1' }
    }

    /** A pronoun stuttered with dashes ("I-I", "I-I-I,"); "II-I" is a mark. */
    private fun isStutter(token: String): Boolean {
        val core = token.trimEnd('.', ',', ';', ':', '!', '?')
        if (core.length < 3 || core.length % 2 == 0) return false
        return core.withIndex().all { (i, c) -> if (i % 2 == 0) c == 'I' else c == '-' || c == '–' || c == '—' }
    }

    /**
     * A crumb at the line's start that is a mark by itself: a lone bracket or apostrophe, an icon letter with a mark
     * ("h:", "f.", "N'"), a bracketed stroke ("(III"), the "Y" reading of a coloured name, or a dash after another mark.
     */
    private fun isLooseMark(token: String, afterMark: Boolean): Boolean {
        if (token in listOf("(", "[", ")", "]", "'", "’")) return true
        if (afterMark && token.isNotEmpty() && token.all { it == '-' || it == '–' || it == '—' }) return true
        if (isNameRemnant(token, afterMark)) return true
        if (token.length in 3..4 && token[0] == '(' && token.drop(1).all { it in STROKES }) return true
        if (token.length == 2 && token[0].lowercaseChar() in GLYPH_LETTERS && (token[1] == '\'' || token[1] == '’')) return true
        if (token.length < 2 || token[0] !in GLYPH_LETTERS) return false
        return token.drop(1).all { it in ".,;:'’" }
    }

    /** A one-word name that starts with a capital and ends with a colon ("Lucia:", "Bae-Luxe:"). */
    private fun isBareLabel(token: String): Boolean {
        if (token.length < 3 || token.last() != ':' || !token[0].isUpperCase()) return false
        val body = token.substring(1, token.length - 1)
        return body.all { it.isLetter() || it in "'’.-" } && body.any { it.isLowerCase() }
    }

    /** A speaker's name with an opening bracket stuck to it ("[Billy:", "(Lucia:"). */
    private fun isBracketedLabel(token: String): Boolean =
        token.length >= 4 && (token[0] == '[' || token[0] == '(') && isBareLabel(token.drop(1))

    /** A coloured speaker's name read as "Y", "Y.", "(Y.", "yr", "Yr."; a small "y" only after another mark. */
    private fun isNameRemnant(token: String, afterMark: Boolean): Boolean {
        val core = token.trimStart('(').trimEnd('.', ',', ';', ':', '\'', '’')
        return core == "Y" || core == "Yr" || core == "yr" || (afterMark && token == "y")
    }

    /**
     * A coloured speaker's name read as "I", "I.", "I:", "I.-", "I,": a mark when a word with a capital that is not the
     * pronoun "I" follows (other marks skipped); "I," only when a mark follows at once ("I, for one" stays).
     */
    private fun nameMark(tokens: List<String>, index: Int): Boolean? {
        val token = tokens[index]
        if (isLooseMark(token, index > 0)) return false
        // a single capital icon letter before the speaker's name ("J Lucia: All that,")
        if (token.length == 1 && token[0].isUpperCase() && token[0].lowercaseChar() in GLYPH_LETTERS &&
            index + 1 < tokens.size && isBareLabel(tokens[index + 1])) return false
        // a coloured name read as "It:" before a capital ("It: Oh, fuck.")
        if (token == "It:" || token == "lt:") {
            val first = tokens.getOrNull(index + 1)?.trimStart('"', '\'', '“', '‘')?.firstOrNull() ?: return null
            return if (first.isLetter() && first.isUpperCase()) false else null
        }
        if (token[0] != 'I' || !token.drop(1).all { it in ".,;:-–—" }) return null
        var next = index + 1
        while (next < tokens.size && (leadingMark(tokens[next]) != null || isLooseMark(tokens[next], true))) next++
        if (next >= tokens.size) return null
        if (token == "I," && next == index + 1) return null
        val word = tokens[next]
        if (word == "I" || listOf("I'", "I’", "I-", "I–", "I—").any { word.startsWith(it) }) return null
        val letter = word.trimStart('"', '\'', '“', '‘').firstOrNull() ?: return null
        return if (letter.isLetter() && letter.isUpperCase()) false else null
    }

    /** How much a reading looks like words; picks the better of two readings of one picture. */
    fun score(text: String): Int {
        var score = 0
        for (token in text.split(Regex("\\s+")).filter { it.isNotEmpty() }) {
            val core = split(token).second
            val letters = core.filter { it.isLetter() }
            if (letters.isEmpty()) continue
            val clean = cleanCore(core) == core && normalCase(core) && core.none { it in "[]()" } && !vowelless(letters)
            score += if (clean) letters.length else -2 * letters.length
        }
        return score
    }

    /**
     * Whether the reading looks like junk: more than a sixth of its letters are in broken words (mixed case, symbols,
     * no vowels like "Gtt"). Fading subtitles mix two lines into junk that may end with a full stop ("Gtt solkolfege.").
     */
    fun looksGarbled(text: String): Boolean {
        var good = 0
        var bad = 0
        for (token in text.split(Regex("\\s+")).filter { it.isNotEmpty() }) {
            val core = split(token).second
            val letters = core.filter { it.isLetter() }
            if (letters.isEmpty()) continue
            val clean = cleanCore(core) == core && normalCase(core) && core.none { it in "[]()" } && !vowelless(letters)
            if (clean) good += letters.length else bad += letters.length
        }
        return bad * 6 > good + bad
    }

    /**
     * A reading broken by an unclosed bracket ("One [Ikan Ipufl"): reading turns the Turkish "Ç" into "[" or "(". A word
     * with an opening bracket stuck to a capital, without its closing one in the line, is broken; the share is the
     * one of [looksGarbled]. A closing bracket ("[Laughs] Come here.") is fine.
     */
    fun looksBracketGarbled(text: String): Boolean {
        val trimmed = text.trim()
        var good = 0
        var bad = 0
        var bracketed = false
        for (token in trimmed.split(Regex("\\s+")).filter { it.isNotEmpty() }) {
            val core = split(token).second
            val letters = core.filter { it.isLetter() }
            if (letters.isEmpty()) continue
            val open = token.length > 1 && (token[0] == '[' || token[0] == '(') && token[1].isLetter() && token[1].isUpperCase() &&
                !trimmed.contains(if (token[0] == '[') ']' else ')')
            if (open) bracketed = true
            val clean = !open && cleanCore(core) == core && normalCase(core) && core.none { it in "[]()" } && !vowelless(letters)
            if (clean) good += letters.length else bad += letters.length
        }
        return bracketed && bad * 6 > good + bad
    }

    /** Only symbols: no letter and no digit, at least one of [SYMBOLS]. */
    private fun isSymbolOnly(core: String) =
        core.isNotEmpty() && core.none { it.isLetter() || it.isDigit() } && core.any { it in SYMBOLS }

    /**
     * Whether the line is a crumb of reading, not speech: the rest of a small gauge or of a fading line ("one ready.",
     * "ar."). At most three words starting with a small letter (or a mark that is no letter), or no real word (two
     * letters or more with a vowel), or a line that looks like junk. Short speech with a capital ("Go!", "Okay.") is none.
     */
    fun isCrumb(text: String): Boolean {
        val trimmed = text.trim()
        if (trimmed.isEmpty()) return true
        if (looksGarbled(trimmed)) return true
        val words = trimmed.split(Regex("\\s+")).filter { word -> word.any { it.isLetter() } }
        if (words.size > 3) return false
        val first = trimmed.firstOrNull { it.isLetter() || it.isDigit() }
        if (first != null && !(first.isLetter() && first.isUpperCase())) return true
        return words.none { word ->
            val letters = word.filter { it.isLetter() }.lowercase()
            letters.length >= 2 && letters.any { it in "aeiouyäöüıàáâèéêìíîòóôùúû" }
        }
    }

    /**
     * The word cannot be English: no vowels ([vowelless]), two letters that never stand together in English ("ijz"),
     * or letters mixed with digits or symbols. Only for choosing between two readings of a line.
     */
    fun isNonWord(word: String): Boolean {
        val core = split(word).second
        val letters = core.filter { it.isLetter() }
        if (letters.length < 2) return false
        if (cleanCore(core) != core || vowelless(letters)) return true
        return letters.lowercase().zipWithNext { a, b -> "$a$b" }.any { it in impossiblePairs }
    }

    /** Letter pairs that do not stand together in English words. */
    private val impossiblePairs = setOf(
        "bx", "cj", "cv", "cx", "dx", "fq", "fx", "gq", "gx", "hx", "jc", "jf", "jg", "jq", "js", "jv", "jw", "jx", "jz",
        "kq", "kx", "mx", "px", "pz", "qb", "qc", "qd", "qf", "qg", "qh", "qj", "qk", "ql", "qm", "qn", "qp", "qr", "qs",
        "qt", "qv", "qw", "qx", "qy", "qz", "sx", "vb", "vf", "vh", "vj", "vm", "vp", "vq", "vw", "vx", "wx", "xj", "xx",
        "zj", "zq", "zx",
    )

    /** Three letters or more without a vowel that are not an abbreviation in capitals ("Gtt", "rnnk"). */
    private fun vowelless(letters: String): Boolean =
        letters.length >= 3 && !letters.all { it.isUpperCase() } && letters.lowercase().none { it in "aeiouyäöüıàáâèéêìíîòóôùúû" } &&
            collapsed(letters.lowercase()) !in interjections

    /** Real interjections without vowels ("Hmm", "Shh", "Brr", "Grr", "Psst", "Pfft", "Mmm", "Zzz", "Tsk"), repeats as one. */
    private val interjections = setOf("hm", "m", "sh", "br", "gr", "pst", "pft", "tsk", "hrm", "z", "pht")

    private fun collapsed(text: String): String {
        val result = StringBuilder()
        for (character in text) if (result.isEmpty() || result.last() != character) result.append(character)
        return result.toString()
    }

    private fun normalCase(core: String): Boolean {
        val letters = core.filter { it.isLetter() }
        if (letters.all { it.isUpperCase() } || letters.drop(1).all { it.isLowerCase() }) return true
        return letters.drop(1).count { it.isUpperCase() } == 1 && letters.count { it.isLowerCase() } >= 2
    }

    /** "'II", "'ll", "'Il": reading lost the "I" of "I'll" and made "II" of the rest. */
    private fun isMisreadIll(lead: String, core: String): Boolean =
        lead.isNotEmpty() && (lead.last() == '\'' || lead.last() == '’') && core.length in 2..3 &&
            core.all { it == 'I' || it == 'l' || it == '|' }

    /** "l", "|", "l'm", "|'ll" → "I", "I'm", "I'll" (null: no such reading). */
    private fun misreadI(core: String): String? {
        if (core.isEmpty() || (core[0] != 'l' && core[0] != '|')) return null
        if (core.length == 1) return "I"
        if ((core[1] != '\'' && core[1] != '’') || core.substring(2) !in setOf("m", "ll", "ve", "d")) return null
        return "I" + core.substring(1)
    }

    /** Only "? ! . , ; :"; three dots ("...") are real punctuation. */
    private fun isStrayPunctuation(token: String) =
        token.isNotEmpty() && token.all { it in "?!.,;:" } && !(token.length >= 2 && token.all { it == '.' })

    /** The word itself; null when it is junk entirely. */
    private fun cleanCore(core: String): String? {
        val letters = core.count { it.isLetter() }
        val digits = core.count { it.isDigit() }
        val hasSymbol = core.any { it in SYMBOLS }
        if (letters == 0) return core
        if (!hasSymbol && digits == 0) return core
        if (!hasSymbol && isUsualMix(core)) return core
        // junk stuck to a real word: at least three letters at the front stay ("waters2aljd" → "waters")
        val prefix = core.takeWhile { it.isLetter() || it == '\'' || it == '’' || it == '-' }
        return if (prefix.count { it.isLetter() } >= 3) prefix else null
    }

    private fun isUsualMix(core: String) = core.split('-').all { part -> part.none { it.isDigit() } || usual.matches(part) }

    /** Punctuation or a symbol as .NET's char.IsPunctuation / char.IsSymbol see it. */
    private fun isEdge(c: Char): Boolean {
        if (c in SYMBOLS) return false
        val type = Character.getType(c).toByte()
        val punctuation = type == Character.CONNECTOR_PUNCTUATION || type == Character.DASH_PUNCTUATION ||
            type == Character.START_PUNCTUATION || type == Character.END_PUNCTUATION ||
            type == Character.INITIAL_QUOTE_PUNCTUATION || type == Character.FINAL_QUOTE_PUNCTUATION ||
            type == Character.OTHER_PUNCTUATION
        val symbol = type == Character.MATH_SYMBOL || type == Character.CURRENCY_SYMBOL ||
            type == Character.MODIFIER_SYMBOL || type == Character.OTHER_SYMBOL
        return punctuation || symbol || c in "\"'“”‘’«»()[]"
    }

    private fun split(token: String): Triple<String, String, String> {
        var start = 0
        var end = token.length
        while (start < end && isEdge(token[start])) start++
        while (end > start && isEdge(token[end - 1])) end--
        return Triple(token.substring(0, start), token.substring(start, end), token.substring(end))
    }
}
