// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-04
package com.efe.altyazitr.play

/** Why the PS5 link ended, as the person reads it. */
enum class DisconnectKind(val turkish: String) {
    STOPPED(""),
    IN_USE("PS5'e başka bir cihaz bağlı. CouchSubs'ı ve bilgisayardaki Remote Play'i kapat."),
    REFUSED("PS5 bağlantıyı reddetti. PS5'i yeniden eşle."),
    NETWORK("Bağlantı koptu, yeniden bağlanıyor."),
    CONSOLE_CLOSED("PS5 kapandı ya da uykuya geçti."),
    NOT_WOKEN("PS5 uyanmadı. PS5'te \"Ağdan açmayı etkinleştir\" ve \"İnternete bağlı kal\" açık olmalı."),
    RP_CRASHED("PS5'te Remote Play durdu, yeniden deneniyor."),
    NO_PICTURE("PS5'ten görüntü gelmiyor. Bağlantı yeniden kuruluyor."),
    OTHER("PS5 bağlantısı kesildi.");

    companion object {
        /**
         * The PS5's reasons that mean it no longer knows this phone's pairing: REGIST_FAILED, INVALID_PSN_ID, and
         * 0x80108b26 (libchiaki does not know it: the regist key is not in the PS5's list). Only pairing again helps.
         */
        private val PAIRING_GONE = setOf(0x80108b09L, 0x80108b02L, 0x80108b26L)
        private const val MARKER = "Reported Application Reason:"
        /** The session request did not reach the PS5 or got no answer: usual right after it woke. */
        private val UNREACHABLE = listOf(
            "Session request connect failed eventually",
            "Failed to send session request",
            "Failed to receive session request response",
        )

        /**
         * The kind for libchiaki's quit code (NativeBridge.QUIT_*). [reason]: the quit text and libchiaki's error lines;
         * a general quit is told apart by the newest line that says why.
         */
        fun of(quitCode: Int, reason: String?): DisconnectKind = when (quitCode) {
            NativeBridge.QUIT_STOPPED -> STOPPED
            NativeBridge.QUIT_IN_USE -> IN_USE
            // a TCP refusal: the PS5 is not listening (yet); pairing again would not help
            NativeBridge.QUIT_REFUSED, NativeBridge.QUIT_NETWORK -> NETWORK
            NativeBridge.QUIT_RP_CRASHED -> RP_CRASHED
            NativeBridge.QUIT_CONSOLE_CLOSED -> CONSOLE_CLOSED
            NativeBridge.QUIT_PSN_REGIST_FAILED -> REFUSED
            else -> reason?.lines()?.mapNotNull(::fromLine)?.lastOrNull() ?: OTHER
        }

        private fun fromLine(line: String): DisconnectKind? {
            val at = line.indexOf(MARKER)
            if (at >= 0) {
                val token = line.substring(at + MARKER.length).trimStart().takeWhile { !it.isWhitespace() }.lowercase()
                val code = token.removePrefix("0x").toLongOrNull(16) ?: return null
                return if (code in PAIRING_GONE) REFUSED else OTHER
            }
            return if (UNREACHABLE.any { line.contains(it) }) NETWORK else null
        }
    }
}

/**
 * How long to wait before the PS5 link is tried again, or null to stop. CouchSubs' ReconnectPolicy, CrashRetryLimit and
 * ReconnectLimit in one:
 * - The wait doubles: 2, 4, 8, 16, 32, at most 60 s. After a session that streamed it is at least 8 s, so the PS5 can let
 *   the old session go; after a session of [STABLE_AFTER_MS] or more it starts again from there and the counts are cleared.
 * - Network-like ends (network, no picture, other) wait at most 30 s. After five quick tries the PS5 is still tried until
 *   [NETWORK_GIVE_UP_AFTER_MS] passed since the first failure (a PS5 that left the Wi-Fi comes back after 3-10 minutes).
 *   Five sessions in a row that drop before they are stable also stop it.
 * - Remote Play crashed on the PS5: two more tries; the PS5 closed the stream itself: one more try.
 * - Another device uses Remote Play: waited for (at least 8 s), never given up.
 * - Stopped by the person, or a refused pairing: no more tries.
 */
class ReconnectPolicy {
    companion object {
        const val STABLE_AFTER_MS = 2 * 60_000L
        const val NETWORK_GIVE_UP_AFTER_MS = 15 * 60_000L
        private const val MAX_DELAY_MS = 60_000L
        private const val MAX_NETWORK_DELAY_MS = 30_000L
        /** 2 shl 2 = 8 s. */
        private const val AFTER_DROP_ATTEMPT = 2
        private const val MAX_CRASH_RETRIES = 2
        private const val MAX_CONSOLE_CLOSED_RETRIES = 1
        private const val QUICK_NETWORK_RETRIES = 5
        private const val MAX_UNSTABLE_SESSIONS = 5
    }

