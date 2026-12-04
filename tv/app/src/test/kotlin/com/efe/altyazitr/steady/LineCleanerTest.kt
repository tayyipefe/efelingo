// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
package com.efe.altyazitr.steady

import com.efe.altyazitr.Box
import com.efe.altyazitr.Line
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** CouchSubs' StabilizerTest cases for reading noise, button prompts and action labels, in front of TalkTracker. */
class LineCleanerTest {
    private val box = Box(0.3f, 0.85f, 0.4f, 0.04f)
    private fun clean(text: String) = LineCleaner.clean(listOf(Line(text, box))).map { it.text }

    @Test fun garbledWordsAreRemoved() {
        assertEquals("Across the deep waters, Pbo went, hoping a boat would carry him home.",
            OcrNoise.clean("Across the deep waters, Pbo ou$3e went, hoping a boat would carry him home."))
        assertEquals("Across the deep waters O went, Hoping a boat.", OcrNoise.clean("Across the deep waters2aljd O went, Hoping a boat."))
        assertEquals("He left, at dawn.", OcrNoise.clean("He left 3e, at dawn."))
        assertEquals(listOf("He left, at dawn."), clean("He left 3e, at dawn."))
    }

    @Test fun usualTokensAreKept() {
        for (line in listOf(
            "Turn on the PS5 now.", "Hold R2-D2 still.", "It costs $500.", "Meet me at 3:00pm.", "The 2nd gate is 100m away.",
            "Run at 60fps, 4K.", "Score x2!", "Year 1984.", "I can't — wait…", "\"Kratos!\" she said.", "Mk2 rifle, 9.5kg.",
            "L1 + R1 Spartan Rage",
        )) assertEquals(line, OcrNoise.clean(line))
    }

    @Test fun strayPunctuationAndBoxEdgesAreRemoved() {
        val cases = mapOf(
            "?! Where do you think you're going?" to "Where do you think you're going?",
            "Where do you think you're going ?!" to "Where do you think you're going?!",
            "Get in the car, Enzo. ?!" to "Get in the car, Enzo.",
            "Wait, ?! Don Salieri wants you." to "Wait, Don Salieri wants you.",
            ". Get in the car." to "Get in the car.",
            "| Get in the car, Enzo." to "Get in the car, Enzo.",
            "Get in the car, Enzo. |" to "Get in the car, Enzo.",
            "Leave it. l" to "Leave it.",
        )
        for ((line, expected) in cases) assertEquals(line, expected, OcrNoise.clean(line))
    }

    @Test fun misreadPronounBecomesI() {
        val cases = mapOf(
            "l don't know, Don Salieri." to "I don't know, Don Salieri.",
            "| don't know." to "I don't know.",
            "l'm telling you, l saw him." to "I'm telling you, I saw him.",
            "|'ll be right back." to "I'll be right back.",
            "You and l've been here before." to "You and I've been here before.",
        )
        for ((line, expected) in cases) assertEquals(line, expected, OcrNoise.clean(line))
    }

    @Test fun realPunctuationIsKept() {
        for (line in listOf(
            "What?! The door opened by itself!", "- Where? - Home.", "Wait... what?", "I... I don't know.", "\"Run!\" he said.",
            "So, you're Enzo?", "... and then he left.", "Wait ... what?", "I said no!", "Leave it, I said.", "Press L to aim.",
        )) assertEquals(line, OcrNoise.clean(line))
    }

    @Test fun readingDropsLinesThatWereOnlyNoise() {
        val lines = listOf(Line("We go now.", box), Line("ou$3e 2aljd", Box(0.3f, 0.9f, 0.4f, 0.04f)))
        assertEquals(listOf("We go now."), LineCleaner.clean(lines).map { it.text })
    }

    @Test fun boxIsKept() {
        val place = Box(0.4f, 0.8f, 0.2f, 0.07f)
        assertEquals(listOf(Line("I don't know.", place)), LineCleaner.clean(listOf(Line("l don't know.", place))))
    }

