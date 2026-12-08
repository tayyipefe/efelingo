// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.ZoneOffset

/** The evening reminder: when it rings and what it says. */
class ReminderTest {
    private val hour = 3_600_000L
    private val day = 24 * hour
    private val midnight = 20_000 * day

    @Test fun itRingsAtEightThisEveningOrTomorrowWhenThatHasPassed() {
        assertEquals(midnight + 20 * hour, Reminder.nextAt(midnight + 10 * hour, ZoneOffset.UTC))
        assertEquals(midnight + day + 20 * hour, Reminder.nextAt(midnight + 21 * hour, ZoneOffset.UTC))
    }

    @Test fun nothingIsSaidWhenTodaysGoalIsMet() =
        assertNull(Reminder.text(Progress.Today(right = 10, goal = 10, streak = 3, best = 3, freezes = 0, xp = 100)))

    @Test fun aStreakToKeepIsNamed() {
        val text = Reminder.text(Progress.Today(right = 2, goal = 10, streak = 3, best = 5, freezes = 0, xp = 20))!!
        assertTrue(text, "3 günlük" in text)
        assertTrue(text, "8 kelime" in text)
    }

    @Test fun theReminderIsOfferedOnceWhenItIsOff() {
        assertTrue(Reminder.offer(on = false, asked = false))
        assertTrue(!Reminder.offer(on = false, asked = true))
        assertTrue(!Reminder.offer(on = true, asked = false))
    }

    @Test fun withoutAStreakItInvitesToStartOne() {
        val text = Reminder.text(Progress.Today(right = 0, goal = 5, streak = 0, best = 0, freezes = 0, xp = 0))!!
        assertTrue(text, "5 kelime" in text)
    }
}
