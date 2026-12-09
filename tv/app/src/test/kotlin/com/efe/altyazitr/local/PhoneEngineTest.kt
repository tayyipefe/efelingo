package com.efe.altyazitr.local

import com.efe.altyazitr.GamePack
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class PhoneEngineTest {
    /** Gives back what it was given with "[tr] " in front, and keeps every input. */
    private class Machine(private val answer: (String) -> String = { "[tr] $it" }) : (String) -> String {
        val inputs = mutableListOf<String>()
        override fun invoke(input: String): String { inputs += input; return answer(input) }
    }

    @Test fun theNameIsTelefonSoItsAnswersAreKept() {
        assertEquals("Telefon", PhoneEngine(Machine()).name)
        assertNotEquals(com.efe.altyazitr.ROUGH, PhoneEngine(Machine()).name)
    }

    @Test fun speakerNameIsNotTranslated() {
        val machine = Machine()
        val answer = PhoneEngine(machine).translate(listOf("MARCUS: We go now."))[0]!!
        assertTrue(answer, answer.startsWith("MARCUS: "))
        assertTrue(machine.inputs.none { "MARCUS" in it })
    }

    @Test fun shortSentenceGetsContext() {
        val machine = Machine()
        PhoneEngine(machine).translate(listOf("We go now. Okay."))
        assertTrue(machine.inputs.toString(), machine.inputs.any { "We go now." in it && "Okay." in it })
    }

    @Test fun keptNameIsNotGivenToTheMachine() {
        val machine = Machine()
        val glossary = Glossary.of(GamePack(names = listOf("Marcus")))
        val answer = PhoneEngine(machine, { glossary }).translate(listOf("Marcus, we have to leave the city now."))[0]!!
        assertTrue(machine.inputs.toString(), machine.inputs.none { "Marcus" in it })
        assertTrue(answer, "Marcus" in answer)
    }

    @Test fun allCapsLineGoesInSentenceCase() {
        val machine = Machine()
        PhoneEngine(machine).translate(listOf("WE GO NOW."))
        assertEquals(listOf("We go now."), machine.inputs)
    }

    @Test fun machineFailureGivesNull() {
        val engine = PhoneEngine(Machine { throw java.io.IOException("ML Kit timeout") })
        assertEquals(listOf<String?>(null, null), engine.translate(listOf("We go now.", "Run!")))
    }

    @Test fun aLostTermIsTranslatedAgainWithoutProtection() {
        val glossary = Glossary.of(GamePack(names = listOf("Marcus")))
        val machine = Machine { if ("Zarmon" in it) "Onu bul." else "Marcus'u bul." }
        val answer = PhoneEngine(machine, { glossary }).translate(listOf("Find Marcus before the police do."))
        assertEquals(listOf("Marcus'u bul."), answer)
    }

    @Test fun textsOfOneCallAreNotEachOthersContext() {
        val machine = Machine()
        val engine = PhoneEngine(machine)
        engine.translate(listOf("Options", "Map"))
        assertEquals(listOf("Options", "Map"), machine.inputs)
    }
}
