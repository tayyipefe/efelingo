// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr

import com.efe.altyazitr.LessonBook.Sense
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File
import kotlin.random.Random

/** The teacher's answers in the lesson book: each word's meaning in its own line, and a checked Turkish. */
class LessonTeachTest {
    private var time = 1_000_000L
    private fun book(file: File? = null) = LessonBook(file) { time }
    private fun later() { time += 120_000 }

    @Test fun aTaughtLineGivesItsWordsTheirMeaningInIt() {
        val book = book()
        book.record("Command the troops to hold.", "Askerlere beklemesini komut.")
        assertTrue(book.teach("Command the troops to hold.", "Askerlere beklemelerini emret.",
            mapOf("command" to Sense("emretmek", "command", "fiil"), "troops" to Sense("asker", "troop", "isim", "çoğul"))))
        val line = book.lines().single()
        assertTrue(line.checked)
        assertEquals("Askerlere beklemelerini emret.", line.turkish)
        assertEquals("emretmek", book.meaningIn(line, "command"))
        assertEquals(Sense("asker", "troop", "isim", "çoğul"), book.sense(line, "troops"))
        assertEquals("emretmek", book.meaning("command"))
    }

    @Test fun theSameWordMeansWhatItsOwnLineSays() {
        val book = book()
        book.record("Command the troops to hold.", "Askerlere beklemelerini emret.")
        later()
        book.record("Get to the command center.", "Komuta merkezine git.")
        book.teach("Command the troops to hold.", "Askerlere beklemelerini emret.", mapOf("command" to Sense("emretmek", "command", "fiil")))
        book.teach("Get to the command center.", "Komuta merkezine git.", mapOf("command" to Sense("komuta", "command", "isim")))
        val (first, second) = book.lines()
        assertEquals("emretmek", book.meaningIn(first, "command"))
        assertEquals("komuta", book.meaningIn(second, "command"))
        assertEquals("emretmek", book.meaning("command"))          // the word's own meaning stays the first sure one
    }

    @Test fun thePhoneDoesNotOverwriteASureMeaning() {
        val book = book()
        book.record("Command the troops to hold.", "Askerlere beklemelerini emret.")
        book.teach("Command the troops to hold.", "Askerlere beklemelerini emret.", mapOf("command" to Sense("emretmek", "command", "fiil")))
        book.define("command", "Komut")
        assertEquals("emretmek", book.meaning("command"))
    }

    @Test fun theTeacherOverwritesAMeaningOfThePhone() {
        val book = book()
        book.record("Command the troops to hold.", "Askerlere beklemelerini emret.")
        book.define("command", "Komut")
        book.teach("Command the troops to hold.", "Askerlere beklemelerini emret.", mapOf("command" to Sense("emretmek", "command", "fiil")))
        assertEquals("emretmek", book.meaning("command"))
    }

    @Test fun anUntaughtWordOfATaughtLineKeepsThePhonesMeaning() {
        val book = book()
        book.record("Command the troops to hold.", "Askerlere beklemelerini emret.")
        book.define("troops", "Birlikler")
        book.teach("Command the troops to hold.", "Askerlere beklemelerini emret.", mapOf("command" to Sense("emretmek", "command", "fiil")))
        assertEquals("birlikler", book.meaningIn(book.lines().single(), "troops"))
    }

    @Test fun aLineTheBookDoesNotHaveIsNotTaught() {
        val book = book()
        book.record("Command the troops to hold.", "Askerlere beklemelerini emret.")
        assertFalse(book.teach("Something else entirely.", "Bambaşka bir şey.", emptyMap()))
        assertFalse(book.lines().single().checked)
    }

    @Test fun theTeachersTurkishStaysWhenTheLineComesAgain() {
        val book = book()
        book.record("Command the troops to hold.", "Askerlere beklemesini komut.")
        book.teach("Command the troops to hold.", "Askerlere beklemelerini emret.", emptyMap())
        later()
        assertFalse(book.record("Command the troops to hold.", "Asker beklesin."))
        assertEquals("Askerlere beklemelerini emret.", book.lines().single().turkish)
    }

