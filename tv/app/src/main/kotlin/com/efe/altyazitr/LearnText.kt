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
    /**
     * What a touched word is: the teacher's base form, kind, meaning in its line and note; or the phone's meaning,
     * said to be one looked up without its line.
     */
    fun sense(key: String, sense: LessonBook.Sense?, meaning: String?): String {
        if (sense != null) {
            if (sense.meaning.isEmpty()) return "$key: Türkçesi yok (ad ya da oyuna özgü bir söz)"
            val head = if (sense.base.isNotEmpty() && sense.base != key) "$key → ${sense.base}" else key
            val kind = if (sense.kind.isNotEmpty()) " (${sense.kind})" else ""
            return "$head$kind: ${sense.meaning}" + if (sense.note.isNotEmpty()) ". ${sense.note}" else ""
        }
        return if (meaning == null) "$key: anlamı henüz yok" else "$key: $meaning (telefonun sözlüğünden, cümleye bakmadan)"
    }
    /** The value next to Kısa pratik: a round of Kelime sına, and the words learned so far when there are some. */
    fun practice(learned: Int): String =
        "${Round.SIZE} soru, kelime sına" + if (learned > 0) "; $learned kelime öğrenildi" else ""

    /** Said on Öğren while "Defter ve ayarlar" is closed, so it stays seen that the lines leave the phone. */
    const val TEACHER_ON = "Kelime anlamlarını Gemini öğretmen buluyor; cümlelerin yazısı Google'a gider. Defter ve ayarlar'dan değişir."

    /** What the chosen source of meanings does; the teacher's says what leaves the phone. */
    fun meanings(teacher: Boolean): String =
        if (teacher) "Öğretmen (Gemini) her cümleyi okur: kelimenin o cümledeki anlamını, temel hâlini (went → go) ve türünü " +
            "(isim, fiil…) yazar, cümlenin Türkçesini de düzeltir. Bunun için cümlelerin yazısı Google'a gider; resim gitmez."
        else "Telefon kelimeye tek başına bakar, cümleye bakmaz; anlam yanlış olabilir (command: emretmek mi, komuta mı?). " +
            "Doğru anlam için Gemini öğretmeni seç."

    /** The reader's corner note on where its meanings come from now; null when the teacher has read them. */
    fun source(teacher: Boolean, away: Boolean, teaching: Boolean): String? = when {
        !teacher -> "Anlamlar telefondan; yanlış olabilir"
        away -> "Gemini'ye ulaşılamadı; şimdilik telefonun anlamları"
        teaching -> "Öğretmen cümlelere bakıyor…"
        else -> null
    }
}
