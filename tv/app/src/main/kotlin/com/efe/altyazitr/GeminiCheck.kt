package com.efe.altyazitr

import java.io.IOException
import java.net.ConnectException
import java.net.NoRouteToHostException
import java.net.SocketTimeoutException
import java.net.UnknownHostException

/** Gemini answered with an error: its HTTP code and the start of its answer, which never holds the key. */
class GeminiRefused(val code: Int, val body: String) : IOException("Gemini $code")

/** What trying a saved key with one word tells, and how the key row on the Okuma page says it. */
object GeminiCheck {
    const val CHECKING = "checking"

    /** works | wrong | quota | credit | offline | other, from Google's error table. */
    fun verdict(problem: Throwable?): String = when (problem) {
        null -> "works"
        is GeminiRefused -> when {
            problem.code == 400 && "API_KEY_INVALID" in problem.body -> "wrong"
            problem.code == 401 || problem.code == 403 -> "wrong"
            problem.code == 429 -> "quota"
            problem.code == 402 -> "credit"
            else -> "other"
        }
        is UnknownHostException, is ConnectException, is SocketTimeoutException, is NoRouteToHostException -> "offline"
        else -> "other"
    }

    fun label(keySet: Boolean, verdict: String): String = if (!keySet) "yok" else when (verdict) {
        CHECKING -> "deneniyor..."
        "works" -> "çalışıyor"
        "wrong" -> "anahtar yanlış"
        "quota" -> "kota doldu"
        "credit" -> "kredi bitti"
        "offline" -> "internet yok"
        "other" -> "cevap vermedi"
        else -> "kayıtlı"
    }
}