    @Test fun anEmptyTurkishFromTheTeacherKeepsTheOldOne() {
        val book = book()
        book.record("Command the troops to hold.", "Askerlere beklemelerini emret.")
        book.teach("Command the troops to hold.", " ", mapOf("command" to Sense("emretmek", "command", "fiil")))
        assertEquals("Askerlere beklemelerini emret.", book.lines().single().turkish)
        assertTrue(book.lines().single().checked)
    }

    @Test fun theUncheckedLinesComeNewestFirst() {
        val book = book()
        book.record("Command the troops to hold.", "Askerlere beklemelerini emret.")
        later()
        book.record("Get to the command center.", "Komuta merkezine git.")
        later()
        book.record("Trust the force.", "Güce güven.")
        book.teach("Trust the force.", "Güce güven.", emptyMap())
        assertEquals(listOf("Get to the command center.", "Command the troops to hold."), book.unchecked(5).map { it.english })
        assertEquals(1, book.unchecked(1).size)
    }

    @Test fun theLinesOfWordsAreTheirLastUncheckedOnes() {
        val book = book()
        book.record("Command the troops to hold.", "Askerlere beklemelerini emret.")
        later()
        book.record("Get to the command center.", "Komuta merkezine git.")
        later()
        book.record("Trust the force.", "Güce güven.")
        assertEquals(listOf("Get to the command center.", "Trust the force."),
            book.linesOf(listOf("command", "center", "trust", "nothing")).map { it.english })
        book.teach("Get to the command center.", "Komuta merkezine git.", emptyMap())
        assertEquals(listOf("Command the troops to hold."), book.linesOf(listOf("command")).map { it.english })
    }

    @Test fun aLineIsFoundByItsEnglish() {
        val book = book()
        book.record("CAL - Command the troops to hold.", "Askerlere beklemelerini emret.")
        assertEquals("Command the troops to hold.", book.lineOf("Command the troops to hold!")?.english)
        assertNull(book.lineOf("Hold."))
    }

    @Test fun theQuizAsksTheMeaningTheWordHasInItsLine() {
        val book = book()
        book.record("Command the troops to hold.", "Askerlere beklemelerini emret.")
        later()
        book.record("Get to the command center.", "Komuta merkezine git.")
        later()
        book.record("Trust the force, pilot.", "Güce güven, pilot.")
        book.teach("Command the troops to hold.", "Askerlere beklemelerini emret.",
            mapOf("command" to Sense("emretmek", "command", "fiil"), "troops" to Sense("asker", "troop", "isim"),
                "hold" to Sense("beklemek", "hold", "fiil")))
        book.teach("Get to the command center.", "Komuta merkezine git.",
            mapOf("command" to Sense("komuta", "command", "isim"), "center" to Sense("merkez", "center", "isim")))
        book.teach("Trust the force, pilot.", "Güce güven, pilot.",
            mapOf("trust" to Sense("güvenmek", "trust", "fiil"), "force" to Sense("güç", "force", "isim"), "pilot" to Sense("pilot", "pilot", "isim")))
        val quiz = book.quiz(Random(2))!!
        assertEquals("command", quiz.word)                   // heard twice: the most seen new word
        assertEquals("Get to the command center.", quiz.line.english)
        assertEquals("komuta", quiz.options[quiz.answer])
        assertFalse("emretmek" in quiz.options)              // its other meaning would be right as well
    }

