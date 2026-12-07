package com.efe.altyazitr

/**
 * The colours a person gives the Turkish over the game on the Görünüm page: its letters, the speaker's name and the
 * box behind it. Plain numbers, so the television and the tests read them without Android's Color.
 */
object TalkColors {
    const val TEXT = "white"
    const val NAME = "gold"
    const val BOX = "dark"
    /** No box: the letters get a dark edge so they still read over a bright game. */
    const val NONE = "none"
    /** The game behind the Turkish, blurred: from the PS5's picture; a plain box when that picture is not known. */
    const val BLUR = "blur"
    /** The notebook paper of the "paper" style, offered on the same row as the boxes. */
    const val PAPER = "paper"

    val TEXTS = listOf("white" to "Beyaz", "yellow" to "Sarı", "cyan" to "Turkuaz", "green" to "Yeşil", "pink" to "Pembe")
    val NAMES = listOf("gold" to "Altın", "orange" to "Turuncu", "red" to "Kırmızı", "cyan" to "Turkuaz", "green" to "Yeşil", "white" to "Beyaz")
    val BOXES = listOf("dark" to "Koyu", "black" to "Siyah", "navy" to "Lacivert", "wine" to "Bordo", BLUR to "Bulanık", NONE to "Saydam")
    val BACKS = BOXES + (PAPER to "Defter")

    private fun argb(a: Int, r: Int, g: Int, b: Int) = (a shl 24) or (r shl 16) or (g shl 8) or b
    private fun rgb(r: Int, g: Int, b: Int) = argb(255, r, g, b)

    private val texts = mapOf(
        "white" to rgb(255, 255, 255), "yellow" to rgb(0xff, 0xe1, 0x4d), "cyan" to rgb(0x7f, 0xe7, 0xf2),
        "green" to rgb(0xa6, 0xec, 0x8f), "pink" to rgb(0xff, 0xae, 0xd0),
    )
    private val names = mapOf(
        "gold" to rgb(0xff, 0xd1, 0x66), "orange" to rgb(0xff, 0x9f, 0x43), "red" to rgb(0xff, 0x6b, 0x6b),
        "cyan" to rgb(0x5c, 0xd6, 0xf0), "green" to rgb(0x7d, 0xe0, 0x6e), "white" to rgb(255, 255, 255),
    )
    private val boxes = mapOf(
        "dark" to argb(178, 12, 14, 18), "black" to argb(220, 0, 0, 0), "navy" to argb(205, 18, 34, 82), "wine" to argb(205, 82, 18, 34),
        BLUR to argb(165, 20, 22, 28),
    )

    fun text(key: String?): Int = texts[key] ?: texts.getValue(TEXT)

    /**
     * The controller's buttons in the Turkish ("R3", "✕"): amber, sky blue next to yellow letters, and green ink on the
     * notebook paper (its letters are blue, the speaker red).
     */
    fun button(text: String?, paper: Boolean): Int = when {
        paper -> rgb(0x1e, 0x8c, 0x4e)
        text == "yellow" -> rgb(0x6f, 0xc8, 0xff)
        else -> rgb(0xff, 0xb2, 0x30)
    }
    fun name(key: String?): Int = names[key] ?: names.getValue(NAME)
    /** Nothing for [NONE]: the Turkish stands on the game with an edge round its letters. */
    fun box(key: String?): Int? = if (key == NONE) null else boxes[key] ?: boxes.getValue(BOX)

    fun isText(key: String?) = key in texts
    fun isName(key: String?) = key in names
    fun isBox(key: String?) = key in boxes || key == NONE

    /** The "Arka plan" row's choice: the notebook paper, or the colour of the box. */
    fun back(style: String, box: String): String = if (style == PAPER) PAPER else if (isBox(box)) box else BOX
}
