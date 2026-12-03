package com.efe.altyazitr

import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.net.HttpURLConnection
import java.net.URL

class LinkTest {
    private val got = mutableListOf<Pair<String, JSONObject>>()
    private val server = LinkServer(0, { "4711" }, { mapOf("app" to "Efelingo", "name" to "Salon TV") }) { path, body ->
        got += path to body; JSONObject().put("ok", true)
    }.also { it.start() }

    @After fun stop() = server.stop()

    private fun post(path: String, body: String): Int {
        val c = URL("http://127.0.0.1:${server.port}$path").openConnection() as HttpURLConnection
        c.requestMethod = "POST"; c.doOutput = true
        c.outputStream.use { it.write(body.toByteArray()) }
        return c.responseCode
    }

    @Test fun aSubtitleWithTheRightCodeArrives() {
        assertEquals(200, post("/subtitle", """{"code":"4711","english":"Hi.","turkish":"Selam şöyle."}"""))
        assertEquals("/subtitle", got.single().first)
        assertEquals("Selam şöyle.", got.single().second.getString("turkish"))
    }

    @Test fun aWrongCodeIsTurnedAway() {
        assertEquals(403, post("/subtitle", """{"code":"0000","turkish":"x"}"""))
        assertTrue(got.isEmpty())
    }

    @Test fun guessingTheCodeIsStopped() {
        repeat(10) { post("/subtitle", """{"code":"000$it"}""") }
        assertEquals(429, post("/subtitle", """{"code":"4711","turkish":"x"}"""))
    }

    @Test fun whoIsThereNeedsNoCode() {
        val text = URL("http://127.0.0.1:${server.port}/efelingo").readText()
        assertEquals("Salon TV", JSONObject(text).getString("name"))
    }

    @Test fun nonsenseDoesNotBreakTheServer() {
        assertEquals(400, post("/subtitle", "{{{"))
        assertEquals(413, post("/pack", "x".repeat(LinkServer.MOST + 1)))
        assertEquals(200, post("/subtitle", """{"code":"4711","turkish":"hâlâ çalışıyor"}"""))
    }
}
