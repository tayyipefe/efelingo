package com.efe.altyazitr.play

import kotlin.math.ceil
import kotlin.math.roundToInt

/**
 * The status line while the phone reads from the PS5; the television's part, when there is one, follows it.
 * A [tip] for a stream goes on its own line, in place of the picture count, so the note still holds all of it.
 */
object PlayStatus {
    fun line(state: SessionState, fps: Float, tv: String?, tip: String? = null): String {
        val told = tip?.takeIf { state is SessionState.Streaming }
        val ps5 = when (state) {
            SessionState.Connecting -> "PS5'e bağlanılıyor..."
            is SessionState.Streaming -> if (told != null) "PS5'e bağlı" else "PS5'e bağlı · ${fps.roundToInt()} kare/sn"
            is SessionState.Waiting -> "${state.kind.turkish} (${ceil(state.retryInMs / 1000.0).toInt()} sn)"
            is SessionState.Stopped -> stopped(state.kind)
        }
        val line = if (tv.isNullOrEmpty()) ps5 else "$ps5 · $tv"
        return if (told != null) "$line\n$told" else line
    }

    /** No more tries: the line says what the person can do instead of promising another try. */
    private fun stopped(kind: DisconnectKind) = when (kind) {
        DisconnectKind.STOPPED -> "PS5 bağlantısı kapalı"
        DisconnectKind.NETWORK -> "PS5'e ulaşılamıyor. PS5 açık mı, telefon aynı Wi-Fi'da mı?"
        DisconnectKind.RP_CRASHED -> "PS5'te Remote Play durdu. PS5'i tamamen kapatıp aç."
        DisconnectKind.NO_PICTURE -> "PS5'ten görüntü gelmiyor. Durdurup yeniden başlat."
        else -> kind.turkish
    }
}
