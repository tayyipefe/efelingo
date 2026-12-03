package com.efe.altyazitr

import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedInputStream
import java.io.IOException
import java.io.InputStream
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.HttpURLConnection
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.ServerSocket
import java.net.Socket
import java.net.URL
import java.util.concurrent.Executors

const val LINK_PORT = 8765           // subtitles arrive here
const val FIND_PORT = 8766           // "who is there?"
const val FIND_WORD = "EFELINGO?"
const val CODE_HEADER = "X-Efelingo-Code"    // a whole game is taken in only after this was right

/** A small server in the home network; everything but "who is there" needs the code on the screen. */
class LinkServer(
    private val wanted: Int,
    private val code: () -> String,
    private val about: () -> Map<String, Any>,
    private val handle: (path: String, body: JSONObject) -> JSONObject,
) {
    @Volatile private var socket: ServerSocket? = null
    private val pool = Executors.newFixedThreadPool(4)
    private var wrong = 0
    private var lockedUntil = 0L
    private var lockMs = LOCK_MS
    val port get() = socket!!.localPort

    fun start() {
        val server = ServerSocket()
        server.reuseAddress = true
        server.bind(InetSocketAddress(wanted))
        socket = server
        Thread({
            while (!server.isClosed) {
                try {
                    val client = server.accept()
                    pool.execute { serve(client) }
                } catch (_: Exception) {
                    if (server.isClosed) break
                }
            }
        }, "link-server").apply { isDaemon = true }.start()
    }

    fun stop() {
        socket?.close()
        pool.shutdownNow()
    }

    private fun serve(client: Socket) = client.use {
        try {
            client.soTimeout = 5000
            val input = BufferedInputStream(client.getInputStream())
            val first = readLine(input).split(' ')
            if (first.size < 2) return@use
            var length = 0
            var early: String? = null
            while (true) {
                val head = readLine(input)
                if (head.isEmpty()) break
                val value = head.substringAfter(':').trim()
                if (head.startsWith("content-length:", true)) length = value.toIntOrNull() ?: 0
                if (head.startsWith("$CODE_HEADER:", true)) early = value
            }
            val (status, answer) = answer(first[0], first[1], length, early, input)
            val bytes = answer.toString().toByteArray()
            client.getOutputStream().apply {
                write(("HTTP/1.1 $status x\r\nContent-Type: application/json; charset=utf-8\r\n" +
                    "Content-Length: ${bytes.size}\r\nConnection: close\r\n\r\n").toByteArray())
                write(bytes)
                flush()
            }
            // a sender that still writes would otherwise not see the answer
            client.shutdownOutput()
            if (status != 200) runCatching { drain(input) }
        } catch (_: IOException) {
        }
    }

    private fun answer(method: String, path: String, length: Int, early: String?, input: InputStream): Pair<Int, JSONObject> {
        if (method == "GET" && path == "/efelingo") return 200 to JSONObject(about())
        if (method != "POST") return 404 to JSONObject()
        if (length > MOST || length < 0) return 413 to JSONObject()
        if (length > USUAL) {
            val most = when (path) { "/pack" -> MOST; "/screen" -> MOST_PICTURES; else -> 0 }
            if (length > most || early == null) return 413 to JSONObject()
            refuse(early)?.let { return it to JSONObject() }
        }
        val body = try {
            JSONObject(String(readExactly(input, length), Charsets.UTF_8))
        } catch (_: org.json.JSONException) {
            return 400 to JSONObject()
        }
        refuse(body.optString("code"))?.let { return it to JSONObject() }
        return 200 to handle(path, body)
    }

    /** The status for a wrong code; null when it is right. */
    @Synchronized
    private fun refuse(given: String): Int? {
        val now = System.currentTimeMillis()
        if (now < lockedUntil) return 429
        if (given != code()) {
            if (++wrong >= TRIES) {
                lockedUntil = now + lockMs
                lockMs = minOf(2 * lockMs, LONGEST_LOCK_MS)    // guessing all codes would take years
                wrong = 0
            }
            return 403
        }
        wrong = 0
        lockMs = LOCK_MS
        return null
    }

    private fun readLine(input: InputStream): String {
        val text = StringBuilder()
        while (true) {
            val c = input.read()
            if (c < 0 || c == '\n'.code) break
            if (c != '\r'.code) text.append(c.toChar())
            if (text.length > 4096) throw IOException("line too long")
        }
        return text.toString()
    }

    private fun readExactly(input: InputStream, length: Int): ByteArray {
        val bytes = ByteArray(length)
        var at = 0
        while (at < length) {
            val n = input.read(bytes, at, length - at)
            if (n < 0) throw IOException("cut off")
            at += n
        }
        return bytes
    }

    private fun drain(input: InputStream) {
        val rest = ByteArray(8192)
        val end = System.currentTimeMillis() + 2000
        while (System.currentTimeMillis() < end && input.read(rest) >= 0) Unit
    }

    companion object {
        const val USUAL = 64_000
        const val MOST = 12_000_000     // the texts of a whole game
        const val MOST_PICTURES = 4_000_000
        private const val TRIES = 10
        private const val LOCK_MS = 60_000L
        private const val LONGEST_LOCK_MS = 3_600_000L
    }
}

