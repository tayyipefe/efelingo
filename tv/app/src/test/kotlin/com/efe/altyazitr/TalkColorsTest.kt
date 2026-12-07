package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** The colours of the Turkish over the game: its letters, the speaker's name and the box behind it. */
class TalkColorsTest {
    private fun argb(a: Int, r: Int, g: Int, b: Int) = (a shl 24) or (r shl 16) or (g shl 8) or b

    @Test fun theButtonsHaveAColourOfTheirOwn() {
        for ((key, _) in TalkColors.TEXTS) assertTrue(key, TalkColors.button(key, paper = false) != TalkColors.text(key))
        assertTrue(TalkColors.button(TalkColors.TEXT, paper = true) != argb(255, 0x1c, 0x3c, 0x9e))   // not the notebook's blue ink
    }

    @Test fun theUsualColoursStayAsTheyWere() {
        assertEquals(argb(255, 255, 255, 255), TalkColors.text(TalkColors.TEXT))
        assertEquals(argb(255, 0xff, 0xd1, 0x66), TalkColors.name(TalkColors.NAME))
        assertEquals(argb(178, 12, 14, 18), TalkColors.box(TalkColors.BOX))
    }

    @Test fun everyChoiceHasItsOwnSolidColour() {
        val texts = TalkColors.TEXTS.map { TalkColors.text(it.first) }
        val names = TalkColors.NAMES.map { TalkColors.name(it.first) }
        assertEquals(texts.size, texts.toSet().size)
        assertEquals(names.size, names.toSet().size)
        (texts + names).forEach { assertEquals(255, it ushr 24) }
    }

    @Test fun everyBoxButNoneIsSeeThroughALittle() {
        val boxes = TalkColors.BOXES.filter { it.first != TalkColors.NONE }.map { TalkColors.box(it.first)!! }
        assertEquals(boxes.size, boxes.toSet().size)
        boxes.forEach { assertTrue((it ushr 24) in 150..240) }
    }

    @Test fun noneLeavesTheLettersWithoutABox() = assertNull(TalkColors.box(TalkColors.NONE))

    /** Bulanık: the game behind the Turkish, blurred; a plain box when the picture behind is not known. */
    @Test fun blurIsABackgroundWithABoxForWhenThereIsNoPicture() {
        assertTrue(TalkColors.isBox(TalkColors.BLUR))
        assertTrue(TalkColors.BOXES.any { it.first == TalkColors.BLUR && it.second == "Bulanık" })
        assertTrue(TalkColors.box(TalkColors.BLUR) != null)
    }

    @Test fun anUnknownColourFallsBackToTheUsualOne() {
        assertEquals(TalkColors.text(TalkColors.TEXT), TalkColors.text("neon"))
        assertEquals(TalkColors.name(TalkColors.NAME), TalkColors.name(null))
        assertEquals(TalkColors.box(TalkColors.BOX), TalkColors.box("purple"))
    }

    @Test fun onlyKnownKeysAreTaken() {
        assertTrue(TalkColors.isText("yellow"))
        assertFalse(TalkColors.isText("neon"))
        assertTrue(TalkColors.isName("orange"))
        assertFalse(TalkColors.isName(""))
        assertTrue(TalkColors.isBox(TalkColors.NONE))
        assertFalse(TalkColors.isBox("paper"))
    }

    @Test fun theBackgroundRowJoinsTheBoxAndTheNotebookPaper() {
        assertEquals(TalkColors.PAPER, TalkColors.back("paper", "navy"))
        assertEquals("navy", TalkColors.back("soft", "navy"))
        assertEquals(TalkColors.BOX, TalkColors.back("soft", "neon"))
        assertEquals(TalkColors.BACKS.map { it.first }, TalkColors.BOXES.map { it.first } + TalkColors.PAPER)
    }

    @Test fun theLabelsAreShortAndTurkish() {
        for (list in listOf(TalkColors.TEXTS, TalkColors.NAMES, TalkColors.BACKS)) {
            assertEquals(list.size, list.map { it.second }.toSet().size)
            list.forEach { assertTrue(it.second, it.second.length in 3..9) }
        }
        assertEquals("Beyaz", TalkColors.TEXTS.first().second)
        assertEquals(TalkColors.TEXT, TalkColors.TEXTS.first().first)
        assertEquals(TalkColors.NAME, TalkColors.NAMES.first().first)
        assertEquals(TalkColors.BOX, TalkColors.BOXES.first().first)
    }
}
