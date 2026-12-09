// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.time.Instant
import java.time.ZoneId
import java.util.TreeMap

/**
 * How the learning goes day by day, kept only on this phone like the lesson book: points for right answers, a daily
 * goal of right answers, the streak of days the goal was met, and freezes that save a missed day.
 */
class Progress(
    private val file: File?,
    private val clock: () -> Long = System::currentTimeMillis,
    private val zone: ZoneId = ZoneId.systemDefault(),
) {
    data class Today(val right: Int, val goal: Int, val streak: Int, val best: Int, val freezes: Int, val xp: Int)
    data class Week(val right: Int, val xp: Int, val learned: Int, val days: Int)

    private class Day(var answered: Int = 0, var right: Int = 0, var xp: Int = 0, var learned: Int = 0, var met: Boolean = false)

    private val days = TreeMap<Long, Day>()
    private var streak = 0
    private var best = 0
    private var freezes = 0
    private var lastMet: Long? = null
    private var goalNow = GOALS[1]
    private val kept = LinkedHashSet<String>()

    init { load() }

    /** The badges earned so far; once earned, a badge is not taken back. */
    @Synchronized fun badges(): Set<String> = kept.toSet()

    @Synchronized fun keep(ids: List<String>) {
        if (kept.addAll(ids)) save()
    }

    /** Right answers a day asks for: 5, 10 or 20; any other number is not taken. */
    var goal: Int
        @Synchronized get() = goalNow
        @Synchronized set(value) {
            if (value !in GOALS) return
            goalNow = value
            save()
        }

    /** One exercise answered; [learned] when the answer put the word among the learned ones. */
    @Synchronized fun answered(right: Boolean, learned: Boolean = false) {
        val today = dayOf(clock())
        val day = days.getOrPut(today) { Day() }
        day.answered++
        if (right) { day.right++; day.xp += XP }
        if (learned) day.learned++
        if (!day.met && day.right >= goalNow) { day.met = true; reach(today) }
        while (days.size > KEPT_DAYS) days.pollFirstEntry()
        save()
    }

    @Synchronized fun today(): Today {
        val today = dayOf(clock())
        val day = days[today]
        return Today(day?.right ?: 0, goalNow, shownStreak(today), best, freezes, day?.xp ?: 0)
    }

    @Synchronized fun goalMetToday(): Boolean = days[dayOf(clock())]?.met == true

    /** The last seven days, today among them. */
    @Synchronized fun week(): Week {
        val today = dayOf(clock())
        val seven = days.subMap(today - 6, true, today, true).values
        return Week(seven.sumOf { it.right }, seven.sumOf { it.xp }, seven.sumOf { it.learned }, seven.count { it.met })
    }

    @Synchronized fun clear() {
        days.clear()
        streak = 0
        best = 0
        freezes = 0
        lastMet = null
        kept.clear()
        file?.delete()
    }

    /** The goal was met on [day]: the streak grows, over missed days only when freezes cover them all. */
    private fun reach(day: Long) {
        val last = lastMet
        val missed = if (last == null) -1L else day - last - 1
        streak = when {
            last == null -> 1
            missed == 0L -> streak + 1
            missed in 1..freezes.toLong() -> { freezes -= missed.toInt(); streak + 1 }
            else -> 1
        }
        lastMet = day
        best = maxOf(best, streak)
        if (streak % FREEZE_EVERY == 0) freezes = minOf(MOST_FREEZES, freezes + 1)
    }

    /** Yesterday's streak still stands today, and so does one whose missed days the freezes can cover. */
    private fun shownStreak(today: Long): Int {
        val last = lastMet ?: return 0
        return if (today - last - 1 <= freezes) streak else 0
    }

    private fun dayOf(millis: Long): Long = Instant.ofEpochMilli(millis).atZone(zone).toLocalDate().toEpochDay()

    private fun load() {
        val source = file?.takeIf { it.exists() } ?: return
        runCatching {
            val all = JSONObject(source.readText())
            goalNow = all.optInt("goal", goalNow).takeIf { it in GOALS } ?: goalNow
            streak = all.optInt("streak")
            best = all.optInt("best")
            freezes = all.optInt("freezes")
            lastMet = if (all.has("last")) all.getLong("last") else null
            all.optJSONArray("badges")?.let { list -> for (n in 0 until list.length()) kept += list.getString(n) }
            val saved = all.optJSONObject("days") ?: JSONObject()
            for (key in saved.keys()) {
                val a = saved.getJSONArray(key)
                days[key.toLong()] = Day(a.getInt(0), a.getInt(1), a.getInt(2), a.getInt(3), a.getInt(4) == 1)
            }
        }.onFailure {
            // a broken file is started again rather than stopping the app
            days.clear(); streak = 0; best = 0; freezes = 0; lastMet = null; kept.clear()
        }
    }

    private fun save() {
        val target = file ?: return
        val all = JSONObject().put("goal", goalNow).put("streak", streak).put("best", best).put("freezes", freezes)
        lastMet?.let { all.put("last", it) }
        if (kept.isNotEmpty()) all.put("badges", JSONArray(kept.toList()))
        all.put("days", JSONObject().apply {
            for ((day, d) in days) put(day.toString(), JSONArray(listOf(d.answered, d.right, d.xp, d.learned, if (d.met) 1 else 0)))
        })
        runCatching {
            val part = File(target.path + ".new")
            part.writeText(all.toString())
            if (!part.renameTo(target)) { target.delete(); part.renameTo(target) }
        }
    }

    companion object {
        val GOALS = listOf(5, 10, 20)
        const val XP = 10
        const val FREEZE_EVERY = 7
        const val MOST_FREEZES = 2
        private const val KEPT_DAYS = 60

        @Volatile private var shared: Progress? = null

        /** The one progress of this phone, next to the lesson book; nothing in it leaves the phone. */
        fun of(context: Context): Progress = shared ?: synchronized(this) {
            shared ?: Progress(File(context.applicationContext.filesDir, "progress.json")).also { shared = it }
        }
    }
}
