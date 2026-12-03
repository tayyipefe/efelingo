package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class PacksTest {
    private val pack = GamePack.parse("""{"game":"Oyun","names":["Cal","Bode"],"terms":{"holomap":"holo harita"},
        "lines":[["We should find the hidden map.","Gizli haritayı bulmalıyız."],["Nice try.","İyi denemeydi."]]}""")

    @Test fun exactAndBadlyReadLinesAreFound() {
        assertEquals("Gizli haritayı bulmalıyız.", pack.find("We should find the hidden map."))
        assertEquals("Gizli haritayı bulmalıyız.", pack.find("We shou1d find the hiddon map"))
        assertNull(pack.find("We should leave this place."))
        assertNull("short texts must fit well", pack.find("Nice boy."))
    }

    @Test fun theSpeakerIsKept() {
        assertEquals("CAL: İyi denemeydi.", pack.find("CAL - Nice try."))
    }

    @Test fun namesReadBadlyAreRepaired() {
        assertEquals("Cal: Run now!", pack.fixSpeaker("CAI - Run now!"))
        assertEquals("ZED - Run now!", pack.fixSpeaker("ZED - Run now!"))
    }

    @Test fun morePacksCanBeLaidOnTop() {
        val more = pack.plus(GamePack.parse("""{"game":"Oyun","lines":[["Behind you!","Arkanda!"]]}"""))
        assertEquals("Arkanda!", more.find("Behind you!"))
        assertEquals("İyi denemeydi.", more.find("Nice try."))
    }

    private val patched = PatchTexts(mapOf(
        fingerprint("I have a bad feeling about this.") to "İçimde kötü bir his var.",
        fingerprint("Open the door") to "Kapıyı aç"))

    @Test fun aFingerprintIsTheOneUnrealKeeps() {
        // the same numbers as on the PC (CRC-32 of UTF-32)
        assertEquals(2371923753L, fingerprint("Open the door"))
        assertEquals(3057983141L, fingerprint("Kapıyı aç"))
    }

    @Test fun aPatchAnswersWithTheGamesOwnTurkish() {
        val pack = GamePack("Jedi", listOf("Cal"), patch = patched)
        assertEquals("Cal: İçimde kötü bir his var.", pack.find("Cal: I have a bad feeling about this."))
        assertEquals("Kapıyı aç", pack.find("Open the door"))
        assertNull(pack.find("Close the door"))
    }

    @Test fun smallReadingMistakesDoNotMatter() {
        assertEquals("İçimde kötü bir his var.", patched.find("Ihave a bad feeling about this."))
        assertEquals("İçimde kötü bir his var.", patched.find("l have a bad feeling about this."))
        assertEquals("İçimde kötü bir his var.", patched.find("I have a bad feeling about this"))
        assertEquals("KAPIYI AÇ", patched.find("OPEN THE DOOR"))
        assertNull(patched.find("I have a good feeling about this."))
    }

    @Test fun patchesAreKeptAsLines() {
        val text = "12\tBir\\nİki\n4294967295\tÜç\nbozuk\n"
        assertEquals(mapOf(12L to "Bir\nİki", 4294967295L to "Üç"), PatchTexts.parse(text))
    }
}
