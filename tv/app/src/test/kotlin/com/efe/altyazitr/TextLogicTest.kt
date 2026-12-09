package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class TextLogicTest {
    private val low = Box(0.3f, 0.85f, 0.4f, 0.04f)

    @Test fun speakersOfBothKindsAreFound() {
        assertEquals("CAL" to "I need help!", splitSpeaker("CAL - I need help!"))
        assertEquals("Gandalf" to "Show him the map.", splitSpeaker("Gandalf: Show him the map."))
        assertEquals("the reading may lose the spaces", "CAL" to "I have a bad feeling.", splitSpeaker("CAL-I have a bad feeling."))
        assertEquals("CAL" to "Ihave a bad feeling.", splitSpeaker("CAL-Ihave a bad feeling."))
        assertEquals("GREEZ" to "You know what they say.", splitSpeaker("GREEZ- You know what they say."))
        assertNull("a machine, not a speaker", splitSpeaker("AT-ST walkers are coming.").first)
        assertNull("X-Wing pilots are brave.", splitSpeaker("X-Wing pilots are brave.").first)
        assertNull(splitSpeaker("We should go.").first)
    }

    @Test fun talksAreToldFromMenus() {
        assertTrue(isTalk("We have to find the map", low))
        assertTrue(isTalk("CAL - Run!", low))
        assertTrue(isTalk("Nice try.", low))
        assertFalse("capitals are labels", isTalk("SKILL POINT ACQUIRED", low))
        assertFalse("at the top", isTalk("We have to find the map", Box(0.3f, 0.2f, 0.4f, 0.04f)))
        assertFalse("at the side", isTalk("We have to find the map", Box(0.0f, 0.85f, 0.2f, 0.04f)))
        assertFalse("a label", isTalk("Photo Mode", low))
    }

    @Test fun readingsOfOneTextAreAlike() {
        assertTrue(similarity("I have a bad feeling", "I have a bed feeling") > 0.9f)
        assertTrue(similarity("I have a bad feeling", "They are behind us now") < 0.7f)
        assertEquals(1f, similarity("", ""), 0f)
    }

    @Test fun squeezeKeepsPlainLetters() {
        assertEquals("dontgo2", squeeze("Don’t  GO, 2!"))
        assertEquals("cafe", squeeze("Café"))
    }

    @Test fun rowsAreJoinedInReadingOrder() {
        val lines = listOf(
            Line("feeling about this.", Box(0.35f, 0.90f, 0.3f, 0.04f)),
            Line("have a bad", Box(0.52f, 0.852f, 0.15f, 0.04f)),
            Line("CAL - I", Box(0.35f, 0.85f, 0.15f, 0.04f)))
        assertEquals(listOf("CAL - I have a bad feeling about this."), joinTalks(lines).map { it.text })
    }

    @Test fun twoSpeakersAreTwoParts() {
        val lines = listOf(
            Line("CAL - We have to go now.", Box(0.35f, 0.85f, 0.3f, 0.04f)),
            Line("BODE - They are close behind us.", Box(0.35f, 0.90f, 0.3f, 0.04f)))
        assertEquals(2, joinTalks(lines).size)
    }

    @Test fun menusAmongTheLinesAreLeftOut() {
        val lines = listOf(
            Line("I have a bad feeling about this.", Box(0.3f, 0.86f, 0.4f, 0.04f)),
            Line("Show on Holomap", Box(0.02f, 0.92f, 0.15f, 0.03f)),
            Line("CLOSE", Box(0.9f, 0.92f, 0.06f, 0.03f)))
        assertEquals(listOf("I have a bad feeling about this."), joinTalks(lines).map { it.text })
    }

    @Test fun aMenuUnderTheMiddleIsNoTalk() {
        val lines = listOf(
            Line("Continue", Box(0.42f, 0.66f, 0.16f, 0.04f)),
            Line("New Game", Box(0.42f, 0.71f, 0.16f, 0.04f)),
            Line("Load Game", Box(0.42f, 0.76f, 0.16f, 0.04f)),
            Line("Quit to Desktop", Box(0.42f, 0.81f, 0.16f, 0.04f)))
        assertEquals(emptyList<String>(), joinTalks(lines).map { it.text })
    }

    @Test fun twoShortRowsThatAreSaidStayOneTalk() {
        val lines = listOf(
            Line("Where are you?", Box(0.42f, 0.85f, 0.16f, 0.04f)),
            Line("Over here!", Box(0.44f, 0.90f, 0.12f, 0.04f)))
        assertEquals(listOf("Where are you? Over here!"), joinTalks(lines).map { it.text })
    }

    @Test fun aShortSecondRowBelongsToTheTalk() {
        val lines = listOf(
            Line("You know what they say: you can never have", Box(0.3f, 0.85f, 0.4f, 0.04f)),
            Line("too many", Box(0.45f, 0.895f, 0.1f, 0.04f)))
        assertEquals(listOf("You know what they say: you can never have too many"), joinTalks(lines).map { it.text })
    }

    @Test fun turkishIsNotReadAsEnglish() {
        assertTrue(looksTurkish("Gizli haritayı bulmalıyız."))
        assertFalse(looksTurkish("We should find the hidden map."))
    }

    @Test fun aPictureThatBarelyChangedIsNotReadAgain() {
        val watch = ChangeWatch()
        val dark = FloatArray(1024) { 20f }
        assertTrue(watch.changed(dark))
        assertFalse(watch.changed(dark.copyOf().also { it[5] = 24f }))
        assertTrue("one new word is enough", watch.changed(dark.copyOf().also { it[5] = 60f }))
    }

    @Test fun afterTheNotebookTheSamePictureIsReadOnceMore() {
        val watch = ChangeWatch()
        val scene = FloatArray(1024) { 20f }
        watch.changed(scene)
        watch.forget()
        assertTrue(watch.changed(scene))
    }

    @Test fun aNegationOrAFinalMarkChangesTheMeaning() {
        assertTrue(meaningChanged("I can do it.", "I can't do it."))
        assertTrue(meaningChanged("I can do it.", "I can not do it."))
        assertTrue(meaningChanged("We go now.", "We never go now."))
        assertTrue(meaningChanged("No, we stay here.", "We stay here."))
        assertTrue(meaningChanged("You did it all by yourself.", "You did it all by yourself?"))
        assertTrue(meaningChanged("Wait!", "Wait."))
    }

    @Test fun spellingNoiseDoesNotChangeTheMeaning() {
        assertFalse(meaningChanged("I can't do it.", "I cant do it."))
        assertFalse(meaningChanged("I can’t do it.", "I can't do it."))
        assertFalse(meaningChanged("We have to find the map.", "We have to find the mep."))
        assertFalse(meaningChanged("Follow me, quickly!", "Follow me, quickly!\""))
        assertFalse(meaningChanged("We have to go", "We have to go."))
    }
}
