// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr

/** Badges earned while learning from the games: a streak of days, learned words and words met in the games. */
object Badges {
    enum class Kind { STREAK, LEARNED, MET }

    /** [name] is the aim, [done] what is said once it is earned; [mark] is drawn inside the badge, [under] below it. */
    data class Badge(val id: String, val kind: Kind, val need: Int, val name: String, val mark: String, val under: String) {
        val done: String get() = when (kind) {
            Kind.STREAK -> name
            Kind.LEARNED -> "$need kelime öğrendin"
            Kind.MET -> "oyunda $need kelime gördün"
        }
    }

    /** [best] is the longest streak, [learned] the words learned now, [met] the words met in the games. */
    data class Stats(val best: Int, val learned: Int, val met: Int)

    val ALL = listOf(
        Badge("streak-3", Kind.STREAK, 3, "3 günlük seri", "3", "gün"),
        Badge("streak-7", Kind.STREAK, 7, "1 haftalık seri", "7", "gün"),
        Badge("streak-14", Kind.STREAK, 14, "2 haftalık seri", "14", "gün"),
        Badge("streak-30", Kind.STREAK, 30, "1 aylık seri", "30", "gün"),
        Badge("streak-100", Kind.STREAK, 100, "100 günlük seri", "100", "gün"),
        Badge("learned-10", Kind.LEARNED, 10, "10 kelime öğren", "10", "kelime"),
        Badge("learned-50", Kind.LEARNED, 50, "50 kelime öğren", "50", "kelime"),
        Badge("learned-100", Kind.LEARNED, 100, "100 kelime öğren", "100", "kelime"),
        Badge("learned-250", Kind.LEARNED, 250, "250 kelime öğren", "250", "kelime"),
        Badge("learned-500", Kind.LEARNED, 500, "500 kelime öğren", "500", "kelime"),
        Badge("met-100", Kind.MET, 100, "oyunda 100 kelime gör", "100", "oyunda"),
        Badge("met-500", Kind.MET, 500, "oyunda 500 kelime gör", "500", "oyunda"),
        Badge("met-1000", Kind.MET, 1000, "oyunda 1000 kelime gör", "1000", "oyunda"),
    )

    fun count(s: Stats, kind: Kind): Int = when (kind) {
        Kind.STREAK -> s.best
        Kind.LEARNED -> s.learned
        Kind.MET -> s.met
    }

    fun earned(s: Stats): List<Badge> = ALL.filter { count(s, it.kind) >= it.need }

    /** Earned now but not kept yet: these are cheered once. */
    fun fresh(s: Stats, kept: Set<String>): List<Badge> = earned(s).filter { it.id !in kept }

    /** A kept badge stays, even when its count falls back (a word answered wrong again). */
    fun shown(s: Stats, kept: Set<String>): List<Badge> = ALL.filter { it.id in kept || count(s, it.kind) >= it.need }

    /** The nearest badge of each kind not earned yet, with the count of now. */
    fun next(s: Stats): List<Pair<Badge, Int>> = Kind.values().mapNotNull { kind ->
        ALL.firstOrNull { it.kind == kind && count(s, kind) < it.need }?.let { it to count(s, kind) }
    }
}