    @Test fun onceFourMeaningsAreSureOnlyThoseAreAsked() {
        val book = book()
        book.record("The engine of the old ship failed.", "Eski geminin motoru bozuldu.")
        book.define("engine", "Motor")
        book.define("old", "Eski")
        book.define("ship", "Gemi")
        book.define("failed", "Başarısız")
        later()
        book.record("Trust the force, pilot.", "Güce güven, pilot.")
        book.teach("Trust the force, pilot.", "Güce güven, pilot.",
            mapOf("trust" to Sense("güvenmek", "trust", "fiil"), "force" to Sense("güç", "force", "isim"), "pilot" to Sense("pilot", "pilot", "isim")))
        assertEquals("engine", book.quiz(Random(1))!!.word)       // three sure meanings are too few: every word is asked
        later()
        book.record("Hold the line.", "Hattı tut.")
        book.teach("Hold the line.", "Hattı tut.", mapOf("hold" to Sense("tutmak", "hold", "fiil"), "line" to Sense("hat", "line", "isim")))
        repeat(20) { seed ->
            val quiz = book.quiz(Random(seed))!!
            assertTrue(quiz.word in setOf("trust", "force", "pilot", "hold", "line"))
            assertFalse(quiz.options.any { it in setOf("motor", "eski", "gemi", "başarısız") })
        }
        book.pairs(Random(3))!!.forEach { (word, _) -> assertTrue(word in setOf("trust", "force", "pilot", "hold", "line")) }
    }

    @Test fun aCardTellsTheKindAndTheBaseOfItsWord() {
        val book = book()
        book.record("The ships went home.", "Gemiler eve gitti.")
        book.teach("The ships went home.", "Gemiler eve döndü.",
            mapOf("ships" to Sense("gemi", "ship", "isim", "çoğul"), "went" to Sense("gitmek", "go", "fiil", "go fiilinin geçmiş zamanı")))
        val cards = book.cards().associateBy { it.word }
        assertEquals(LessonBook.Card("went", "gitmek", "The ships went home.", "Gemiler eve döndü.", "go", "fiil"), cards["went"])
        assertEquals("gemi", cards["ships"]!!.meaning)
    }

    @Test fun whatTheTeacherSaidIsKept() {
        val file = File.createTempFile("lessons", ".json").apply { delete(); deleteOnExit() }
        val first = book(file)
        first.record("The ships went home.", "Gemiler eve gitti.")
        first.teach("The ships went home.", "Gemiler eve döndü.",
            mapOf("ships" to Sense("gemi", "ship", "isim", "çoğul"), "went" to Sense("gitmek", "go", "fiil", "go fiilinin geçmiş zamanı")))
        val again = book(file)
        val line = again.lines().single()
        assertTrue(line.checked)
        assertEquals("Gemiler eve döndü.", line.turkish)
        assertEquals(Sense("gitmek", "go", "fiil", "go fiilinin geçmiş zamanı"), again.sense(line, "went"))
        again.define("went", "Gitti")
        assertEquals("gitmek", again.meaning("went"))            // still sure after loading
    }

    @Test fun aBookWithoutTheTeacherLoadsAsBefore() {
        val file = File.createTempFile("lessons", ".json").apply { delete(); deleteOnExit() }
        file.writeText("""{"lines":[{"e":"Trust the force.","t":"Güce güven.","g":"","at":5}],"words":{"trust":{"n":1,"b":0,"d":0,"a":0,"m":"güven"}}}""")
        val book = book(file)
        assertFalse(book.lines().single().checked)
        assertEquals("güven", book.meaning("trust"))
        book.define("trust", "Güvenmek")
        assertEquals("güvenmek", book.meaning("trust"))
    }
    @Test fun theWordsWithoutASureMeaningAreUnsure() {
        val book = book()
        book.record("Command the troops to hold.", "Askerlere beklemelerini emret.")
        book.define("troops", "Birlikler")
        book.teach("Command the troops to hold.", "Askerlere beklemelerini emret.", mapOf("command" to Sense("emretmek", "command", "fiil")))
        assertEquals(listOf("troops", "hold"), book.unsure(listOf("command", "troops", "hold", "nothing")))
    }
}
