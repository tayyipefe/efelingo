package com.efe.altyazitr

/** The steps on the Yardım page, told for the way this device works. */
object HelpText {
    fun steps(readsPs5: Boolean, television: Boolean): String {
        val steps = if (readsPs5) {
            "1. İlk kez: Başla sayfasındaki adımları bir kez yap.\n" +
                "2. PS5'i aç, oyunda İngilizce altyazıyı aç.\n" +
                "3. BAŞLAT'a bas. Türkçesi \"Okuyucu\"da televizyona, \"Tek başına\"da bu ekrana yazılır.\n" +
                "4. Bitince buraya dön, DURDUR'a bas."
        } else {
            "1. Görevi seç ve BAŞLAT'a bas, sorulan izni ver (\"Tüm ekran\").\n" +
                "2. Ana ekran tuşuyla çık, PS Remote Play'i aç ve oyna.\n" +
                "3. Bitince buraya dön, DURDUR'a bas."
        }
        return if (!television) steps
        else "$steps\n\nİzin ayarı açılmıyorsa izni telefondaki Efelingo verir: telefonda Bağlantı › Televizyonu bul, sonra BAŞLAT."
    }

    /** A television without the settings page of the permission to write over other apps. */
    const val OVERLAY_HIDDEN = "Bu televizyonda izin ayarı gizli. İzni telefondaki Efelingo verir:\n" +
        "1. TV'de Ayarlar › Cihaz tercihleri › Geliştirici seçenekleri › USB hata ayıklama açık olsun.\n" +
        "2. Telefonda Bağlantı › Televizyonu bul, sonra BAŞLAT'a bas.\n" +
        "3. TV'de hata ayıklama sorusu çıkınca \"Her zaman izin ver\"i seç."

    /**
     * The note of the notebook. A television that shows the game hides its Turkish while the notebook is over the
     * game, so it tells the way back instead of only "Çalışıyor" next to DURDUR.
     */
    fun note(status: String, screenPlaying: Boolean): String =
        if (screenPlaying) "$status. Türkçe oyunun üstünde çıkar, defter açıkken gizlenir: oyuna dönmek için kumandada Geri'ye bas."
        else status
}
