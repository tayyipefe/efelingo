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
        else "$steps\n\nİzin ayarı açılmıyorsa laptopta \"TVye-Kur.bat\" dosyasını çalıştır; izni o verir."
    }
}
