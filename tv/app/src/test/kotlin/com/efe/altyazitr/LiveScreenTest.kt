package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** Her şeyi çevir: the whole PS5 picture is translated again and again, without a press. */
class LiveScreenTest {
    private val menu = Patch("Devam et", Box(0.1f, 0.2f, 0.2f, 0.05f), 0)
    private val other = Patch("Seçenekler", Box(0.1f, 0.3f, 0.2f, 0.05f), 0)

    @Test fun aNewReadingWaitsForItsTime() {
        val live = LiveScreen()
        assertTrue(live.ready(0.0))
        live.read(0.0, 300)
        assertFalse(live.ready(1.0))
        assertTrue(live.ready(LiveScreen.EVERY))
    }

    @Test fun newTextsGoOutAtOnce() {
        val live = LiveScreen()
        assertTrue(live.send(0.0, listOf(menu)))
        assertTrue(live.send(0.5, listOf(menu, other)))
    }

    @Test fun theSameTextsGoOutAgainOnlyToStayOnTheTelevision() {
        val live = LiveScreen()
        live.send(0.0, listOf(menu))
        assertFalse(live.send(1.0, listOf(menu)))
        assertTrue(live.send(LiveScreen.KEEP + 0.1, listOf(menu)))
        assertTrue(LiveScreen.HOLD > LiveScreen.KEEP + LiveScreen.EVERY)
    }

    @Test fun textsThatWentAwayAreTakenAwayOnce() {
        val live = LiveScreen()
        assertFalse(live.send(0.0, emptyList()))
        live.send(1.0, listOf(menu))
        assertTrue(live.send(2.0, emptyList()))
        assertFalse(live.send(10.0, emptyList()))
    }

    @Test fun theSubtitlesAreLeftToTheirOwnTurkish() {
        val talk = Line("CAL - Stay close to me.", Box(0.2f, 0.8f, 0.6f, 0.05f))
        val found = listOf(Line("Continue", Box(0.1f, 0.2f, 0.2f, 0.05f)), Line("CAL - Stay close to me.", Box(0.21f, 0.8f, 0.58f, 0.05f)))
        assertEquals(listOf("Continue"), LiveScreen().texts(found, listOf(talk)).map { it.text })
    }

    @Test fun theMenuInTheSubtitlesPlaceIsTranslatedToo() {
        // a main menu low on the screen is read with the subtitles, but nobody says it
        val items = listOf(
            Line("Continue", Box(0.42f, 0.66f, 0.16f, 0.04f)),
            Line("New Game", Box(0.42f, 0.74f, 0.16f, 0.04f)),
            Line("Options", Box(0.42f, 0.82f, 0.16f, 0.04f)),
            Line("R3 Meditate", Box(0.05f, 0.9f, 0.12f, 0.03f)),
        )
        assertEquals(listOf("Continue", "New Game", "Options", "R3 Meditate"), LiveScreen().texts(items, items).map { it.text })
    }

    @Test fun shortAndTurkishTextsAreLeftOut() {
        val found = listOf(
            Line("OK", Box(0.1f, 0.1f, 0.05f, 0.04f)),
            Line("Yanımdan ayrılma şimdi", Box(0.1f, 0.3f, 0.3f, 0.04f)),
            Line("Load game", Box(0.1f, 0.5f, 0.2f, 0.04f)),
        )
        assertEquals(listOf("Load game"), LiveScreen().texts(found, emptyList()).map { it.text })
    }

    @Test fun aScreenFullOfTextsIsCut() {
        val found = (0 until 100).map { Line("Item number $it", Box(0.05f + (it % 2) * 0.5f, it / 100f, 0.3f, 0.008f)) }
        assertTrue(LiveScreen().texts(found, emptyList()).size <= Patches.MOST)
    }

    @Test fun aPhoneThatCannotKeepUpIsNoticed() {
        val quick = LiveScreen().apply { repeat(3) { read(it * 2.0, 400) } }
        assertFalse(quick.slow)
        val slow = LiveScreen().apply { read(0.0, 400); read(2.0, 2600); read(4.0, 2800); read(6.0, 2700) }
        assertTrue(slow.slow)
        assertFalse(LiveScreen().apply { read(0.0, 5000) }.slow)
    }
}
