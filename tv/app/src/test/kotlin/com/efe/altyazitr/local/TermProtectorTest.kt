package com.efe.altyazitr.local

import com.efe.altyazitr.GamePack
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Test

class TermProtectorTest {
    private val glossary = Glossary.of(GamePack(names = listOf("Aiden Pearce", "Marcus")))

    @Test fun protectedTermComesBack() {
        val hidden = TermProtector.protect("Aiden Pearce is here", glossary)
        assertFalse("Aiden" in hidden.text)
        val placeholder = hidden.slots.single().placeholder
        assertEquals("Aiden Pearce burada", TermProtector.restore("$placeholder burada", hidden.slots))
    }

    @Test fun lostPlaceholderGivesNull() {
        val hidden = TermProtector.protect("Aiden Pearce is here", glossary)
        assertNull(TermProtector.restore("O burada", hidden.slots))
    }

    @Test fun theSuffixIsMadeAgainForTheRealName() {
        val hidden = TermProtector.protect("Talk to Aiden Pearce.", glossary)
        val placeholder = hidden.slots.single().placeholder
        assertEquals("Aiden Pearce'yle konuş.", TermProtector.restore("${placeholder}'la konuş.", hidden.slots))
    }

    @Test fun aPlaceholderAlreadyInTheTextIsNotUsed() {
        val first = TermProtector.placeholders.first()
        val hidden = TermProtector.protect("$first met Marcus", glossary)
        assertEquals(TermProtector.placeholders[1], hidden.slots.single().placeholder)
    }
}
