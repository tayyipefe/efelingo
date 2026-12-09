package com.efe.altyazitr

import org.junit.Assert.assertEquals
import org.junit.Test
import java.io.IOException
import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.UnknownHostException

/** After a key is saved, one word is sent to Gemini and the row tells what came back. */
class GeminiCheckTest {
    private val invalidKey = """{"error":{"code":400,"status":"INVALID_ARGUMENT","details":[{"reason":"API_KEY_INVALID"}]}}"""

    @Test fun anAnswerMeansItWorks() = assertEquals("works", GeminiCheck.verdict(null))

    @Test fun anInvalidKeyIsWrong() = assertEquals("wrong", GeminiCheck.verdict(GeminiRefused(400, invalidKey)))

    @Test fun aKeyWithoutRightsIsWrong() {
        assertEquals("wrong", GeminiCheck.verdict(GeminiRefused(401, "")))
        assertEquals("wrong", GeminiCheck.verdict(GeminiRefused(403, "")))
    }

    @Test fun tooManyQuestionsIsTheQuota() = assertEquals("quota", GeminiCheck.verdict(GeminiRefused(429, "")))

    @Test fun anEmptyPrepaidBalanceIsTheCredit() = assertEquals("credit", GeminiCheck.verdict(GeminiRefused(402, "")))

    @Test fun noNetworkIsNoInternet() {
        assertEquals("offline", GeminiCheck.verdict(UnknownHostException("generativelanguage.googleapis.com")))
        assertEquals("offline", GeminiCheck.verdict(ConnectException()))
        assertEquals("offline", GeminiCheck.verdict(SocketTimeoutException()))
    }

    @Test fun anythingElseIsNoAnswer() {
        assertEquals("other", GeminiCheck.verdict(GeminiRefused(500, "")))
        assertEquals("other", GeminiCheck.verdict(GeminiRefused(400, """{"error":{"status":"FAILED_PRECONDITION"}}""")))
        assertEquals("other", GeminiCheck.verdict(IOException("Gemini: unknown answer")))
    }

    @Test fun theRowTellsTheVerdict() {
        assertEquals("yok", GeminiCheck.label(keySet = false, verdict = "works"))
        assertEquals("kayıtlı", GeminiCheck.label(keySet = true, verdict = ""))
        assertEquals("deneniyor...", GeminiCheck.label(keySet = true, verdict = "checking"))
        assertEquals("çalışıyor", GeminiCheck.label(keySet = true, verdict = "works"))
        assertEquals("anahtar yanlış", GeminiCheck.label(keySet = true, verdict = "wrong"))
        assertEquals("kota doldu", GeminiCheck.label(keySet = true, verdict = "quota"))
        assertEquals("kredi bitti", GeminiCheck.label(keySet = true, verdict = "credit"))
        assertEquals("internet yok", GeminiCheck.label(keySet = true, verdict = "offline"))
        assertEquals("cevap vermedi", GeminiCheck.label(keySet = true, verdict = "other"))
    }
}
