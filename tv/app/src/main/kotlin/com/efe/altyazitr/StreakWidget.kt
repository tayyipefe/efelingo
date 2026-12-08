// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr

import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.RectF
import android.widget.RemoteViews

/**
 * The streak and today's goal on the phone's home screen, drawn like a page of the notebook. A tap opens Kelime sına.
 * It is drawn again after an answer, a new goal, the evening reminder, a restart, and once an hour for a new day.
 */
class StreakWidget : AppWidgetProvider() {
    override fun onUpdate(context: Context, manager: AppWidgetManager, ids: IntArray) = draw(context, manager, ids)

    companion object {
        private const val W = 480
        private const val H = 220

        fun update(context: Context) {
            val manager = AppWidgetManager.getInstance(context) ?: return
            val ids = runCatching { manager.getAppWidgetIds(ComponentName(context, StreakWidget::class.java)) }.getOrNull() ?: return
            if (ids.isNotEmpty()) draw(context, manager, ids)
        }

        private fun draw(context: Context, manager: AppWidgetManager, ids: IntArray) {
            val today = Progress.of(context).today()
            val lines = LearnText.box(today)
            val picture = picture(lines, today)
            val open = PendingIntent.getActivity(context, 9, Intent(context, MainActivity::class.java).putExtra("open", "quiz")
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP), PendingIntent.FLAG_IMMUTABLE)
            for (id in ids) {
                val views = RemoteViews(context.packageName, R.layout.streak_widget)
                views.setImageViewBitmap(R.id.streak_picture, picture)
                views.setContentDescription(R.id.streak_picture, "Efelingo: ${lines[0]} ${lines[1]}, ${lines[2]}")
                views.setOnClickPendingIntent(R.id.streak_picture, open)
                runCatching { manager.updateAppWidget(id, views) }
            }
        }

        private fun ink(size: Float, color: Int, face: android.graphics.Typeface = Sketch.hand) =
            Paint(Paint.ANTI_ALIAS_FLAG).apply { typeface = face; textSize = size; this.color = color }

        /** A small page: the streak circled in red on the left, today's goal and a marker bar on the right. */
        private fun picture(lines: List<String>, today: Progress.Today): Bitmap {
            val bitmap = Bitmap.createBitmap(W, H, Bitmap.Config.ARGB_8888)
            val c = Canvas(bitmap)
            val page = RectF(4f, 4f, W - 4f, H - 4f)
            c.drawRect(page, Sketch.fill(Sketch.PAPER))
            Sketch.squares(c, page, 24f)
            c.drawLine(150f, page.top, 150f, page.bottom, Sketch.pen(Sketch.RED, 2f))       // the margin of a notebook page
            c.drawPath(Sketch.box(page, 3, 1.5f), Sketch.pen(Sketch.PENCIL, 3f))

            val number = ink(if (lines[0].length > 2) 70f else 96f, if (today.streak > 0) Sketch.BLUE else Sketch.FAINT, Sketch.title)
            val wide = Sketch.measure(number, lines[0])
            Sketch.write(c, lines[0], 76f - wide / 2, 120f, number)
            if (today.streak > 0) c.drawPath(Sketch.ring(RectF(18f, 30f, 134f, 146f), 5), Sketch.pen(Sketch.RED, 4f))
            val label = ink(30f, Sketch.PENCIL)
            val labelWide = Sketch.measure(label, lines[1])
            if (labelWide > 128f) label.textSize *= 128f / labelWide       // stays left of the margin
            Sketch.write(c, lines[1], 76f - Sketch.measure(label, lines[1]) / 2, 186f, label)

            Sketch.write(c, "Efelingo", 170f, 50f, ink(28f, Sketch.FAINT))
            val met = today.right >= today.goal
            Sketch.write(c, lines[2], 170f, 112f, ink(42f, if (met) Sketch.GREEN else Sketch.BLUE, Sketch.title))
            val bar = RectF(172f, 140f, W - 30f, 170f)
            val part = if (today.goal <= 0) 0f else minOf(1f, today.right / today.goal.toFloat())
            if (part > 0f) Sketch.mark(c, RectF(bar.left, bar.top, bar.left + bar.width() * part, bar.bottom), 4)
            c.drawPath(Sketch.box(bar, 8, 1.2f), Sketch.pen(Sketch.PENCIL, 2.5f))
            if (!met) Sketch.write(c, "${today.goal - today.right} kelime kaldı", 172f, 204f, ink(24f, Sketch.FAINT))
            else Sketch.write(c, "Yarın da gel", 172f, 204f, ink(24f, Sketch.FAINT))
            return bitmap
        }
    }
}
