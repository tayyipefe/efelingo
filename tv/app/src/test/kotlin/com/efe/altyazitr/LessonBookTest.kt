package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File
import kotlin.random.Random

/** The lesson book: the game's lines and their words, kept on the phone to learn English from. */
class LessonBookTest {
    private var time = 1_000_000L
    private fun book(file: File? = null) = LessonBook(file) { time }

    @Test fun theCardsAreTheWordsWithAMeaningAndALineToShowThem() {
        val book = book()
        book.record("The ship is leaving without us.", "Gemi bizsiz gidiyor.")
        book.define("ship", "Gemi")
        book.define("leaving", "leaving")
        val card = book.cards().single()
        assertEquals(LessonBook.Card("ship", "gemi", "The ship is leaving without us.", "Gemi bizsiz gidiyor."), card)
    }

    @Test fun theWordsWithAMeaningAreCounted() {
        val book = book()
        book.record("The ship is leaving without us.", "Gemi bizsiz gidiyor.")
        assertEquals(0, book.known())
        book.define("ship", "Gemi")
        book.define("leaving", "leaving")
        assertEquals(1, book.known())
    }

    @Test fun aLineIsKeptWithoutItsSpeaker() {
        val book = book()
        assertTrue(book.record("CAL - I have a bad feeling about this.", "CAL: İçimde kötü bir his var."))
        val line = book.lines().single()
        assertEquals("I have a bad feeling about this.", line.english)
        assertEquals("İçimde kötü bir his var.", line.turkish)
    }

    @Test fun theSameLineTwiceIsKeptOnce() {
        val book = book()
        assertTrue(book.record("Stay close to me.", "Yanımdan ayrılma."))
        assertFalse(book.record("stay close to me", "Yanımdan ayrılma"))
        assertEquals(1, book.lines().size)
        assertEquals(1, book.frequent(5).first { it.first == "close" }.second)
    }

    @Test fun aNewerTurkishOfTheSameLineTakesThePlaceOfTheOldOne() {
        val book = book()
        assertTrue(book.record("Stay close to the ship.", "Gemiye yakın."))
        assertTrue(book.record("Stay close to the ship.", "Gemiye yakın dur."))
        assertEquals(listOf("Gemiye yakın dur."), book.lines().map { it.turkish })
        assertEquals(1, book.frequent(5).first { it.first == "ship" }.second)
    }

    @Test fun aLineThatGrewTakesThePlaceOfItsStart() {
        val book = book()
        assertTrue(book.record("Stay close to the", "Yakın dur"))
        time += 2_000
        assertTrue(book.record("Stay close to the ship.", "Gemiye yakın dur."))
        assertEquals(listOf("Stay close to the ship." to "Gemiye yakın dur."), book.lines().map { it.english to it.turkish })
        assertEquals(1, book.frequent(5).first { it.first == "close" }.second)
        assertEquals(1, book.frequent(5).first { it.first == "ship" }.second)
        assertFalse(book.record("Stay close to the", "Yakın dur"))     // the start read once more is not kept again
    }

    @Test fun anotherLineWithTheSameStartMuchLaterIsKeptOnItsOwn() {
        val book = book()
        book.record("Stay close to the", "Yakın dur")
        time += 5 * 60_000
        book.record("Stay close to the ship.", "Gemiye yakın dur.")
        assertEquals(2, book.lines().size)
    }

    @Test fun aLineWithoutWordsToLearnOrWithoutTurkishIsNotKept() {
        val book = book()
        assertFalse(book.record("", ""))
        assertFalse(book.record("Oh, okay, yes.", "Ah, tamam, evet."))
        assertFalse(book.record("Stay close to me.", ""))
        assertTrue(book.lines().isEmpty())
    }

    @Test fun littleWordsAndNamesAreNotWordsToLearn() =
        assertEquals(listOf("stay", "close", "trust"), LessonBook.keys("Stay close to me, Merrin. I don't trust Kaz."))

    @Test fun aShoutedLineStillHasWords() =
        assertEquals(listOf("stay", "close"), LessonBook.keys("STAY CLOSE TO ME!"))

    @Test fun aCurlyApostropheIsAnApostrophe() =
        assertEquals(listOf("leaving"), LessonBook.keys("We’re leaving."))

    @Test fun everyWordOfTheLineIsShownInOrder() {
        val words = LessonBook.tokens("Stay close, Merrin.")
        assertEquals(listOf("Stay", "close", "Merrin"), words.map { it.text })
        assertEquals(listOf("stay", "close", null), words.map { it.key })
    }

    @Test fun newWordsLeaveOutTheMostCommonOnes() =
        assertEquals(listOf("feeling"), LessonBook.fresh("I have a bad feeling about this."))

    @Test fun theOldestLinesGoWhenTheBookIsFull() {
        val book = book()
        repeat(LessonBook.MOST_LINES + 5) { book.record("Remember number word$it carefully.", "Sayı $it") }
        assertEquals(LessonBook.MOST_LINES, book.lines().size)
        assertEquals("Remember number word5 carefully.", book.lines().first().english)
    }

    @Test fun theBookStaysOnThePhoneBetweenRuns() {
        val file = File.createTempFile("lessons", ".json").apply { delete(); deleteOnExit() }
        book(file).apply {
            record("Stay close to me.", "Yanımdan ayrılma.")
            define("close", "Yakın.")
            answer("close", right = true)
        }
        val again = book(file)
        assertEquals("Stay close to me.", again.lines().single().english)
        assertEquals("yakın", again.meaning("close"))
        assertEquals(1, again.box("close"))
    }

    @Test fun aWordTheTranslatorKeepsAsItIsHasNoMeaning() {
        val book = book()
        book.record("Open the airlock.", "Hava kilidini aç.")
        book.define("airlock", "Airlock")
        assertNull(book.meaning("airlock"))
        assertFalse("airlock" in book.undefined(10))
    }

