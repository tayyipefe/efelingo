// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
package com.efe.altyazitr.steady

import com.efe.altyazitr.Line

/** The PS5's readings cleaned as CouchSubs does before they become talks; every kept line keeps its box. */
object LineCleaner {
    fun clean(lines: List<Line>): List<Line> {
        val alone = lines.size == 1
        return lines.mapNotNull { line ->
            val folded = LatinLookalikes.fold(OcrNoise.clean(line.text))
            val text = if (folded.any { it.isLetter() } && folded.none { it.isLowerCase() }) OcrLetters.repairCaps(folded)
            else OcrLetters.repair(folded)
            if (dropped(text, alone)) null else line.copy(text = text)
        }
    }

    /** Blank, a crumb, junk, a controller hint, a label read on its own, or a reading that broke the line. */
    private fun dropped(text: String, alone: Boolean): Boolean =
        text.isBlank() || OcrNoise.isCrumb(text) || OcrNoise.looksGarbled(text) || OcrNoise.looksBracketGarbled(text) ||
            ButtonPrompts.isPrompt(text) || (alone && ButtonPrompts.isActionLabel(text)) || ReadPlausibility.reason(text) != null
}
