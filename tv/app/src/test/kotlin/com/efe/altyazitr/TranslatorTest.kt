package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class TranslatorTest {
    private class Fake(override val name: String, val answer: String?) : Engine {
        var asked = 0
        override fun translate(texts: List<String>): List<String?> {
            asked++
            if (answer == "!") throw java.io.IOException("no connection")
            return texts.map { answer }
        }
    }

    private val pack = GamePack.parse("""{"lines":[["Nice try.","İyi denemeydi."]]}""")

    @Test fun theBestEngineThatAnswersIsTaken() {
        val laptop = Fake("Laptop", "!"); val device = Fake("Cihaz", "Gitmeliyiz.")
        val t = Translator(GamePack(), TextCache(null), listOf(laptop, device))
        assertEquals(Answer("Gitmeliyiz.", "Cihaz"), t.translate("We have to go."))
    }

    @Test fun anEngineThatFailedRestsForAWhile() {
        val laptop = Fake("Laptop", "!"); val device = Fake("Cihaz", "Gitmeliyiz.")
        var now = 0.0
        val t = Translator(GamePack(), TextCache(null), listOf(laptop, device)) { now }
        t.translate("We have to go."); t.translate("We have to stay.")
        assertEquals(1, laptop.asked)
        now = 60.0
        t.translate("We have to run.")
        assertEquals(2, laptop.asked)
    }

    @Test fun thePackAndTheCacheNeedNoEngine() {
        val device = Fake("Gemini", "Gitmeliyiz.")
        val t = Translator(pack, TextCache(null), listOf(device))
        assertEquals("İyi denemeydi.", t.translate("Nice try.")!!.text)
        t.translate("We have to go."); t.translate("We have to go!")
        assertEquals(1, device.asked)
    }

    @Test fun theRoughDeviceAnswerIsNotKeptForever() {
        val device = Fake("Cihaz", "Gitmeliyiz.")
        val cache = TextCache(null)
        Translator(GamePack(), cache, listOf(device)).translate("We have to go.")
        val laptop = Fake("Laptop", "Gitmemiz gerek.")
        assertEquals("Gitmemiz gerek.", Translator(GamePack(), cache, listOf(laptop, device)).translate("We have to go.")!!.text)
    }

    @Test fun theSpeakerIsNotTranslated() {
        val seen = mutableListOf<String>()
        val engine = object : Engine {
            override val name = "Cihaz"
            override fun translate(texts: List<String>) = texts.map { seen += it; "Yardım et!" }
        }
        val t = Translator(GamePack(), TextCache(null), listOf(engine))
        assertEquals("CAL: Yardım et!", t.translate("CAL - Help me!")!!.text)
        assertEquals(listOf("Help me!"), seen)
    }

    @Test fun anAnswerThatIsStillEnglishIsNone() {
        val t = Translator(GamePack(), TextCache(null), listOf(Fake("Cihaz", "We have to go.")))
        assertNull(t.translate("We have to go."))
    }
}