    @Test fun wordsWithoutMeaningComeMostSeenFirst() {
        val book = book()
        book.record("Stay close.", "Yakın dur.")
        book.record("Come close.", "Yaklaş.")
        assertEquals("close", book.undefined(10).first())
        book.define("close", "yakın")
        assertFalse("close" in book.undefined(10))
    }

    @Test fun onlyWordsNotYetAskedOfTheTranslatorAreMissing() {
        val book = book()
        book.record("Stay close to the ship.", "Gemiye yakın dur.")
        book.define("ship", "gemi")
        book.define("stay", "Stay")
        assertEquals(listOf("close"), book.missing(listOf("stay", "close", "ship", "elsewhere")))
    }

    @Test fun aRightAnswerWaitsLongerEachTimeAndAWrongOneComesBackNow() {
        val book = book()
        book.record("Stay close.", "Yakın dur.")
        book.answer("close", right = true)
        assertEquals(1, book.box("close"))
        assertEquals(time + LessonBook.WAITS[1], book.due("close"))
        book.answer("close", right = true)
        assertEquals(2, book.box("close"))
        assertEquals(time + LessonBook.WAITS[2], book.due("close"))
        book.answer("close", right = false)
        assertEquals(0, book.box("close"))
        assertEquals(time, book.due("close"))
    }

    private fun fiveWords() = book().apply {
        record("Stay close to the ship.", "Gemiye yakın dur.")
        record("Trust the force.", "Güce güven.")
        record("Find the hidden tomb.", "Gizli mezarı bul.")
        listOf("stay" to "kal", "close" to "yakın", "ship" to "gemi", "trust" to "güven", "force" to "güç", "find" to "bul",
            "hidden" to "gizli", "tomb" to "mezar").forEach { (w, m) -> define(w, m) }
    }

    @Test fun theQuizAsksAWordWithThreeOtherMeanings() {
        val book = fiveWords()
        val quiz = book.quiz(Random(7))!!
        assertEquals(4, quiz.options.size)
        assertEquals(4, quiz.options.toSet().size)
        assertEquals(book.meaning(quiz.word), quiz.options[quiz.answer])
        assertTrue(quiz.word in LessonBook.keys(quiz.line.english))
    }

    @Test fun noQuizWithFewerThanFourMeanings() {
        val book = book()
        book.record("Trust the force.", "Güce güven.")
        book.define("trust", "güven")
        book.define("force", "güç")
        assertNull(book.quiz(Random(1)))
    }

    @Test fun aWordAnsweredWrongIsAskedFirst() {
        val book = fiveWords()
        listOf("stay", "close", "ship", "force", "find", "hidden", "tomb").forEach { book.answer(it, right = true) }
        book.answer("trust", right = false)
        assertEquals("trust", book.quiz(Random(3))!!.word)
    }

    @Test fun theWordJustAskedIsNotAskedAgainAtOnce() {
        val book = fiveWords()
        book.answer("trust", right = false)
        assertTrue(book.quiz(Random(3), avoid = setOf("trust"))!!.word != "trust")
    }

    @Test fun amongNewWordsTheMostSeenIsAskedFirst() {
        val book = fiveWords()
        book.record("Get to the ship now.", "Hemen gemiye git.")
        assertEquals("ship", book.quiz(Random(5))!!.word)
    }

    @Test fun theTallyCountsLinesWordsAndLearnedWords() {
        val book = fiveWords()
        repeat(3) { book.answer("ship", right = true) }
        assertEquals(LessonBook.Tally(lines = 3, words = 8, learned = 1), book.tally())
    }

    @Test fun anAnswerTellsWhenTheWordIsJustLearned() {
        val book = fiveWords()
        assertFalse(book.answer("ship", right = true))
        assertFalse(book.answer("ship", right = true))
        assertTrue(book.answer("ship", right = true))
        assertFalse(book.answer("ship", right = true))
        assertFalse(book.answer("tomb", right = false))
    }

    @Test fun matchingTakesFiveWordsWithDifferentMeaningsTheWeakOnesFirst() {
        val book = fiveWords()
        listOf("stay", "close", "ship", "force", "find", "hidden", "tomb").forEach { book.answer(it, right = true) }
        book.answer("trust", right = false)
        val pairs = book.pairs(Random(4))!!
        assertEquals(5, pairs.size)
        assertEquals(5, pairs.map { it.second }.toSet().size)
        assertTrue("trust" to "güven" in pairs)
        pairs.forEach { (word, meaning) -> assertEquals(book.meaning(word), meaning) }
    }

    @Test fun noMatchingWithFewerThanFourMeanings() {
        val book = book()
        book.record("Trust the force.", "Güce güven.")
        book.define("trust", "güven")
        book.define("force", "güç")
        assertNull(book.pairs(Random(1)))
    }

    @Test fun theNewWordsOfTheWeekAreTheOnesFirstHeardSinceThen() {
        val book = book()
        book.record("Stay close to the ship.", "Gemiye yakın dur.")
        val since = time + 1
        time += 5_000
        book.record("Trust the ship.", "Gemiye güven.")
        assertEquals(1, book.newWords(since))       // trust; ship was heard before
        assertEquals(4, book.newWords(0))
    }

    @Test fun clearingEmptiesTheBookAndItsFile() {
        val file = File.createTempFile("lessons", ".json").apply { delete(); deleteOnExit() }
        val book = book(file)
        book.record("Stay close to me.", "Yanımdan ayrılma.")
        book.clear()
        assertTrue(book.lines().isEmpty())
        assertFalse(file.exists())
        assertNotNull(book.tally())
        assertEquals(0, book(file).tally().lines)
    }
}
