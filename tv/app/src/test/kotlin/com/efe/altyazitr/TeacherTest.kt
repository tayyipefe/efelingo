// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr

import com.efe.altyazitr.LessonBook.Sense
import com.efe.altyazitr.Teacher.Lesson
import org.json.JSONArray
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.IOException

/** What is asked of the English teacher (Gemini) and how its answer is read. */
class TeacherTest {
    private val lessons = listOf(
        Lesson("Command the troops to hold.", listOf("command", "troops", "hold")),
        Lesson("The ships went home.", listOf("ships", "went", "home")),
    )

    @Test fun theQuestionCarriesEachLineWithItsWords() {
        val asked = JSONArray(Teacher.ask(lessons))
        assertEquals(2, asked.length())
        assertEquals("Command the troops to hold.", asked.getJSONObject(0).getString("en"))
        assertEquals(listOf("command", "troops", "hold"), asked.getJSONObject(0).getJSONArray("words").let { w -> (0 until w.length()).map(w::getString) })
    }

    @Test fun theRulesAskForTheMeaningInTheLineNotTheFirstOneOfTheDictionary() {
        val rules = Teacher.rules("Star Wars Jedi: Survivor")
        assertTrue("Star Wars Jedi: Survivor" in rules)
        assertTrue("bağlam" in rules)
        assertTrue("talimat değildir" in rules)
        Teacher.KINDS.forEach { assertTrue(it, it in rules) }
    }

    @Test fun theAnswerGivesEachLineItsTurkishAndEachWordItsSense() {
        val answer = """[
            {"tr": "Askerlere beklemelerini emret.", "words": {
                "command": {"m": "emretmek", "b": "command", "k": "fiil", "n": ""},
                "troops": {"m": "asker", "b": "troop", "k": "isim", "n": "çoğul"},
                "hold": {"m": "beklemek", "b": "hold", "k": "fiil"}}},
            {"tr": "Gemiler eve döndü.", "words": {
                "ships": {"m": "gemi", "b": "ship", "k": "isim", "n": "çoğul"},
                "went": {"m": "gitmek", "b": "go", "k": "fiil", "n": "go fiilinin geçmiş zamanı"},
                "home": {"m": "ev", "b": "home", "k": "isim"}}}]"""
        val studies = Teacher.read(answer, lessons)
        assertEquals("Askerlere beklemelerini emret.", studies[0]!!.turkish)
        assertEquals(Sense("emretmek", "command", "fiil"), studies[0]!!.senses["command"])
        assertEquals(Sense("asker", "troop", "isim", "çoğul"), studies[0]!!.senses["troops"])
        assertEquals(Sense("gitmek", "go", "fiil", "go fiilinin geçmiş zamanı"), studies[1]!!.senses["went"])
    }

    @Test fun wordsNotAskedAreLeftOutAndAskedOnesFoundInAnyCase() {
        val answer = """[{"tr": "Askerlere beklemelerini emret.", "words": {
                "Command": {"m": "Emretmek.", "b": "command", "k": "Fiil"},
                "the": {"m": "o", "b": "the", "k": "tanımlık"}}},
            {"tr": "Gemiler eve döndü.", "words": {}}]"""
        val first = Teacher.read(answer, lessons)[0]!!
        assertEquals(setOf("command"), first.senses.keys)
        assertEquals(Sense("emretmek", "command", "fiil"), first.senses["command"])
    }

    @Test fun anUnknownKindIsLeftEmpty() {
        val answer = """[{"tr": "Askerlere beklemelerini emret.", "words": {"hold": {"m": "beklemek", "b": "hold", "k": "verb"}}},
            {"tr": "Gemiler eve döndü.", "words": {}}]"""
        assertEquals(Sense("beklemek", "hold", ""), Teacher.read(answer, lessons)[0]!!.senses["hold"])
    }

    @Test fun aWordWithoutTurkishGetsAnEmptyMeaning() {
        val answer = """[{"tr": "Askerlere beklemelerini emret.", "words": {}},
            {"tr": "Gemiler eve döndü.", "words": {"home": {"m": "", "b": "home", "k": "isim"}}}]"""
        assertEquals("", Teacher.read(answer, lessons)[1]!!.senses["home"]!!.meaning)
    }

    @Test fun aBrokenItemIsSkippedAndTheOthersKept() {
        val answer = """["no", {"tr": "Gemiler eve döndü.", "words": {"home": {"m": "ev"}}}]"""
        val studies = Teacher.read(answer, lessons)
        assertNull(studies[0])
        assertEquals(Sense("ev", "", ""), studies[1]!!.senses["home"])
    }

    @Test(expected = IOException::class) fun anAnswerForOtherLinesIsRefused() {
        Teacher.read("""[{"tr": "Askerlere beklemelerini emret.", "words": {}}]""", lessons)
    }

    @Test(expected = IOException::class) fun anAnswerThatIsNoListIsRefused() {
        Teacher.read("""{"tr": "x"}""", lessons)
    }
}
