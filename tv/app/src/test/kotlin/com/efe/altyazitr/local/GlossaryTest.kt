package com.efe.altyazitr.local

import com.efe.altyazitr.GamePack
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class GlossaryTest {
    @Test fun packNamesAreKept() {
        val found = Glossary.of(GamePack(names = listOf("Aiden Pearce", "Marcus"))).find("Marcus met Aiden Pearce")
        assertEquals(listOf("Marcus", "Aiden Pearce"), found.map { it.english })
        assertTrue(found.all { it.turkish == it.english })
    }

    @Test fun packTermIsUsed() {
        val glossary = Glossary.of(GamePack(terms = mapOf("fixer" to "tetikçi")))
        assertEquals("tetikçi", glossary.turkish("fixer"))
        assertEquals("tetikçi", glossary.turkish("Fixer"))
    }

    @Test fun aTermIsFoundOnlyAsAWholeWord() {
        val glossary = Glossary.of(GamePack(terms = mapOf("fixer" to "tetikçi")))
        assertEquals(emptyList<String>(), glossary.find("The prefixers are here").map { it.english })
    }
}
