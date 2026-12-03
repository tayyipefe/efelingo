package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class ConversationTest {
    private fun talk(english: String, born: Double, gone: Double? = null) =
        Talk(english, Box(0.3f, 0.85f, 0.4f, 0.04f), born).also { it.goneAt = gone }

    @Test fun theTurkishStaysAsLongAsTheEnglish() {
        val c = Conversation()
        val one = talk("We have to go.", 0.0)
        c.add(one)
        assertNull(c.show(0.5))
        c.answer(one, "Gitmeliyiz.", 1)
        assertEquals(one, c.show(1.0))
        assertEquals(one, c.show(9.0))
        one.goneAt = 9.0
        assertEquals("the same time as the English", one, c.show(9.9))
        assertNull(c.show(10.5))
    }

    @Test fun lateTurkishGetsTheSameTime() {
        val c = Conversation()
        val one = talk("We have to go.", 0.0, gone = 3.0)
        c.add(one)
        c.answer(one, "Gitmeliyiz.", 1)
        assertEquals(one, c.show(3.5))
        assertEquals("it was there for three seconds", one, c.show(6.0))
        assertNull(c.show(6.9))
    }

    @Test fun aTurkishThatComesFarTooLateIsLeftOut() {
        val c = Conversation()
        val one = talk("We have to go.", 0.0, gone = 2.0)
        val two = talk("They are here.", 11.0)
        c.add(one); c.add(two)
        c.answer(one, "Gitmeliyiz.", 1)
        c.answer(two, "Buradalar.", 1)
        assertEquals("nine seconds after its English it would only be in the way", two, c.show(11.5))
    }

    @Test fun whenTheGameIsAheadReadingTimeIsEnough() {
        val c = Conversation()
        val one = talk("We have to go.", 0.0, gone = 6.0)
        val two = talk("They are here.", 6.0)
        c.add(one); c.add(two)
        c.answer(one, "Gitmeliyiz.", 1)
        c.answer(two, "Buradalar.", 1)
        assertEquals(one, c.show(5.8))
        assertEquals(one, c.show(7.0))
        assertEquals("it was late, so it does not stay six seconds more", two, c.show(8.2))
    }

    @Test fun nothingThatWasSaidIsLost() {
        val c = Conversation()
        val one = talk("Wait.", 0.0, gone = 0.5)
        val two = talk("They are here.", 0.6)
        c.add(one); c.add(two)
        c.answer(two, "Buradalar.", 1)
        c.answer(one, "Bekle.", 1)
        assertEquals(one, c.show(1.0))
        assertEquals("at least a second", one, c.show(1.9))
        assertEquals(two, c.show(2.1))
    }

    @Test fun aTalkWithoutAnAnswerDoesNotBlockForever() {
        val c = Conversation()
        val one = talk("Wait.", 0.0, gone = 0.5)
        val two = talk("They are here.", 0.6)
        c.add(one); c.add(two)
        c.answer(two, "Buradalar.", 1)
        assertNull(c.show(1.0))
        assertEquals(two, c.show(6.2))
    }

    @Test fun anAnswerToAnOlderReadingIsKeptUntilTheNewOneComes() {
        val c = Conversation()
        val one = talk("We have to go,", 0.0)
        c.add(one)
        c.answer(one, "Gitmeliyiz,", 1)
        one.english = "We have to go, now."; one.version = 2
        assertEquals("Gitmeliyiz,", c.show(1.0)!!.turkish)
        c.answer(one, "Hemen gitmeliyiz.", 2)
        c.answer(one, "eski", 1)
        assertEquals("Hemen gitmeliyiz.", c.show(1.2)!!.turkish)
    }
}
