package com.efe.altyazitr

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.net.ConnectException

/** What a phone that reads tells about the television. */
class TvStateTest {
    private fun answer(text: String) = tvState(JSONObject(text), null)

    @Test fun aWrongCodeIsNotCalledOutOfReach() = assertTrue("kodu yanlış" in tvState(null, Refused(403)))

    @Test fun tooManyWrongCodesAreTold() = assertTrue("yanlış kod" in tvState(null, Refused(429)))

    @Test fun aTelevisionThatIsOffIsTold() = assertTrue("ulaşılamadı" in tvState(null, ConnectException()))

    @Test fun anotherTaskOnTheTelevisionIsTold() = assertTrue("Yalnız ekran" in answer("""{"ok":false,"solo":true}"""))

    @Test fun aWaitingTelevisionNeedsItsButton() = assertTrue("BAŞLAT" in answer("""{"ok":true,"waiting":true}"""))

    @Test fun otherwiseItWorks() = assertEquals("Çalışıyor, televizyona gönderiyor", answer("""{"ok":true,"waiting":false}"""))

    @Test fun theStatusOfARefusalIsKept() {
        val server = LinkServer(0, { "4711" }, { emptyMap() }) { _, _ -> JSONObject() }.also { it.start() }
        try {
            post("127.0.0.1", server.port, "/subtitle", JSONObject().put("code", "0000"))
            throw AssertionError("was not refused")
        } catch (refused: Refused) {
            assertEquals(403, refused.status)
        } finally {
            server.stop()
        }
    }
}
