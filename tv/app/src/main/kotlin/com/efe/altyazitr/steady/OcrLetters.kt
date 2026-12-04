// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
package com.efe.altyazitr.steady

/**
 * Letter-level misreads that a translator would carry over as meaningless characters:
 * - A sentence-ending "!" read as an apostrophe ("Fuck you'", "Stop honking' You giving me…") becomes "!"; one after
 *   "!", "?" or "." goes. Spoken endings ("somethin'", "gon'", "ol'") and an open quotation stay. After the first word
 *   of the line, with a sentence following, it is the colon of a speaker's name ("Jason' We're…" → "Jason: We're…").
 * - In capitals, a word's "W" read as "VV" ("VVERE") becomes "W"; "-r " before a word in capitals is its "T"
 *   ("-r HAT" → "THAT"); "I-r's" is "IT'S"; "NFW" is "NEW"; a contraction whose apostrophe was read as a space
 *   ("YOU RE", "DON T", "LET S", "I M") gets it back.
 * - "Yo", "Yup", "Y'know" split after a coloured name ("Y o! Put that…") are joined at the start of a line.
 * - "of" read as "ot" between two small words ("Rest at site ot grace").
 */
object OcrLetters {
    private val doubleV = Regex("""(?<![\p{L}'’])([Vv])[Vv](?=\p{L})""")
    private val dashedT = Regex("""(?<![\p{L}\p{N}])[-–]r (?=\p{Lu}{2,}(?!\p{Ll}))""")
    private val dashedIt = Regex("""(?<![\p{L}'’])I-r(?=['’][sS](?!\p{L}))""")
    private val nfwNew = Regex("""(?<![\p{L}'’])NFW(?= \p{Lu}{2,})""")
    private val otOf = Regex("""(?<=\p{Ll} )ot(?= \p{Ll})""")
    private val spacedContraction = Regex("""(?<![\p{L}'’])(?:(YOU|WE|THEY|WHO) (RE|VE|LL)|(DON|CAN|WON|ISN|AREN|DIDN|DOESN|WASN|WEREN|HAVEN|HASN|HADN|SHOULDN|WOULDN|COULDN|AIN) (T)|(IT|THAT|THERE|WHAT|LET|HE|SHE|WHO) (S)|(I) (M|LL|VE))(?![\p{L}'’])""")
    private val splitYo = Regex("""^Y (?=(?:o|up|ep|eah|['’]know|['’]all)(?!\p{L}))""")

    /** An apostrophe that ends a word, then the line's end or a word in capitals ("hands'", "honking' You"). */
    private val closingMark = Regex("""(?<=[\p{L}.!?])['’](?=$|\s+["“]?\p{Lu})""")

    /** A quotation opened with an apostrophe ("'Real good."); spoken shortenings ("'em", "'cause") are none. */
    private val openingQuote = Regex("""(?:^|\s)['‘’](\p{L}+)""")

    /** Spoken word endings that put an apostrophe in a letter's place ("gon'", "ol'", "wit'", "an'"). */
    private val droppedEndings = setOf("gon", "ol", "wit", "an", "o", "n", "fo", "lil", "tha", "th", "ya", "y", "mo")
    private val elisions = setOf(
        "em", "cause", "cuz", "bout", "til", "till", "sup", "round", "kay", "n", "nother", "tis", "twas", "fore", "ere", "ey", "ay",
    )

    /** The line with its letter misreads repaired. */
    fun repair(line: String): String {
        var text = repairCaps(line)
        if (text.startsWith("Y ")) text = splitYo.replace(text, "Y")
        if ('\'' in text || '’' in text) text = exclamations(text)
        return text
    }

    /** Only the mixed-up letters ("VV", "-r HE", "I-r's", "NFW", "YOU RE", "site ot grace"): safe for any text. */
    fun repairCaps(line: String): String {
        var text = line
        if ('V' in text || 'v' in text) text = doubleV.replace(text) { if (it.groupValues[1] == "V") "W" else "w" }
        if ("-r " in text || "–r " in text) text = dashedT.replace(text, "T")
        if ("I-r" in text) text = dashedIt.replace(text, "IT")
        if ("NFW" in text) text = nfwNew.replace(text, "NEW")
        if (" ot " in text) text = otOf.replace(text, "of")
        if (' ' in text) text = spacedContraction.replace(text) { match ->
            val g = (1 until match.groups.size step 2).firstOrNull { match.groups[it] != null }
            if (g == null) match.value else "${match.groups[g]!!.value}'${match.groups[g + 1]!!.value}"
        }
        return text
    }

    private fun exclamations(line: String): String {
        // an opened quotation may be what the last apostrophe closes
        if (openingQuote.findAll(line).any { it.groupValues[1].lowercase() !in elisions }) return line
        return closingMark.replace(line) { match ->
            val index = match.range.first
            val last = line[index - 1]
            if (last == '.' || last == '!' || last == '?') return@replace ""
            var start = index
            while (start > 0 && line[start - 1].isLetter()) start--
            val word = line.substring(start, index).lowercase()
            // an apostrophe after a contraction ("can't'") goes
            if (start > 0 && (line[start - 1] == '\'' || line[start - 1] == '’')) return@replace ""
            if (word.endsWith("in") || word in droppedEndings) return@replace match.value
            val speaker = start == 0 && start < index && line[start].isUpperCase() && match.range.last + 1 < line.length
            if (speaker) ":" else "!"
        }
    }
}