    @Test fun buttonPromptsAreNotSubtitles() {
        assertTrue(ButtonPrompts.isPrompt("R2 Swing"))
        assertTrue(ButtonPrompts.isPrompt("△ Pick up"))
        assertTrue(ButtonPrompts.isPrompt("Press ✕ to jump"))
        assertFalse(ButtonPrompts.isPrompt("We go now, boy."))
        // GTA 6: the button's picture was not read, or became letters and marks
        for (line in listOf(
            "Press to threaten the teller", "Press  to open the map", "Use to select your binoculars",
            "Hold to open your loadout", "Press @ to open the map", "Press D to greet Joey",
            "Hold I LI to open your loadout", "Press RE to go back to your weapons and equipment",
            "Press (9 0 to stop focusing", "Release 2 and R2 to breathe out", "Hold + to look at Joey",
            "Press [RB] to take cover", "Use ⓁⓇ to steer the boat", "Hold △ to enter", "Press © to call Lucia",
            "PRESS to VAULT over obstacles", "Press to heal.", "Release Li To Use", "Use i to follow Dutch",
            "0 0 00 0 Press • to open the index",
        )) assertTrue(line, ButtonPrompts.isPrompt(line))
        for (line in listOf(
            "Press the button, Jason!", "Hold on to something.", "HOLD ON TO IT", "Use it to open the door.",
            "Hold up, Floyd. I'm coming down there.", "Use a rope to climb down.", "Hold to your course, men.",
            "Jason: Press to the left", "Use me to get inside.", "\"Press to the wall,\" he said", "Hold to it",
            "Hold on, Momma Bear!", "Press on, we're almost there.",
        )) assertFalse(line, ButtonPrompts.isPrompt(line))
        assertTrue(clean("Press ✕ to jump").isEmpty())
        assertTrue(clean("Press @ to open the map").isEmpty())
        assertEquals(listOf("We go now, boy."), clean("We go now, boy."))
    }

    /** Lies of P: the ✕/○ button read as "(8)", "X'", "x)" is a prompt; speech stays. */
    @Test fun glyphReadAsDigitIsAPrompt() {
        for (line in listOf("(8) Investigate", "(8 Investigate", "X' Investigate", "i x) Investigate", "Back Next (A)",
            "0 Language Settings R Scroll", "0 Disagree Language Settings R Scroll", "(X) Rest")) {
            assertTrue(line, ButtonPrompts.isPrompt(line))
        }
        for (line in listOf("1 can do that.", "0, we should leave now.", "I Understand", "A little help", "(8) Investigate this place, now.",
            "Geppetto: (8) Investigate", "together we advance (4)", "8 men came to the hotel", "X marks the spot on the map",
            "(Sighs) Okay", "- Hey there")) {
            assertFalse(line, ButtonPrompts.isPrompt(line))
        }
    }

    /** GTA 6: an interaction or equipment label read on its own is no subtitle; short speech stays. */
    @Test fun actionLabelsAreNotSubtitles() {
        val alone = Box(0.4f, 0.8f, 0.2f, 0.07f)
        for (label in listOf("TAKE AMMO PACK (0/3)", "SIT", "FRESHEN UP", "• ADD TO TRUNK", "> REMOVE FROM TRUNK",
            "D STASH", "A TURN ON", "BEAST", "BENCH PRESS")) {
            assertTrue(label, ButtonPrompts.isActionLabel(label))
            assertEquals(label, emptyList<Line>(), LineCleaner.clean(listOf(Line(label, alone))))
        }
        for (speech in listOf("Yes.", "Okay.", "Why?", "OKAY.", "WHAT?", "Talk to Andy", "はい",
            "EXCLUSIVE: LEONIDA'S TOP SPOTS FOR A DECENT CATCH")) {
            assertFalse(speech, ButtonPrompts.isActionLabel(speech))
        }
        // Efelingo reads English only, so a line without Latin letters ("はい") is not checked here
        for (speech in listOf("Yes.", "Okay.", "Why?", "OKAY.", "WHAT?", "Talk to Andy", "EXCLUSIVE: LEONIDA'S TOP SPOTS FOR A DECENT CATCH")) {
            assertEquals(speech, listOf(speech), LineCleaner.clean(listOf(Line(speech, alone))).map { it.text })
        }
        val wrapped = listOf(Line("I TOLD YOU", Box(0.42f, 0.7f, 0.16f, 0.07f)), Line("NOT TO GO THERE.", Box(0.4f, 0.78f, 0.2f, 0.07f)))
        assertEquals(listOf("I TOLD YOU", "NOT TO GO THERE."), LineCleaner.clean(wrapped).map { it.text })
    }
}
