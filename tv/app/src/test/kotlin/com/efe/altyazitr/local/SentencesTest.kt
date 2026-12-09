package com.efe.altyazitr.local

import org.junit.Assert.assertEquals
import org.junit.Test

class SentencesTest {
    @Test fun sentencesAreSplitAtTheirEnds() {
        assertEquals(listOf("We go now.", "Okay?"), Sentences.split("We go now. Okay?"))
    }

    @Test fun abbreviationsAndSmallLettersDoNotEndASentence() {
        assertEquals(listOf("Mr. Smith is here."), Sentences.split("Mr. Smith is here."))
        assertEquals(listOf("Wait... what is that?"), Sentences.split("Wait... what is that?"))
    }

    @Test fun allCapitalsBecomeSentenceCaseButNamesStayCapital() {
        assertEquals("We go now, Marcus.", Sentences.normalizeCase("WE GO NOW, MARCUS.", setOf("marcus")))
        assertEquals("We go now.", Sentences.normalizeCase("We go now."))
    }
}
