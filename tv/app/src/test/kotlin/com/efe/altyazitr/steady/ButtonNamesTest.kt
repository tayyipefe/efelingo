// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr.steady

import org.junit.Assert.assertEquals
import org.junit.Test

class ButtonNamesTest {
    private fun split(text: String) = ButtonNames.split(text).let { it.lead to it.body }
    private fun marked(text: String) = ButtonNames.marks(text).map { text.substring(it) }

    @Test fun theButtonsBeforeTheWordsAreNotTranslated() {
        assertEquals("R3" to "Meditate", split("R3 Meditate"))
        assertEquals("L1 + R1" to "Spartan Rage", split("L1 + R1 Spartan Rage"))
        assertEquals("△" to "Pick up", split("△ Pick up"))
        assertEquals("✕" to "Investigate", split("✕ Investigate"))
    }

    @Test fun aCrumbOfTheButtonsPictureIsLeftOut() {
        assertEquals("R3" to "Meditate", split("tR3 Meditate"))
        assertEquals("L2" to "Aim", split("(L2) Aim"))
        assertEquals("□" to "Reload", split("[] Reload"))
    }

    @Test fun aTextWithoutButtonsInFrontStaysWhole() {
        assertEquals("" to "Press ✕ to jump", split("Press ✕ to jump"))
        assertEquals("" to "Rest at the bonfire", split("Rest at the bonfire"))
        assertEquals("" to "XP Boost", split("XP Boost"))
        assertEquals("" to "Row 3 is empty", split("Row 3 is empty"))
    }

    @Test fun onlyButtonsLeaveNothingToTranslate() {
        assertEquals("L1 + R1" to "", split("L1 + R1"))
        assertEquals("R2" to "", split("R2"))
    }

    @Test fun theTranslationGetsTheButtonsBackAsTheGamesWriteThem() {
        assertEquals("Nişan almak için R2'yi basılı tut", ButtonNames.keep("Hold R2 to aim", "Nişan almak için r2'yi basılı tut"))
        assertEquals("Meditasyon yap R3", ButtonNames.keep("Meditate R3", "Meditasyon yap tr3"))
        assertEquals("Zıplamak için ✕ tuşuna bas", ButtonNames.keep("Press ✕ to jump", "Zıplamak için ✕ tuşuna bas"))
        assertEquals("Daha fazla yakıt lazım", ButtonNames.keep("We need more fuel", "Daha fazla yakıt lazım"))
    }

    @Test fun theButtonsInATurkishTextAreFoundForTheirColour() {
        assertEquals(listOf("R3"), marked("R3 Meditasyon yap"))
        assertEquals(listOf("L1", "R1"), marked("L1 + R1 Spartalı Öfkesi"))
        assertEquals(listOf("✕"), marked("Zıplamak için ✕ tuşuna bas"))
        assertEquals(listOf("X"), marked("X'e basılı tut"))
        assertEquals(listOf("R2", "△"), marked("R2'yi basılı tut, sonra △"))
        assertEquals(emptyList<String>(), marked("Xbox kolu ve R12 tüfeği"))
        assertEquals(emptyList<String>(), marked("Daha fazla yakıt lazım"))
    }

    @Test fun aTextIsCutIntoPiecesOfWordsAndButtons() {
        assertEquals(
            listOf(ButtonNames.Piece("R3", true), ButtonNames.Piece(" Meditasyon yap", false)),
            ButtonNames.pieces("R3 Meditasyon yap"),
        )
        assertEquals(listOf(ButtonNames.Piece("Gidelim", false)), ButtonNames.pieces("Gidelim"))
        assertEquals(
            listOf(ButtonNames.Piece("Bas ", false), ButtonNames.Piece("✕", true)),
            ButtonNames.pieces("Bas ✕"),
        )
    }
}
