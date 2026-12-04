// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
package com.efe.altyazitr.play

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** When the PS5 link is tried again after it broke, and when the app gives up (CouchSubs' rules, folded into one). */
class ReconnectTest {
    @Test
    fun inUseIsItsOwnKindAndWaitsEightSeconds() {
        assertEquals(DisconnectKind.IN_USE, DisconnectKind.of(2, null))
        assertTrue(ReconnectPolicy().next(DisconnectKind.IN_USE, sessionMs = 0, nowMs = 0)!! >= 8_000)
    }

    @Test
    fun quitReasonsAreClassified() {
        assertEquals(DisconnectKind.STOPPED, DisconnectKind.of(NativeBridge.QUIT_STOPPED, null))
        assertEquals(DisconnectKind.NETWORK, DisconnectKind.of(NativeBridge.QUIT_NETWORK, null))
        // a TCP refusal: the PS5 is not listening yet; pairing again would not help
        assertEquals(DisconnectKind.NETWORK, DisconnectKind.of(NativeBridge.QUIT_REFUSED, null))
        assertEquals(DisconnectKind.RP_CRASHED, DisconnectKind.of(NativeBridge.QUIT_RP_CRASHED, null))
        assertEquals(DisconnectKind.CONSOLE_CLOSED, DisconnectKind.of(NativeBridge.QUIT_CONSOLE_CLOSED, "Client disconnected"))
        assertEquals(DisconnectKind.REFUSED, DisconnectKind.of(NativeBridge.QUIT_PSN_REGIST_FAILED, null))
        // the PS5 no longer knows this phone's pairing (0x80108b26): it must be paired again
        assertEquals(DisconnectKind.REFUSED, DisconnectKind.of(NativeBridge.QUIT_OTHER, "Reported Application Reason: 0x80108b26 (unknown)"))
        assertEquals(DisconnectKind.REFUSED,
            DisconnectKind.of(NativeBridge.QUIT_OTHER, "Unknown Session Request Error\nReported Application Reason: 0x80108B09 (regist failed)"))
        // the last line is the newest
        assertEquals(DisconnectKind.OTHER, DisconnectKind.of(NativeBridge.QUIT_OTHER,
            "Reported Application Reason: 0x80108b26\nReported Application Reason: 0x80108b12"))
        assertEquals(DisconnectKind.NETWORK, DisconnectKind.of(NativeBridge.QUIT_OTHER, "Failed to receive session request response"))
        assertEquals(DisconnectKind.OTHER, DisconnectKind.of(NativeBridge.QUIT_OTHER, "Session Request failed"))
        assertEquals(DisconnectKind.OTHER, DisconnectKind.of(99, null))
    }

    /** An unreachable PS5: 2, 4, 8, 16 s, then at most 30 s between tries. */
    @Test
    fun networkBackoffDoublesUpToThirtySeconds() {
        val policy = ReconnectPolicy()
        assertEquals(listOf(2_000L, 4_000L, 8_000L, 16_000L, 30_000L, 30_000L, 30_000L),
            List(7) { policy.next(DisconnectKind.NETWORK, sessionMs = 0, nowMs = it * 30_000L) })
    }

    /** Remote Play used by another device: no use trying often (8, 16, 32, 60 s), and it is never given up. */
    @Test
    fun inUseBackoffDoublesUpToSixtySeconds() {
        val policy = ReconnectPolicy()
        assertEquals(listOf(8_000L, 16_000L, 32_000L, 60_000L, 60_000L), List(5) { policy.next(DisconnectKind.IN_USE, 0, 0) })
        repeat(50) { assertNotNull(policy.next(DisconnectKind.IN_USE, 0, it * 60_000L)) }
    }

    /** A network that drops every three or four minutes: the wait does not grow. */
    @Test
    fun sessionsOfAFewMinutesRetryAfterEightSeconds() {
        val policy = ReconnectPolicy()
        assertEquals(List(4) { 8_000L }, List(4) { policy.next(DisconnectKind.NETWORK, sessionMs = 180_000, nowMs = it * 1_000_000L) })
    }

    /** Sessions of a minute keep backing off, so the PS5 can let the old session go. */
    @Test
    fun minuteLongSessionsKeepBackingOff() {
        val policy = ReconnectPolicy()
        assertEquals(listOf(8_000L, 16_000L, 30_000L, 30_000L),
            List(4) { policy.next(DisconnectKind.NETWORK, sessionMs = 90_000, nowMs = it * 1_000_000L) })
    }

    @Test
    fun connectAndDropLoopStopsAfterFiveShortSessions() {
        val policy = ReconnectPolicy()
        repeat(5) { assertNotNull(policy.next(DisconnectKind.NETWORK, sessionMs = 30_000, nowMs = it * 60_000L)) }
        assertNull(policy.next(DisconnectKind.NETWORK, sessionMs = 30_000, nowMs = 300_000))
    }

    /** A PS5 that left the Wi-Fi comes back after 3-10 minutes: it is tried for 15 minutes, then given up. */
    @Test
    fun unreachablePs5IsTriedForFifteenMinutes() {
        val policy = ReconnectPolicy()
        var at = 0L
        while (at < 15 * 60_000L) {
            assertNotNull(policy.next(DisconnectKind.NETWORK, 0, at))
            at += 30_000
        }
        assertNull(policy.next(DisconnectKind.NETWORK, 0, at))
    }

    @Test
    fun remotePlayCrashStopsAfterTwoRetries() {
        val policy = ReconnectPolicy()
        assertNotNull(policy.next(DisconnectKind.RP_CRASHED, 0, 0))
        assertNotNull(policy.next(DisconnectKind.RP_CRASHED, 0, 10_000))
        assertNull(policy.next(DisconnectKind.RP_CRASHED, 0, 20_000))
        // a session that streamed counts afresh, and so does a new start
        assertNotNull(policy.next(DisconnectKind.RP_CRASHED, sessionMs = 60_000, nowMs = 100_000))
        policy.reset()
        assertNotNull(policy.next(DisconnectKind.RP_CRASHED, 0, 0))
        assertNotNull(policy.next(DisconnectKind.RP_CRASHED, 0, 0))
    }

    /** The PS5 closed the stream itself (such as another account chosen on it): one more try, then stop. */
    @Test
    fun consoleClosedRetriesOnceThenStops() {
        val policy = ReconnectPolicy()
        assertNotNull(policy.next(DisconnectKind.CONSOLE_CLOSED, sessionMs = 20_000, nowMs = 21_000))
        assertNull(policy.next(DisconnectKind.CONSOLE_CLOSED, sessionMs = 20_000, nowMs = 61_000))
    }

    /** A PS5 that did not wake has a setting off; trying again does not turn it on. */
    @Test
    fun aPs5ThatDidNotWakeIsNotTriedAgain() {
        assertNull(ReconnectPolicy().next(DisconnectKind.NOT_WOKEN, 0, 0))
    }

    @Test
    fun aStableSessionCountsAfresh() {
        val policy = ReconnectPolicy()
        assertNotNull(policy.next(DisconnectKind.CONSOLE_CLOSED, 0, 0))
        assertNotNull(policy.next(DisconnectKind.CONSOLE_CLOSED, sessionMs = 120_000, nowMs = 1_000_000))
    }

    @Test
    fun stoppedAndRefusedAreNotTriedAgain() {
        val policy = ReconnectPolicy()
        assertNull(policy.next(DisconnectKind.STOPPED, 0, 0))
        assertNull(policy.next(DisconnectKind.REFUSED, 0, 0))
    }

    @Test
    fun twoDropsWithinTenMinutesLowerTo720p() {
        val quality = QualityFallback()
        assertEquals(1080, quality.height)
        quality.dropped(DisconnectKind.NETWORK, 0)
        assertEquals(1080, quality.height)
        quality.dropped(DisconnectKind.NETWORK, 120_000)
        assertEquals(720, quality.height)
        quality.dropped(DisconnectKind.NETWORK, 2 * 60 * 60_000L)
        assertEquals(720, quality.height)
    }

    @Test
    fun dropsFarApartKeep1080p() {
        val quality = QualityFallback()
        quality.dropped(DisconnectKind.NETWORK, 0)
        quality.dropped(DisconnectKind.NETWORK, 600_001)
        quality.dropped(DisconnectKind.NETWORK, 1_200_002)
        assertEquals(1080, quality.height)
    }

    @Test
    fun onlyNetworkLikeDropsCount() {
        fun heightAfterTwo(kind: DisconnectKind) = QualityFallback().apply { dropped(kind, 0); dropped(kind, 1) }.height
        for (kind in listOf(DisconnectKind.IN_USE, DisconnectKind.REFUSED, DisconnectKind.STOPPED, DisconnectKind.CONSOLE_CLOSED,
                DisconnectKind.RP_CRASHED)) assertEquals(kind.name, 1080, heightAfterTwo(kind))
        for (kind in listOf(DisconnectKind.NETWORK, DisconnectKind.OTHER, DisconnectKind.NO_PICTURE))
            assertEquals(kind.name, 720, heightAfterTwo(kind))
    }

    @Test
    fun pictureStallAfterFifteenSeconds() {
        val dog = PictureWatchdog().apply { started(0); frame(1_000) }
        assertFalse(dog.stalled(15_999))
        assertTrue(dog.stalled(16_001))
    }

    @Test
    fun firstPictureIsAwaitedFiveSeconds() {
        val dog = PictureWatchdog().apply { started(0) }
        assertFalse(dog.stalled(4_999))
        assertTrue(dog.stalled(5_001))
        assertFalse(PictureWatchdog().stalled(1_000_000))         // not started: nothing to watch
    }

    /** A resting PS5 is woken only before the first connection; after that the player turned it off. */
    @Test
    fun wakesOnlyBeforeTheFirstConnection() {
        val policy = WakePolicy()
        assertEquals(WakePolicy.Action.WAKE, policy.action(false))
        assertEquals(WakePolicy.Action.CONNECT, policy.action(true))
        assertEquals(WakePolicy.Action.CONNECT, policy.action(null))
        policy.streamed()
        assertEquals(WakePolicy.Action.WAIT_UNTIL_ON, policy.action(false))
        assertEquals(WakePolicy.Action.CONNECT, policy.action(true))
        policy.reset()
        assertEquals(WakePolicy.Action.WAKE, policy.action(false))
    }
}