/** Answers "who is there?" in the home network. */
class FindAnswer(private val about: () -> Map<String, Any>) {
    @Volatile private var socket: DatagramSocket? = null

    fun start() {
        val box = try {
            DatagramSocket(null).apply { reuseAddress = true; bind(InetSocketAddress(FIND_PORT)) }
        } catch (_: IOException) {
            return
        }
        socket = box
        Thread({
            val buffer = ByteArray(256)
            while (!box.isClosed) {
                try {
                    val packet = DatagramPacket(buffer, buffer.size)
                    box.receive(packet)
                    if (String(packet.data, 0, packet.length) != FIND_WORD) continue
                    val reply = JSONObject(about()).toString().toByteArray()
                    box.send(DatagramPacket(reply, reply.size, packet.socketAddress))
                } catch (_: IOException) {
                    if (box.isClosed) break
                }
            }
        }, "find-answer").apply { isDaemon = true }.start()
    }

    fun stop() { socket?.close() }
}

data class Found(val address: String, val port: Int, val name: String, val kind: String)

/** Everything called Efelingo in the home network. */
fun findOthers(waitMs: Int = 1500): List<Found> {
    val found = LinkedHashMap<String, Found>()
    DatagramSocket().use { box ->
        box.broadcast = true
        box.soTimeout = 300
        val word = FIND_WORD.toByteArray()
        val end = System.currentTimeMillis() + waitMs
        var asked = 0L
        val buffer = ByteArray(2048)
        while (System.currentTimeMillis() < end) {
            if (System.currentTimeMillis() - asked > 500) {
                asked = System.currentTimeMillis()
                runCatching { box.send(DatagramPacket(word, word.size, InetAddress.getByName("255.255.255.255"), FIND_PORT)) }
            }
            try {
                val packet = DatagramPacket(buffer, buffer.size)
                box.receive(packet)
                val data = JSONObject(String(packet.data, 0, packet.length))
                val address = packet.address.hostAddress ?: continue
                if (data.optString("app") == "Efelingo") {
                    found["$address ${data.optString("kind")}"] = Found(address, data.optInt("port", LINK_PORT), data.optString("name"), data.optString("kind"))
                }
            } catch (_: IOException) {
            } catch (_: org.json.JSONException) {
            }
        }
    }
    return found.values.toList()
}

/** The other Efelingo answered, but with a no. */
class Refused(val status: Int) : IOException("status $status")

/** What the player should know after something was sent to the television. */
fun tvState(answer: JSONObject?, problem: Throwable?): String = when {
    problem is Refused && problem.status == 403 -> "Televizyonun kodu yanlış. Bağlantı sayfasından düzelt."
    problem is Refused && problem.status == 429 -> "Çok fazla yanlış kod yazıldı. Biraz sonra yeniden dene."
    problem != null || answer == null -> "Televizyona ulaşılamadı. Televizyonda bir kez Efelingo'yu aç."
    answer.optBoolean("solo") -> "Televizyondaki Efelingo'da görevi \"Yalnız ekran\" yap."
    answer.optBoolean("waiting") -> "Televizyon bağlı. Televizyonda BAŞLAT'a bas."
    else -> "Çalışıyor, televizyona gönderiyor"
}

/** Sends a question to another Efelingo; throws when it is out of reach or does not know the code. */
fun post(address: String, port: Int, path: String, body: JSONObject, timeoutMs: Int = 2500): JSONObject {
    val c = URL("http://$address:$port$path").openConnection() as HttpURLConnection
    try {
        c.connectTimeout = 1200
        c.readTimeout = timeoutMs
        c.requestMethod = "POST"
        c.doOutput = true
        c.setRequestProperty("Content-Type", "application/json; charset=utf-8")
        c.outputStream.use { it.write(body.toString().toByteArray()) }
        val status = c.responseCode
        if (status != 200) throw Refused(status)
        return JSONObject(c.inputStream.use { it.readBytes().toString(Charsets.UTF_8) })
    } finally {
        c.disconnect()
    }
}

/** The laptop translates with everything it has: patches, Gemini and its own model. */
class LaptopEngine(private val address: String, private val port: Int, private val token: String) : Engine {
    override val name = "Laptop"

    override fun translate(texts: List<String>): List<String?> {
        val answer = post(address, port, "/translate", JSONObject().put("code", token).put("texts", JSONArray(texts)), 6000)
        val list = answer.getJSONArray("texts")
        return texts.indices.map { n -> list.optString(n, "").takeIf { it.isNotBlank() } }
    }
}
