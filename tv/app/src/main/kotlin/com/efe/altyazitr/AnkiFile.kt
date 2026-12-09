package com.efe.altyazitr

/**
 * The words learned from the games as a text file Anki reads by itself (Anki 2.1.54 and later read the # lines):
 * the word on the front; its Turkish and the line of the game it came in on the back.
 */
object AnkiFile {
    fun write(cards: List<LessonBook.Card>): String = buildString {
        append("#separator:tab\n#html:true\n#deck:Efelingo\n#tags:efelingo\n")
        for (card in cards) {
            append(clean(card.word)).append('\t').append(clean(card.meaning))
            if (card.english.isNotBlank()) append("<br><i>").append(clean(card.english)).append("</i>")
            if (card.turkish.isNotBlank()) append("<br>").append(clean(card.turkish))
            append('\n')
        }
    }

    private fun clean(text: String) = text.replace(Regex("\\s+"), " ").trim()
        .replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
}
