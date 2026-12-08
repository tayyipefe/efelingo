// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr

/** What the Öğren page says about today and the last seven days. */
object LearnText {
    fun today(t: Progress.Today): String {
        if (t.streak == 0 && t.right == 0) return "Seri yok. Kelime sına'da günde ${t.goal} doğru yap, seri başlasın."
        val streak = if (t.streak == 0) "Seri yok." else "Seri: ${t.streak} gün" + (if (t.best > t.streak) " (en iyisi ${t.best})." else ".")
        val day = if (t.right >= t.goal) "Bugünkü hedef tamam: ${t.right} / ${t.goal} doğru, ${t.xp} puan."
        else "Bugün ${t.right} / ${t.goal} doğru, ${t.xp} puan."
        val freezes = if (t.freezes > 0) " Seri koruyucu: ${t.freezes}." else ""
        return "$streak $day$freezes"
    }

    fun week(w: Progress.Week, newWords: Int): String =
        "Bu hafta: oyunda $newWords yeni kelime gördün, ${w.learned} kelime öğrendin, ${w.xp} puan topladın."
}
