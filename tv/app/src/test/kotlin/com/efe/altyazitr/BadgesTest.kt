// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** The badges of the Öğren page: a streak of days, learned words and words met in the games. */
class BadgesTest {
    private fun ids(list: List<Badges.Badge>) = list.map { it.id }

    @Test fun nothingIsEarnedAtTheStart() =
        assertEquals(emptyList<String>(), ids(Badges.earned(Badges.Stats(best = 0, learned = 0, met = 0))))

    @Test fun eachKindIsEarnedByItsOwnCount() =
        assertEquals(listOf("streak-3", "streak-7", "learned-10", "met-100"),
            ids(Badges.earned(Badges.Stats(best = 9, learned = 12, met = 150))))

    @Test fun onlyBadgesNotKeptYetAreNew() =
        assertEquals(listOf("streak-7"), ids(Badges.fresh(Badges.Stats(best = 7, learned = 0, met = 0), setOf("streak-3"))))

    @Test fun aKeptBadgeStaysEvenWhenItsCountFallsBack() =
        assertEquals(listOf("learned-10"), ids(Badges.shown(Badges.Stats(best = 0, learned = 4, met = 0), setOf("learned-10"))))

    @Test fun theNextBadgeOfEachKindIsTheNearestOneNotEarned() =
        assertEquals(listOf("streak-14" to 9, "learned-50" to 12, "met-500" to 150),
            Badges.next(Badges.Stats(best = 9, learned = 12, met = 150)).map { (badge, now) -> badge.id to now })

    @Test fun aKindWithEveryBadgeEarnedHasNoNext() =
        assertTrue(Badges.next(Badges.Stats(best = 500, learned = 0, met = 0)).none { it.first.kind == Badges.Kind.STREAK })

    @Test fun theOrderOfEachKindGoesUp() {
        for (kind in Badges.Kind.values()) {
            val needs = Badges.ALL.filter { it.kind == kind }.map { it.need }
            assertEquals(needs.sorted(), needs)
        }
    }
}
