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

    @Test fun theButtonsInFrontAreNotSentToBeTranslated() {
        val seen = mutableListOf<String>()
        val engine = object : Engine {
            override val name = "Gemini"
            override fun translate(texts: List<String>) = texts.map { seen += it; "Meditasyon yap" }
        }
        val t = Translator(GamePack(), TextCache(null), listOf(engine))
        assertEquals("R3 Meditasyon yap", t.translate("R3 Meditate")!!.text)
        assertEquals(listOf("Meditate"), seen)
    }

    @Test fun aButtonInsideTheTextComesBackAsTheGameWritesIt() {
        val t = Translator(GamePack(), TextCache(null), listOf(Fake("Gemini", "Nişan almak için r2'yi basılı tut")))
        assertEquals("Nişan almak için R2'yi basılı tut", t.translate("Hold R2 to aim")!!.text)
    }

    @Test fun onlyButtonsAreNotTranslated() {
        val engine = Fake("Gemini", "Bir şey")
        assertNull(Translator(GamePack(), TextCache(null), listOf(engine)).translate("L1 + R1"))
        assertEquals(0, engine.asked)
    }

    @Test fun theMemoryKeepsTheWordsWithoutTheirButton() {
        val cache = TextCache(null)
        Translator(GamePack(), cache, listOf(Fake("Gemini", "Meditasyon yap"))).translate("R3 Meditate")
        val gone = Fake("Gemini", "!")
        assertEquals(Answer("L3 Meditasyon yap", "Bellek"), Translator(GamePack(), cache, listOf(gone)).translate("L3 Meditate"))
    }

    @Test fun anAnswerThatIsStillEnglishIsNone() {
        val t = Translator(GamePack(), TextCache(null), listOf(Fake("Cihaz", "We have to go.")))
        assertNull(t.translate("We have to go."))
    }

    @Test fun aNoteOfTheModelIsNeitherShownNorKept() {
        val gemini = Fake("Gemini", "Üzgünüm, bu metni çeviremem.")
        val cache = TextCache(null)
        val t = Translator(GamePack(), cache, listOf(gemini))
        assertNull(t.translate("We have to go."))
        assertNull(cache.get("We have to go."))
    }

    @Test fun aNoteInEnglishOrALabelIsNoTranslationEither() {
        for (note in listOf("I cannot translate this.", "Çeviri: Gitmeliyiz.", "As an AI language model I can't."))
            assertEquals(false, differs(note, "We have to go."))
        assertEquals(true, differs("Gitmeliyiz.", "We have to go."))
    }
}
