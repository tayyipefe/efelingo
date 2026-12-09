package com.efe.altyazitr.play

import org.junit.Assert.assertEquals
import org.junit.Test

/** The status line while the phone reads from the PS5. */
class PlayStatusTest {
    @Test
    fun streamingLine() =
        assertEquals("PS5'e bağlı · 30 kare/sn", PlayStatus.line(SessionState.Streaming(1920, 1080), 29.6f, null))

    @Test
    fun waitingLineSaysWhyAndWhen() =
        assertEquals("Bağlantı koptu, yeniden bağlanıyor. (8 sn)", PlayStatus.line(SessionState.Waiting(DisconnectKind.NETWORK, 8_000), 0f, null))

    @Test
    fun waitingSecondsAreRoundedUp() =
        assertEquals("PS5'e başka bir cihaz bağlı. CouchSubs'ı ve bilgisayardaki Remote Play'i kapat. (2 sn)",
            PlayStatus.line(SessionState.Waiting(DisconnectKind.IN_USE, 1_200), 0f, null))

    @Test
    fun connectingLine() = assertEquals("PS5'e bağlanılıyor...", PlayStatus.line(SessionState.Connecting, 0f, null))

    /** A stopped link does not promise another try. */
    @Test
    fun stoppedLineSaysWhatToDo() {
        assertEquals("PS5 kapandı ya da uykuya geçti.", PlayStatus.line(SessionState.Stopped(DisconnectKind.CONSOLE_CLOSED), 0f, null))
        assertEquals("PS5 bağlantıyı reddetti. PS5'i yeniden eşle.", PlayStatus.line(SessionState.Stopped(DisconnectKind.REFUSED), 0f, null))
        assertEquals("PS5'e ulaşılamıyor. PS5 açık mı, telefon aynı Wi-Fi'da mı?",
            PlayStatus.line(SessionState.Stopped(DisconnectKind.NETWORK), 0f, null))
        assertEquals("PS5'te Remote Play durdu. PS5'i tamamen kapatıp aç.",
            PlayStatus.line(SessionState.Stopped(DisconnectKind.RP_CRASHED), 0f, null))
        assertEquals("PS5'ten görüntü gelmiyor. Durdurup yeniden başlat.",
            PlayStatus.line(SessionState.Stopped(DisconnectKind.NO_PICTURE), 0f, null))
        assertEquals("PS5 bağlantısı kapalı", PlayStatus.line(SessionState.Stopped(DisconnectKind.STOPPED), 0f, null))
    }

    @Test
    fun aPs5ThatDidNotWakeSaysWhatToTurnOn() =
        assertEquals("PS5 uyanmadı. PS5'te \"Ağdan açmayı etkinleştir\" ve \"İnternete bağlı kal\" açık olmalı.",
            PlayStatus.line(SessionState.Stopped(DisconnectKind.NOT_WOKEN), 0f, null))

    @Test
    fun televisionPartFollows() =
        assertEquals("PS5'e bağlı · 30 kare/sn · Çalışıyor, televizyona gönderiyor",
            PlayStatus.line(SessionState.Streaming(1920, 1080), 30f, "Çalışıyor, televizyona gönderiyor"))

    @Test
    fun aQuietStreamSaysToTurnSubtitlesOn() =
        assertEquals("PS5'e bağlı · TV'de açık\nAltyazı görünmüyor. Oyunda altyazıyı aç.",
            PlayStatus.line(SessionState.Streaming(1920, 1080), 30f, "TV'de açık", SubtitleOffTip.TEXT))
}
