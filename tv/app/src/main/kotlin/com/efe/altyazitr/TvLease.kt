// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr

import org.json.JSONObject
import java.util.UUID

/*
 * A subtitle on the television stands only while its sender is there.
 *
 * Every /subtitle carries "sid" (the sender: one per run of the program), "seq" (its order, never going back within
 * a run, also over a new connection) and "lease" (seconds the line may stand). The sender says a shown line again
 * every RENEW_SECONDS; the television takes the line away when the lease runs out. So a lost sender's line stands at
 * most LEASE_SECONDS after its last word, and two renewals lost in a row do not take it away.
 *
 * The screen has one owner: the sender of the line on it. Another sender takes the screen with a new line of its own,
 * at once, or with anything once the owner's lease has run out; while the owner is there, another sender's renewals
 * and hiding never touch its line. So two running senders do not blink over each other, and a sender that stops does
 * not clear another one's line. Nothing is blocked for a time: switching back and forth works at once.
 *
 * Senders older than 2.8 send none of these: their lines stand until the next message, as before.
 * The same rules are in tv_link.py (laptop) and Link.swift (iPhone).
 */
const val LEASE_SECONDS = 1.0
const val RENEW_SECONDS = 0.25
const val SHORTEST_LEASE = 0.5
const val LONGEST_LEASE = 30.0
private const val SENDERS_KEPT = 8

/** The sender's side: one for the whole run of the program, so a new connection does not start a new order. */
class LeaseStamp(private val sid: String = UUID.randomUUID().toString().take(12)) {
    private var seq = 0L

    @Synchronized fun stamp(body: JSONObject): JSONObject =
        body.put("sid", sid).put("seq", ++seq).put("lease", LEASE_SECONDS)
}

/** The television's side. */
class LeaseKeeper {
    private var owner: String? = null                  // the sender of the line on the screen; "" an older one
    private val seen = LinkedHashMap<String, Long>()    // the last order taken from each recent sender
    private var until: Double? = null                   // when the owner's line goes; null: it does not

    /** False for a message that must not be shown: late, or another sender's renewal or hiding. */
    @Synchronized fun take(body: JSONObject, now: Double): Boolean {
        val sid = body.optString("sid")
        if (sid.isEmpty()) {          // an older sender: the last message wins, as before
            owner = ""
            until = null
            return true
        }
        val seq = body.optLong("seq", 0L)
        if (seq <= (seen[sid] ?: 0L)) return false     // came after a newer one of the same sender
        val hides = body.optBoolean("hide") || body.optString("turkish").isEmpty()
        val ownerThere = until?.let { now <= it } == true
        if (sid != owner && ownerThere && (hides || body.optBoolean("renew"))) return false
        seen.remove(sid)
        seen[sid] = seq
        while (seen.size > SENDERS_KEPT) seen.remove(seen.keys.first())
        owner = sid
        val lease = body.optDouble("lease", LEASE_SECONDS).let { if (it.isNaN()) LEASE_SECONDS else it }
        until = if (hides) null else now + lease.coerceIn(SHORTEST_LEASE, LONGEST_LEASE)
        return true
    }

    /** True once, when the line's lease has run out. */
    @Synchronized fun expired(now: Double): Boolean {
        val end = until ?: return false
        if (now <= end) return false
        until = null
        return true
    }

    /** Seconds until the lease ends, for the check; null when nothing runs out. */
    @Synchronized fun left(now: Double): Double? = until?.let { (it - now).coerceAtLeast(0.0) }
}
