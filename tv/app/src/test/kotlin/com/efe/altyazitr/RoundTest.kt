// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class RoundTest {
    @Test fun aRoundIsFiveExercises() {
        val round = Round()
        repeat(4) { round.finish() }
        assertFalse(round.over)
        round.finish()
        assertTrue(round.over)
    }

    @Test fun theCounterShowsTheExerciseOnTheScreen() {
        val round = Round()
        assertEquals("1 / 5", round.shown(waiting = true))
        round.finish()
        assertEquals("1 / 5", round.shown(waiting = false))
        assertEquals("2 / 5", round.shown(waiting = true))
    }

    @Test fun theCounterNeverGoesPastTheEnd() {
        val round = Round()
        repeat(7) { round.finish() }
        assertEquals("5 / 5", round.shown(waiting = true))
        assertEquals(5, round.finished)
    }

    @Test fun rightAnswersAfterTheEndAreNotCounted() {
        val round = Round()
        round.rightAnswer()
        repeat(5) { round.finish() }
        round.rightAnswer()
        assertEquals("5 / 5 tamam. Bu turda 1 doğru.", round.summary())
    }

    @Test fun oneMoreRoundStartsFromTheFirst() {
        val round = Round()
        repeat(5) { round.finish(); round.rightAnswer() }
        round.again()
        assertFalse(round.over)
        assertEquals("1 / 5", round.shown(waiting = true))
        assertEquals(0, round.right)
    }
}
