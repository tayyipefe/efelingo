// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File
import java.time.ZoneOffset

/** The daily streak, the daily goal, points and the week, kept on the phone like the lesson book. */
class ProgressTest {
    private val day = 86_400_000L
    private var time = 20_000 * day + 10 * 3_600_000L        // ten in the morning
    private fun progress(file: File? = null) = Progress(file, { time }, ZoneOffset.UTC)
    private fun Progress.rightAnswers(n: Int) = repeat(n) { answered(right = true) }

    @Test fun aRightAnswerGivesTenPointsAndAWrongOneNone() {
        val p = progress()
        p.answered(right = true)
        p.answered(right = false)
        assertEquals(10, p.today().xp)
        assertEquals(1, p.today().right)
    }

    @Test fun theStreakStartsWhenTheDailyGoalIsReached() {
        val p = progress()
        p.goal = 5
        p.rightAnswers(4)
        assertEquals(0, p.today().streak)
        assertFalse(p.goalMetToday())
        p.rightAnswers(1)
        assertEquals(1, p.today().streak)
        assertTrue(p.goalMetToday())
    }

    @Test fun daysInARowGrowTheStreakAndYesterdaysStillCountsThisMorning() {
        val p = progress()
        p.goal = 5
        p.rightAnswers(5)
        time += day
        assertEquals(1, p.today().streak)          // not lost before today is over
        p.rightAnswers(5)
        assertEquals(2, p.today().streak)
    }

    @Test fun aMissedDayWithoutAFreezeEndsTheStreak() {
        val p = progress()
        p.goal = 5
        p.rightAnswers(5)
        time += 2 * day
        assertEquals(0, p.today().streak)
        p.rightAnswers(5)
        assertEquals(1, p.today().streak)
        assertEquals(1, p.today().best)
    }

    @Test fun sevenDaysEarnAFreezeThatSavesOneMissedDay() {
        val p = progress()
        p.goal = 5
        repeat(7) { p.rightAnswers(5); time += day }
        assertEquals(1, p.today().freezes)
        time += day                                  // one day missed
        assertEquals(7, p.today().streak)
        p.rightAnswers(5)
        assertEquals(8, p.today().streak)
        assertEquals(0, p.today().freezes)
    }

    @Test fun noMoreThanTwoFreezesAreKept() {
        val p = progress()
        p.goal = 5
        repeat(28) { p.rightAnswers(5); time += day }
        assertEquals(2, p.today().freezes)
    }

    @Test fun theWeekSumsTheLastSevenDays() {
        val p = progress()
        p.goal = 5
        p.rightAnswers(5)
        p.answered(right = true, learned = true)
        time += 3 * day
        p.answered(right = false)
        time += 10 * day
        p.rightAnswers(2)
        val week = p.week()
        assertEquals(2, week.right)
        assertEquals(20, week.xp)
        assertEquals(0, week.learned)
        time -= 10 * day
        val earlier = p.week()
        assertEquals(6, earlier.right)
        assertEquals(1, earlier.learned)
        assertEquals(1, earlier.days)
    }

    @Test fun onlyTheGoalsOfFiveTenAndTwentyAreTaken() {
        val p = progress()
        assertEquals(10, p.goal)
        p.goal = 7
        assertEquals(10, p.goal)
        p.goal = 20
        assertEquals(20, p.goal)
    }

    @Test fun everythingIsKeptInTheFile() {
        val file = File.createTempFile("progress", ".json").apply { delete(); deleteOnExit() }
        val p = progress(file)
        p.goal = 5
        p.rightAnswers(5)
        val again = progress(file)
        assertEquals(5, again.goal)
        assertEquals(1, again.today().streak)
        assertEquals(50, again.today().xp)
    }

    @Test fun clearingStartsAgain() {
        val p = progress()
        p.goal = 5
        p.rightAnswers(5)
        p.keep(listOf("streak-3"))
        p.clear()
        assertEquals(0, p.today().streak)
        assertEquals(0, p.today().xp)
        assertEquals(emptySet<String>(), p.badges())
    }

    @Test fun earnedBadgesAreKeptInTheFile() {
        val file = File.createTempFile("progress", ".json").apply { delete(); deleteOnExit() }
        progress(file).keep(listOf("streak-3", "learned-10"))
        assertEquals(setOf("streak-3", "learned-10"), progress(file).badges())
    }

    @Test fun aBrokenFileStartsAgainInsteadOfStoppingTheApp() {
        val file = File.createTempFile("progress", ".json").apply { writeText("{not json"); deleteOnExit() }
        assertEquals(0, progress(file).today().streak)
    }
}
