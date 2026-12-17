// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class TvLeaseTest {
    private fun line(turkish: String) = JSONObject().put("turkish", turkish)
    private fun renewal(turkish: String) = line(turkish).put("renew", true)
    private fun hide() = JSONObject().put("hide", true)

    @Test fun aStampCarriesTheSenderTheOrderAndTheLease() {
        val stamp = LeaseStamp("a")
        val first = stamp.stamp(line("Bir"))
        val second = stamp.stamp(line("İki"))
        assertEquals("a", first.getString("sid"))
        assertEquals(1L, first.getLong("seq"))
        assertEquals(2L, second.getLong("seq"))
        assertEquals(LEASE_SECONDS, first.getDouble("lease"), 0.0)
    }

    @Test fun aLostSendersLineStaysAtMostOneSecond() {
        assertTrue(LEASE_SECONDS <= 1.0)
        val keeper = LeaseKeeper()
        assertTrue(keeper.take(LeaseStamp("a").stamp(line("Gitmeliyiz.")), now = 10.0))
        assertFalse(keeper.expired(10.0 + LEASE_SECONDS - 0.05))
        assertTrue(keeper.expired(10.0 + LEASE_SECONDS + 0.01))
        assertFalse(keeper.expired(20.0))         // told once
    }

    @Test fun twoLostRenewalsInARowDoNotTakeTheLineAway() {
        val keeper = LeaseKeeper(); val stamp = LeaseStamp("a")
        var now = 0.0
        keeper.take(stamp.stamp(line("Gitmeliyiz.")), now)
        repeat(12) {
            now += RENEW_SECONDS
            val lost = it % 4 == 1 || it % 4 == 2      // two in a row, again and again
            assertFalse("blinked at $now", keeper.expired(now + 0.1))   // the renewal is a little late
            if (!lost) keeper.take(stamp.stamp(renewal("Gitmeliyiz.")), now + 0.1)
        }
    }

    @Test fun aLateMessageOfTheSameSenderIsDropped() {
        val keeper = LeaseKeeper(); val stamp = LeaseStamp("a")
        val old = stamp.stamp(line("Eski"))
        val new = stamp.stamp(line("Yeni"))
        assertTrue(keeper.take(new, 1.0))
        assertFalse(keeper.take(old, 1.1))
    }

    @Test fun aLateMessageOfAnOldConnectionDoesNotCoverTheNewOne() {
        // a new connection of the same program goes on with the same order
        val keeper = LeaseKeeper(); val stamp = LeaseStamp("pc")
        val late = stamp.stamp(line("Eski bağlantının geciken sözü"))
        assertTrue(keeper.take(stamp.stamp(line("Yeni bağlantı")), 5.0))
        assertFalse(keeper.take(late, 5.5))
    }

    @Test fun anotherSendersRenewalDoesNotCoverTheOwnersLine() {
        val keeper = LeaseKeeper(); val phone = LeaseStamp("telefon"); val pc = LeaseStamp("pc")
        assertTrue(keeper.take(phone.stamp(line("Telefonun satırı")), 0.0))
        assertTrue(keeper.take(pc.stamp(line("Bilgisayarın satırı")), 0.2))
        assertFalse(keeper.take(phone.stamp(renewal("Telefonun satırı")), 0.3))
        assertFalse(keeper.expired(0.3 + 0.5))
    }

    @Test fun aStoppingSenderDoesNotClearTheOwnersLine() {
        val keeper = LeaseKeeper(); val phone = LeaseStamp("telefon"); val pc = LeaseStamp("pc")
        keeper.take(phone.stamp(line("Telefonun satırı")), 0.0)
        keeper.take(pc.stamp(line("Bilgisayarın satırı")), 0.2)
        assertFalse(keeper.take(phone.stamp(hide()), 0.4))
    }

    @Test fun switchingBackAndForthIsNeverBlocked() {
        val keeper = LeaseKeeper(); val phone = LeaseStamp("telefon"); val pc = LeaseStamp("pc")
        assertTrue(keeper.take(phone.stamp(line("Bir")), 0.0))
        assertTrue(keeper.take(pc.stamp(line("İki")), 0.1))
        assertTrue(keeper.take(phone.stamp(line("Üç")), 0.2))      // a new line of its own takes the screen at once
        assertTrue(keeper.take(pc.stamp(line("Dört")), 0.3))
    }

    @Test fun anotherSenderTakesOverOnceTheOwnerIsGone() {
        val keeper = LeaseKeeper(); val phone = LeaseStamp("telefon"); val pc = LeaseStamp("pc")
        keeper.take(phone.stamp(line("Telefonun satırı")), 0.0)
        keeper.take(pc.stamp(line("Bilgisayarın satırı")), 0.1)
        assertTrue(keeper.expired(0.1 + LEASE_SECONDS + 0.01))      // the laptop is gone
        assertTrue(keeper.take(phone.stamp(renewal("Telefonun satırı")), 1.5))
        assertFalse(keeper.expired(1.5 + 0.5))
    }

    @Test fun theOwnerComesBackAfterADrop() {
        val keeper = LeaseKeeper(); val stamp = LeaseStamp("a")
        keeper.take(stamp.stamp(line("Gitmeliyiz.")), 0.0)
        assertTrue(keeper.expired(2.0))
        assertTrue(keeper.take(stamp.stamp(renewal("Gitmeliyiz.")), 3.0))
    }

    @Test fun aHideEndsTheLease() {
        val keeper = LeaseKeeper(); val stamp = LeaseStamp("a")
        keeper.take(stamp.stamp(line("Gitmeliyiz.")), 0.0)
        assertTrue(keeper.take(stamp.stamp(hide()), 0.5))
        assertFalse(keeper.expired(100.0))
    }

    @Test fun anOldSenderWithoutStampKeepsTheOldWay() {
        val keeper = LeaseKeeper()
        assertTrue(keeper.take(line("Eski sürüm"), 0.0))
        assertFalse(keeper.expired(1000.0))
        // and a 2.8 sender's new line still takes the screen after it
        assertTrue(keeper.take(LeaseStamp("a").stamp(line("Yeni sürüm")), 1000.0))
    }

    @Test fun aStrangeLeaseIsKeptInBounds() {
        val keeper = LeaseKeeper()
        keeper.take(JSONObject().put("turkish", "x").put("sid", "a").put("seq", 1).put("lease", 9999), 0.0)
        assertTrue(keeper.expired(LONGEST_LEASE + 0.1))
        keeper.take(JSONObject().put("turkish", "x").put("sid", "a").put("seq", 2).put("lease", 0.0), 100.0)
        assertFalse(keeper.expired(100.0 + SHORTEST_LEASE - 0.1))
    }
}
