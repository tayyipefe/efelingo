package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import com.efe.altyazitr.steady.LineCleaner
import org.junit.Test

class TalkTrackerTest {
    private val box = Box(0.3f, 0.85f, 0.4f, 0.04f)
    private fun read(text: String) = if (text.isEmpty()) emptyList() else listOf(Line(text, box))

    @Test fun aTextIsTakenWhenItStandsStill() {
        val tracker = TalkTracker()
        assertTrue(tracker.feed(read("We have to find"), 0.0).isEmpty())
        assertTrue("it still grows", tracker.feed(read("We have to find the map before"), 0.2).isEmpty())
        val said = tracker.feed(read("We have to find the map before"), 0.4)
        assertEquals("We have to find the map before", said.single().english)
        assertEquals(0.0, said.single().bornAt, 1e-6)
    }

    @Test fun aSlowDeviceTakesAWholeSentenceAtTheFirstLook() {
        val tracker = TalkTracker()
        val said = tracker.feed(read("We have to find the map."), 0.0, slow = true)
        assertEquals("We have to find the map.", said.single().english)
        assertTrue("only once", tracker.feed(read("We have to find the map."), 1.2, slow = true).isEmpty())
        val open = TalkTracker()
        assertTrue("it may still grow", open.feed(read("We have to find the"), 0.0, slow = true).isEmpty())
    }

    @Test fun itIsTakenOnlyOnce() {
        val tracker = TalkTracker()
        tracker.feed(read("We have to find the map."), 0.0)
        assertEquals(1, tracker.feed(read("We have to find the map."), 0.2).size)
        assertTrue(tracker.feed(read("We have to find the mep."), 0.4).isEmpty())
    }

    @Test fun oneMissedReadingIsForgiven() {
        val tracker = TalkTracker()
        tracker.feed(read("We have to find the map."), 0.0)
        val talk = tracker.feed(read("We have to find the map."), 0.2).single()
        tracker.feed(read(""), 0.4)
        assertNull(talk.goneAt)
        tracker.feed(read(""), 0.6)
        assertEquals(0.4, talk.goneAt!!, 1e-6)
    }

    @Test fun aNewTextEndsTheOldOne() {
        val tracker = TalkTracker()
        tracker.feed(read("We have to find the map."), 0.0)
        val old = tracker.feed(read("We have to find the map."), 0.2).single()
        tracker.feed(read("They are close behind us now."), 1.0)
        val new = tracker.feed(read("They are close behind us now."), 1.2).single()
        assertEquals(1.0, old.goneAt!!, 1e-6)
        assertEquals(1.0, new.bornAt, 1e-6)
    }

    @Test fun aTextThatGrewIsTheSameTalkWithMoreWords() {
        val tracker = TalkTracker()
        tracker.feed(read("We have to find the map,"), 0.0)
        val talk = tracker.feed(read("We have to find the map,"), 0.2).single()
        tracker.feed(read("We have to find the map, before they do."), 0.6)
        val again = tracker.feed(read("We have to find the map, before they do."), 0.8).single()
        assertTrue(talk === again)
        assertEquals("We have to find the map, before they do.", again.english)
        assertEquals(2, again.version)
    }

    @Test fun theSameSentenceLaterIsANewTalk() {
        val tracker = TalkTracker()
        repeat(2) { tracker.feed(read("Follow me, quickly!"), 0.2 * it) }
        repeat(3) { tracker.feed(read(""), 1.0 + 0.2 * it) }
        tracker.feed(read("Follow me, quickly!"), 5.0)
        assertEquals(1, tracker.feed(read("Follow me, quickly!"), 5.2).size)
    }

    @Test fun ourOwnTurkishIsNotReadBack() {
        val tracker = TalkTracker()
        tracker.own = "Gizli haritayi onlardan once bulmaliyiz."
        repeat(3) { assertTrue(tracker.feed(read("Gizli haritayi onlardan once bulmaliyiz."), 0.2 * it).isEmpty()) }
    }

    @Test fun ourOwnTurkishOfAMomentAgoIsNotReadBackEither() {
        val tracker = TalkTracker()
        tracker.own = "Gizli haritayi onlardan once bulmaliyiz."
        tracker.own = "Beni takip et!"
        tracker.own = ""
        repeat(3) { assertTrue(tracker.feed(read("Gizli haritayi onlardan once bulmaliyiz."), 0.2 * it).isEmpty()) }
    }

    @Test fun finishedSentenceGoesOutOnFirstLook() =
        assertEquals(1, TalkTracker().feed(read("We need to move."), 0.0, slow = true).size)

    @Test fun unfinishedLineWaitsForSecondLook() {
        val t = TalkTracker()
        // four words: three without an end mark are a label for isTalk
        assertEquals(0, t.feed(read("We need to move"), 0.0, slow = true).size)
        assertEquals(1, t.feed(read("We need to move"), 0.1, slow = true).size)
    }

    @Test fun meaningChangingRereadIsANewTalk() {
        val t = TalkTracker(); t.feed(read("I can do it."), 0.0, slow = true)
        assertEquals("I can't do it.", t.feed(read("I can't do it."), 0.1, slow = true).single().english)
    }

    @Test fun spellingNoiseIsNotANewTalk() {
        val t = TalkTracker(); t.feed(read("I can't do it."), 0.0, slow = true)
        assertTrue(t.feed(read("I cant do it."), 0.1, slow = true).isEmpty())
    }

    @Test fun theOldTalkEndsWhenTheMeaningChanged() {
        val t = TalkTracker()
        val old = t.feed(read("I can do it."), 0.0, slow = true).single()
        t.feed(read("I can't do it."), 0.1, slow = true)
        assertEquals(0.1, old.goneAt!!, 1e-6)
    }

    /** An end mark that the reading loses and finds again does not make a talk each time. */
    @Test fun flickeringMarkDoesNotSpam() {
        val t = TalkTracker()
        var said = 0
        repeat(12) { said += t.feed(read(if (it % 2 == 0) "You did it all by yourself!" else "You did it all by yourself"), 0.1 * it, slow = true).size }
        assertEquals(1, said)
    }

    @Test fun twoSpeakersWithOverlappingWordsAreBothTranslated() {
        val cases = listOf(
            "Where are you going?" to "Where are you going, boy?",
            "Where are you going, boy?" to "Where are you going?",
            "We need to leave this place before the sun goes down." to "We need to leave this place before the sun goes down, boy.",
        )
        for ((first, second) in cases) {
            val t = TalkTracker()
            val said = mutableListOf<String>()
            listOf(first, first, second, second).forEachIndexed { i, text ->
                t.feed(LineCleaner.clean(read(text)), 0.1 * i, slow = true).forEach { said += it.english }
            }
            assertEquals(listOf(first, second), said)
        }
    }

    @Test fun flickeringHudDoesNotSpam() {
        val t = TalkTracker()
        val sent = (0 until 20).sumOf { t.feed(LineCleaner.clean(read(if (it % 2 == 0) "24 / 120" else "")), 0.1 * it, slow = true).size }
        assertEquals(0, sent)
        val prompt = TalkTracker()
        val prompts = (0 until 20).sumOf { prompt.feed(LineCleaner.clean(read(if (it % 2 == 0) "Press ✕ to open the map" else "")), 0.1 * it, slow = true).size }
        assertEquals(0, prompts)
    }
}
