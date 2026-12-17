// SPDX-License-Identifier: AGPL-3.0-only
package com.efe.altyazitr

/**
 * The television's first page: only what a screen that receives needs. Its code and address, what it is doing now,
 * and BAŞLAT / DURDUR on the left. Everything else of the television is on its "Diğer ayarlar" page.
 */
object TvHome {
    const val MORE = "Diğer ayarlar"

    /** What the screen is doing now, said under its code. */
    fun state(task: String, playing: Boolean, laptopName: String): String {
        if (task != "screen") {
            val name = if (task == "reader") "Okuyucu" else "Tek başına"
            return "Görev: $name. Bu TV oyunu kendisi okur; görev Diğer ayarlar'da değişir. Laptoptan ya da " +
                "telefondan altyazı almak için görevi \"Yalnız ekran\" yap."
        }
        val laptop = if (laptopName.isEmpty()) "" else " Tanınan laptop: $laptopName."
        return if (playing) "Açık: gelen Türkçe altyazı oyunun üstünde çıkar.$laptop Bitince DURDUR'a bas."
        else "Bekliyor: önce BAŞLAT'a bas, sonra laptopta ya da telefonda bu kodu yaz.$laptop"
    }

    /** The four digits of the code one by one; a code of another shape is shown whole. */
    fun digits(code: String): List<String> = if (code.length == 4 && code.all { it.isDigit() }) code.map { it.toString() } else listOf(code)

    /** "192 . 168 . 1 . 24": spaced, so it is read right from across the room. */
    fun address(ip: String): String = "Adres: " + if (ip.isNotEmpty() && ip.all { it.isDigit() || it == '.' }) ip.replace(".", " . ") else ip
}
