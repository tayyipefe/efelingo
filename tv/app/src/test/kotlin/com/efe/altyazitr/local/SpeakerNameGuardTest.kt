// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
package com.efe.altyazitr.local

import com.efe.altyazitr.GamePack
import org.junit.Assert.assertEquals
import org.junit.Assert.assertSame
import org.junit.Test

/** Names learned from speaker labels are kept untranslated inside sentences. */
class SpeakerNameGuardTest {
    private class Machine(private val map: (String) -> String) : (String) -> String {
        val calls = mutableListOf<String>()
        override fun invoke(input: String): String = map(input).also { calls.add(input) }
    }

    @Test fun speakerNamesAreKeptOnlyWhenWrittenAsNames() {
        val names = SpeakerNameGuard()
        names.learn("OLD MAN")
        names.learn("Freya")
        assertEquals(setOf("Freya"), names.protected)
        names.learn("CAPTAIN PRICE")
        names.learn("Ghost")
        names.learn("RADIO")
        assertEquals(setOf("Freya", "Ghost", "Price"), names.protected)
        assertEquals(listOf("Ghost", "Price"), SpeakerNameGuard.occurring(names.protected, "Ghost, ghostly ghost. Price!", exact = true))
        assertEquals(emptyList<String>(), SpeakerNameGuard.occurring(listOf("Ghost"), "a ghostly ghost", exact = true))

        val base = Glossary.of(GamePack(names = listOf("Kratos")))
        val glossary = base.keepingNames(names.protected, "Price, get down! The price is high.")
        assertEquals(listOf("Price"), glossary.find("Price, get down! The price is high. Pricey.").map { it.english })
        // a name that is not in the line is not added; the glossary stays the same
        assertSame(base, base.keepingNames(names.protected, "Nothing here."))
    }

    @Test fun learnedSpeakerNameIsKeptInsideSentences() {
        val machine = Machine {
            when (it) {
                "Move." -> "Hareket et."
                "Zarmon, get down right now!" -> "Zarmon, hemen yere yat!"
                "The price is Pricey." -> "Fiyat pahalı."
                "Soldier, get down right now!" -> "Asker, hemen yere yat!"
                else -> "?"
            }
        }
        val engine = PhoneEngine(machine)
        engine.translate(listOf("PRICE: Move."))
        assertEquals(listOf("Price, hemen yere yat!"), engine.translate(listOf("Price, get down right now!")))
        assertEquals(listOf("Fiyat pahalı."), engine.translate(listOf("The price is Pricey.")))
        engine.translate(listOf("SOLDIER: Move."))
        assertEquals(listOf("Asker, hemen yere yat!"), engine.translate(listOf("Soldier, get down right now!")))
        assertEquals(listOf("Move.", "Zarmon, get down right now!", "The price is Pricey.",
            "The price is Pricey. *** Move.", "Move.", "Soldier, get down right now!"), machine.calls)

        // the translator splits the name off the line and gives only the sentence; the name is told on its own
        val separated = PhoneEngine(machine)
        separated.noteSpeaker("Price")
        assertEquals(listOf("Price, hemen yere yat!"), separated.translate(listOf("Price, get down right now!")))
    }
}
