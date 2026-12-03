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
}
