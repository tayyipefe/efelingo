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

    /** How many badges there are and the nearest one of each kind. */
    fun badges(s: Badges.Stats, kept: Set<String>): String {
        val have = Badges.shown(s, kept).size
        val head = if (have == 0) "Rozet yok." else "Rozet: $have / ${Badges.ALL.size}."
        val next = Badges.next(s).joinToString(", ") { (badge, now) ->
            "${badge.name} ($now / ${badge.need}" + (if (badge.kind == Badges.Kind.STREAK) " gün)" else ")")
        }
        return if (next.isEmpty()) "$head Hepsi senin." else "$head Sıradaki: $next."
    }

    fun cheer(fresh: List<Badges.Badge>): String = "Yeni rozet: " + fresh.joinToString(", ") { it.done } + "!"

    /** The three lines of the home screen box: the streak, what it is, and today. */
    fun box(t: Progress.Today): List<String> = listOf(
        "${t.streak}",
        if (t.streak == 0) "seri yok" else "günlük seri",
        if (t.right >= t.goal) "Bugün tamam" else "Bugün ${t.right} / ${t.goal}",
    )
}
