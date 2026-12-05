package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Test

/** The words learned from the games go to Anki as a text file it reads by itself. */
class AnkiFileTest {
    @Test fun theFileTellsAnkiHowToReadIt() {
        val lines = AnkiFile.write(listOf(LessonBook.Card("leaving", "ayrılmak", "The ship is leaving without us.", "Gemi bizsiz gidiyor."))).lines()
        assertEquals(listOf("#separator:tab", "#html:true", "#deck:Efelingo", "#tags:efelingo"), lines.take(4))
        assertEquals("leaving\tayrılmak<br><i>The ship is leaving without us.</i><br>Gemi bizsiz gidiyor.", lines[4])
    }

    @Test fun marksAndTabsInTheTextsDoNotBreakTheFile() {
        val line = AnkiFile.write(listOf(LessonBook.Card("a<b", "x\ty", "Tom & Jerry\nrun", ""))).lines()[4]
        assertEquals("a&lt;b\tx y<br><i>Tom &amp; Jerry run</i>", line)
    }

    @Test fun aWordWithoutAnExampleHasOnlyItsMeaning() =
        assertEquals("ship\tgemi", AnkiFile.write(listOf(LessonBook.Card("ship", "gemi", "", ""))).lines()[4])
}
