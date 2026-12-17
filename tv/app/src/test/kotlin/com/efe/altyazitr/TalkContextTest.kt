// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** The cases of test_talk_context.py on the computer. */
class TalkContextTest {
    @Test fun onlyTheNewestLinesAreKept() {
        val context = TalkContext()
        for (n in 0 until TalkContext.MOST_LINES + 3) context.add("This is line number $n.")
        assertEquals((3 until TalkContext.MOST_LINES + 3).map { "This is line number $it." }, context.lines())
    }

    @Test fun aLineSaidAgainIsKeptOnce() {
        val context = TalkContext()
        context.add("We need to find the boat."); context.add("Where is it?"); context.add("We need to  find the boat!")
        assertEquals(listOf("Where is it?", "We need to  find the boat!"), context.lines())
    }

    @Test fun aLineThatGrewReplacesItsBeginning() {
        val context = TalkContext()
        context.add("We need to"); context.add("We need to find the boat.")
        assertEquals(listOf("We need to find the boat."), context.lines())
    }

    @Test fun theLineBeingTranslatedIsNotItsOwnContext() {
        val context = TalkContext()
        context.add("Where is it?"); context.add("We need to find the boat.")
        assertEquals(listOf("Where is it?"), context.lines(listOf("We need to find the boat.")))
    }

    @Test fun noiseAndSingleWordsAreNotContext() {
        val context = TalkContext()
        for (noise in listOf("", "  ", "OK", "[X]", "~~ ## ~~", "12/40", "R1 L2")) context.add(noise)
        assertEquals(emptyList<String>(), context.lines())
    }

    @Test fun theContextHasASizeLimit() {
        val context = TalkContext()
        repeat(TalkContext.MOST_LINES) { context.add("Line $it " + "word ".repeat(80)) }
        assertTrue(context.lines().sumOf { it.length } <= TalkContext.MOST_CHARS)
        assertTrue(context.lines().isNotEmpty())
    }

    @Test fun aNewGameStartsWithoutContext() {
        val context = TalkContext()
        context.add("We need to find the boat.")
        context.clear()
        assertEquals(emptyList<String>(), context.lines())
    }

    @Test fun theQuestionNamesTheContextAndTheTextsApart() {
        val question = TalkContext.question("[\"Where is it?\"]", listOf("We need to find the boat."))
        assertTrue(question.endsWith("Çevrilecek liste:\n[\"Where is it?\"]"))
        assertTrue("- We need to find the boat." in question && "çevirme" in question)
        assertEquals("[\"Where is it?\"]", TalkContext.question("[\"Where is it?\"]", emptyList()))
    }

    @Test fun theTranslatorGivesTheContextToTheEngine() {
        val heard = ArrayList<List<String>>()
        val gemini = object : Engine {
            override val name = "Gemini"
            override fun translate(texts: List<String>) = texts.map { "Nerede?" }
            override fun translate(texts: List<String>, context: List<String>): List<String?> {
                heard.add(context); return translate(texts)
            }
        }
        Translator(GamePack(), TextCache(null), listOf(gemini)).translate("Where is it?", listOf("We need to find the boat."))
        assertEquals(listOf(listOf("We need to find the boat.")), heard)
    }
}
