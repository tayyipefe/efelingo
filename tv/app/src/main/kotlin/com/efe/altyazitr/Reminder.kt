// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr

import android.app.AlarmManager
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import java.time.Instant
import java.time.ZoneId

/** The evening reminder to keep the streak; it says nothing on a day the goal is already met. */
object Reminder {
    const val HOUR = 20

    /** Eight this evening, or tomorrow evening when that has passed. */
    fun nextAt(now: Long, zone: ZoneId, hour: Int = HOUR): Long {
        val time = Instant.ofEpochMilli(now).atZone(zone)
        var at = time.toLocalDate().atTime(hour, 0).atZone(zone)
        if (!at.isAfter(time)) at = at.plusDays(1)
        return at.toInstant().toEpochMilli()
    }

    fun text(today: Progress.Today): String? {
        if (today.right >= today.goal) return null
        val left = today.goal - today.right
        return if (today.streak > 0) "${today.streak} günlük serini koru: bugünkü hedefine $left kelime kaldı."
        else "Bugün $left kelime bil, serin başlasın."
    }

    /** Asked once, when the day's goal is first met and the reminder is still off. */
    fun offer(on: Boolean, asked: Boolean): Boolean = !on && !asked

    /** How late Android may ring it to save the battery; a repeating alarm could slip up to 18 hours. */
    const val WINDOW = 60 * 60_000L

    /** Sets the next evening's reminder, or takes it away; each ring sets the one after it. */
    fun schedule(context: Context, on: Boolean) {
        val alarms = context.getSystemService(AlarmManager::class.java) ?: return
        val ring = PendingIntent.getBroadcast(context, 7, Intent(context, ReminderReceiver::class.java),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        alarms.cancel(ring)
        if (on) alarms.setWindow(AlarmManager.RTC, nextAt(System.currentTimeMillis(), ZoneId.systemDefault()), WINDOW, ring)
    }
}

/** Rings in the evening: tells the streak when today's goal is not met yet. */
class ReminderReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent?) {
        StreakWidget.update(context)
        if (!Settings(context).remind) return
        Reminder.schedule(context, true)
        val text = Reminder.text(Progress.of(context).today()) ?: return
        val manager = context.getSystemService(NotificationManager::class.java) ?: return
        manager.createNotificationChannel(NotificationChannel("learn", "İngilizce hatırlatması", NotificationManager.IMPORTANCE_DEFAULT))
        val open = PendingIntent.getActivity(context, 8, Intent(context, MainActivity::class.java).putExtra("open", "quiz")
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP), PendingIntent.FLAG_IMMUTABLE)
        val note = Notification.Builder(context, "learn")
            .setSmallIcon(R.drawable.ic_note)
            .setContentTitle("Efelingo")
            .setContentText(text)
            .setContentIntent(open)
            .setAutoCancel(true)
            .build()
        runCatching { manager.notify(3, note) }
    }
}

/** The phone started again, its time changed or Efelingo was updated: Android forgot the alarm, so it is set again. */
class RestartReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent?) {
        if (Settings(context).remind) Reminder.schedule(context, true)
        StreakWidget.update(context)
    }
}
