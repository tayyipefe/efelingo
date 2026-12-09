package com.efe.altyazitr.local

import org.junit.Assert.assertEquals
import org.junit.Test

class TurkishSuffixTest {
    @Test fun suffixFollowsTheName() {
        assertEquals("Aiden'e", TurkishSuffix.attach("Aiden", "a"))
        assertEquals("Marcus'u", TurkishSuffix.attach("Marcus", "ı"))
        assertEquals("Chicago'da", TurkishSuffix.attach("Chicago", "da"))
    }

    @Test fun aVowelEndGetsItsBufferLetter() {
        assertEquals("Freya'ya", TurkishSuffix.attach("Freya", "ya"))
    }

    @Test fun aCommonNounIsJoinedAndSoftened() {
        assertEquals("kılıcı", TurkishSuffix.attach("kılıç", "ı"))
    }
}
