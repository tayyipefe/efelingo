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

    @Test fun theWeekTellsNewAndLearnedWordsAndPoints() =
        assertEquals("Bu hafta: oyunda 34 yeni kelime gördün, 6 kelime öğrendin, 420 puan topladın.",
            LearnText.week(Progress.Week(right = 42, xp = 420, learned = 6, days = 3), newWords = 34))
}