    private var attempt = 0
    private var crashes = 0
    private var consoleClosed = 0
    private var networkFailures = 0
    private var networkSince: Long? = null
    private var unstableSessions = 0

    /** A new start: everything counts afresh. */
    @Synchronized
    fun reset() {
        attempt = 0
        crashes = 0
        consoleClosed = 0
        networkFailures = 0
        networkSince = null
        unstableSessions = 0
    }

    /** [sessionMs]: how long the session that ended was connected, 0 when it did not connect. */
    @Synchronized
    fun next(kind: DisconnectKind, sessionMs: Long, nowMs: Long): Long? {
        // a PS5 that did not wake has a setting off; another try does not turn it on
        if (kind == DisconnectKind.STOPPED || kind == DisconnectKind.REFUSED || kind == DisconnectKind.NOT_WOKEN) return null
        val streamed = sessionMs > 0
        if (streamed) {
            if (sessionMs >= STABLE_AFTER_MS) {
                attempt = 0
                consoleClosed = 0
                networkFailures = 0
                unstableSessions = 0
            }
            attempt = maxOf(attempt, AFTER_DROP_ATTEMPT)
            crashes = 0
            networkSince = null
        }
        val network = isNetwork(kind)
        when {
            kind == DisconnectKind.RP_CRASHED -> if (++crashes > MAX_CRASH_RETRIES) return null
            kind == DisconnectKind.CONSOLE_CLOSED -> if (++consoleClosed > MAX_CONSOLE_CLOSED_RETRIES) return null
            network -> {
                networkFailures++
                val since = networkSince ?: nowMs.also { networkSince = it }
                if (streamed && sessionMs < STABLE_AFTER_MS && ++unstableSessions > MAX_UNSTABLE_SESSIONS) return null
                if (networkFailures > QUICK_NETWORK_RETRIES && nowMs - since >= NETWORK_GIVE_UP_AFTER_MS) return null
            }
        }
        if (kind == DisconnectKind.IN_USE) attempt = maxOf(attempt, AFTER_DROP_ATTEMPT)
        val delay = minOf(MAX_DELAY_MS, 2_000L shl attempt)
        attempt = minOf(attempt + 1, 5)
        return if (network) minOf(delay, MAX_NETWORK_DELAY_MS) else delay
    }

    private fun isNetwork(kind: DisconnectKind) =
        kind == DisconnectKind.NETWORK || kind == DisconnectKind.NO_PICTURE || kind == DisconnectKind.OTHER
}

/** After two network-like drops within [windowMs], the PS5 is asked for 720p instead of 1080p (less to carry). */
class QualityFallback(private val windowMs: Long = 600_000, private val dropsToLower: Int = 2) {
    private val drops = ArrayDeque<Long>()
    private var lowered = false

    val height: Int @Synchronized get() = if (lowered) 720 else 1080

    @Synchronized
    fun dropped(kind: DisconnectKind, nowMs: Long) {
        if (lowered || (kind != DisconnectKind.NETWORK && kind != DisconnectKind.OTHER && kind != DisconnectKind.NO_PICTURE)) return
        drops.addLast(nowMs)
        while (drops.isNotEmpty() && nowMs - drops.first() > windowMs) drops.removeFirst()
        if (drops.size >= dropsToLower) lowered = true
    }
}

/**
 * Notices a connected session that gives no picture: none within [firstMs] of the start, or none for [stallMs] after the
 * last one.
 */
class PictureWatchdog(private val stallMs: Long = 15_000, private val firstMs: Long = 5_000) {
    private var since: Long? = null
    private var hasPicture = false

    @Synchronized
    fun started(nowMs: Long) {
        since = nowMs
        hasPicture = false
    }

    @Synchronized
    fun frame(nowMs: Long) {
        if (since == null) return
        since = nowMs
        hasPicture = true
    }

    /** The session ended: nothing to watch until the next start. */
    @Synchronized
    fun ended() {
        since = null
    }

    val hadPicture: Boolean @Synchronized get() = hasPicture

    @Synchronized
    fun stalled(nowMs: Long): Boolean {
        val last = since ?: return false
        return nowMs - last > if (hasPicture) stallMs else firstMs
    }
}

/**
 * Whether a resting PS5 is woken: only before the first connection of a start. Once it streamed, a PS5 in rest mode was
 * turned off by the player and is left alone.
 */
class WakePolicy {
    enum class Action { CONNECT, WAKE, WAIT_UNTIL_ON }

    private var hasStreamed = false

    @Synchronized fun reset() { hasStreamed = false }

    @Synchronized fun streamed() { hasStreamed = true }

    /** [awake]: the search answer, null when the PS5 did not answer. */
    @Synchronized
    fun action(awake: Boolean?): Action = when {
        awake != false -> Action.CONNECT
        hasStreamed -> Action.WAIT_UNTIL_ON
        else -> Action.WAKE
    }
}
