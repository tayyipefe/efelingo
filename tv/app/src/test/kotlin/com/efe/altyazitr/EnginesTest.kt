package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Test

class EnginesTest {
    @Test fun phoneChoiceUsesNoGeminiEvenWithKey() {
        assertEquals(listOf("phone"), engineOrder("phone", laptopSet = true, geminiKeySet = true))
        assertEquals(listOf("gemini", "phone"), engineOrder("gemini", laptopSet = false, geminiKeySet = true))
        assertEquals(listOf("phone"), engineOrder("gemini", laptopSet = false, geminiKeySet = false))
        assertEquals(listOf("laptop", "phone"), engineOrder("laptop", laptopSet = true, geminiKeySet = false))
    }

    @Test fun aLaptopThatIsNotThereLeavesThePhone() {
        assertEquals(listOf("phone"), engineOrder("laptop", laptopSet = false, geminiKeySet = true))
    }

    @Test fun thePhoneBehindAnotherChoiceIsNotKept() {
        val gemini = object : Engine {
            override val name = "Gemini"
            override fun translate(texts: List<String>): List<String?> = throw java.io.IOException("no connection")
        }
        val phone = object : Engine {
            override val name = "Telefon"
            override fun translate(texts: List<String>) = texts.map { "Gitmeliyiz." }
        }
        val cache = TextCache(null)
        assertEquals("Gitmeliyiz.", Translator(GamePack(), cache, listOf(gemini, unkept(phone))).translate("We have to go.")!!.text)
        assertNull(cache.get("We have to go."))
    }

    @Test fun thePhoneKeepsItsAnswersApart() {
        assertNotEquals(cacheName("phone"), cacheName("gemini"))
        assertEquals(cacheName("gemini"), cacheName("laptop"))
        assertEquals("cache.jsonl", cacheName("laptop"))
    }
}
