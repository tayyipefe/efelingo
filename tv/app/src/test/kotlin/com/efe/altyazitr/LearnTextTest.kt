// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Test

/** The lines of the Öğren page about today and the week. */
class LearnTextTest {
    @Test fun todayTellsTheStreakTheGoalAndThePoints() =
        assertEquals("Seri: 3 gün (en iyisi 5). Bugün 4 / 10 doğru, 40 puan.",
            LearnText.today(Progress.Today(right = 4, goal = 10, streak = 3, best = 5, freezes = 0, xp = 40)))

    @Test fun aMetGoalAndFreezesAreSaid() =
        assertEquals("Seri: 7 gün. Bugünkü hedef tamam: 10 / 10 doğru, 100 puan. Seri koruyucu: 1.",
            LearnText.today(Progress.Today(right = 10, goal = 10, streak = 7, best = 7, freezes = 1, xp = 100)))

    @Test fun withoutAStreakItSaysHowToStartOne() =
        assertEquals("Seri yok. Kelime sına'da günde 5 doğru yap, seri başlasın.",
            LearnText.today(Progress.Today(right = 0, goal = 5, streak = 0, best = 0, freezes = 0, xp = 0)))

    @Test fun theBadgesSayHowManyAndWhatComesNext() =
        assertEquals("Rozet: 4 / ${Badges.ALL.size}. Sıradaki: 2 haftalık seri (9 / 14 gün), 50 kelime öğren (12 / 50), oyunda 500 kelime gör (150 / 500).",
            LearnText.badges(Badges.Stats(best = 9, learned = 12, met = 150), kept = setOf("streak-3", "streak-7", "met-100")))

    @Test fun withoutBadgesItSaysHowToEarnOne() =
        assertEquals("Rozet yok. Sıradaki: 3 günlük seri (0 / 3 gün), 10 kelime öğren (0 / 10), oyunda 100 kelime gör (0 / 100).",
            LearnText.badges(Badges.Stats(best = 0, learned = 0, met = 0), kept = emptySet()))

    @Test fun aNewBadgeIsCheered() =
        assertEquals("Yeni rozet: 1 haftalık seri!", LearnText.cheer(Badges.ALL.filter { it.id == "streak-7" }))

    @Test fun theHomeScreenBoxTellsTheStreakAndToday() {
        assertEquals(listOf("4", "günlük seri", "Bugün 3 / 10"),
            LearnText.box(Progress.Today(right = 3, goal = 10, streak = 4, best = 4, freezes = 0, xp = 30)))
        assertEquals(listOf("0", "seri yok", "Bugün 0 / 5"),
            LearnText.box(Progress.Today(right = 0, goal = 5, streak = 0, best = 2, freezes = 0, xp = 0)))
        assertEquals(listOf("5", "günlük seri", "Bugün tamam"),
            LearnText.box(Progress.Today(right = 12, goal = 10, streak = 5, best = 5, freezes = 0, xp = 120)))
    }

    @Test fun theWeekTellsNewAndLearnedWordsAndPoints() =
        assertEquals("Bu hafta: oyunda 34 yeni kelime gördün, 6 kelime öğrendin, 420 puan topladın.",
            LearnText.week(Progress.Week(right = 42, xp = 420, learned = 6, days = 3), newWords = 34))
}
