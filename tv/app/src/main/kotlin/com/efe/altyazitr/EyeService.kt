package com.efe.altyazitr

import android.app.Activity
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Color
import android.media.projection.MediaProjection
import android.media.projection.MediaProjectionManager
import android.net.wifi.WifiManager
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.util.DisplayMetrics
import android.util.Log
import android.view.WindowManager
import org.json.JSONArray
import org.json.JSONObject
import java.util.concurrent.ArrayBlockingQueue
import java.util.concurrent.ThreadPoolExecutor
import java.util.concurrent.TimeUnit
import kotlin.math.roundToInt

/** Runs behind the game: reads the screen, translates, writes the Turkish; or shows what others send. */
class EyeService : Service() {
    private lateinit var settings: Settings
    private val ui = Handler(Looper.getMainLooper())
    private var overlay: Overlay? = null
    private var projection: MediaProjection? = null
    private var server: LinkServer? = null
    private var finder: FindAnswer? = null
    private var lock: WifiManager.MulticastLock? = null
    private var device: DeviceEngine? = null
    @Volatile private var running = false
    private var loop: Thread? = null
    @Volatile private var translator: Translator? = null
    @Volatile private var pack = GamePack()
    @Volatile private var conversation = Conversation()
    private val pool = ThreadPoolExecutor(3, 3, 1, TimeUnit.MINUTES, ArrayBlockingQueue(64), ThreadPoolExecutor.DiscardOldestPolicy())
    private val sender = ThreadPoolExecutor(1, 1, 1, TimeUnit.MINUTES, ArrayBlockingQueue(8), ThreadPoolExecutor.DiscardOldestPolicy())
    @Volatile private var lastPicture: Bitmap? = null
    @Volatile private var wholeAsked = false
    private var sentText = ""
    private var forTv = false               // reads for a television
    private var area = Box(0f, 0f, 1f, 1f)  // where the game stands on this screen

    /** What a laptop or phone wants to have on this screen; it stays here while the notebook is open. */
    private class Sent(val turkish: String = "", val english: String = "", val box: Box? = null, val place: Place? = null)
    private var sent = Sent()
    private var pieces: List<Piece<Bitmap>> = emptyList()
    private val shelf = Shelf(::picture)
    private var seen = 0

    private fun now() = System.nanoTime() / 1e9

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        settings = Settings(this)
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            STOP -> { stopSelf(); return START_NOT_STICKY }
            WHOLE -> {
                // the panel of the notifications is still open when it was asked there
                val wait = if (intent.getBooleanExtra("panel", false)) PANEL_MS else 0L
                if (wait > 0) overlay?.showNote("Bildirim panelini kapat, ekran çevrilecek")
                ui.postDelayed({ if (wait > 0) overlay?.showNote(""); wholeAsked = true }, wait)
                return START_NOT_STICKY
            }
        }
        val reads = settings.task != "screen"
        // a screen comes back by itself when the memory was needed for something else
        val after = if (reads) START_NOT_STICKY else START_STICKY
        if (running) return after
        if (!goForeground(reads)) { stopSelf(); return START_NOT_STICKY }
        running = true
        self = this
        // a phone that only reads for the TV shows nothing itself
        overlay = Overlay(this, settings).also { runCatching { it.attach() }.onFailure { e -> Log.w(TAG, "overlay", e) } }
        if (settings.task == "screen") startScreen() else startReading(intent)
        return after
    }

    private fun goForeground(reads: Boolean): Boolean {
        val manager = getSystemService(NotificationManager::class.java)
        manager.createNotificationChannel(NotificationChannel("eye", "Efelingo çalışıyor", NotificationManager.IMPORTANCE_LOW))
        fun pending(code: Int, intent: Intent, service: Boolean) =
            if (service) PendingIntent.getService(this, code, intent, PendingIntent.FLAG_IMMUTABLE)
            else PendingIntent.getActivity(this, code, intent, PendingIntent.FLAG_IMMUTABLE)
        val note = Notification.Builder(this, "eye")
            .setSmallIcon(R.drawable.ic_note)
            .setContentTitle("Efelingo çalışıyor")
            .setContentText(if (reads) "Ekrandaki İngilizce okunuyor" else "Altyazı bekleniyor")
            .setContentIntent(pending(1, Intent(this, MainActivity::class.java), false))
            .apply {
                if (reads) addAction(Notification.Action.Builder(null, "Ekranı çevir",
                    pending(3, Intent(this@EyeService, EyeService::class.java).setAction(WHOLE).putExtra("panel", true), true)).build())
            }
            .addAction(Notification.Action.Builder(null, "Durdur", pending(2, Intent(this, EyeService::class.java).setAction(STOP), true)).build())
            .setOngoing(true).build()
        return try {
            when {
                Build.VERSION.SDK_INT >= 34 -> startForeground(1, note,
                    if (reads) ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION else ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE)
                Build.VERSION.SDK_INT >= 29 && reads -> startForeground(1, note, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION)
                else -> startForeground(1, note)
            }
            true
        } catch (problem: Exception) {
            Log.w(TAG, "foreground", problem)
            tell("Başlatılamadı: ${problem.message}")
            false
        }
    }

    // reading this screen -----------------------------------------------------------------
    private fun startReading(intent: Intent?) {
        val data: Intent? = if (Build.VERSION.SDK_INT >= 33) intent?.getParcelableExtra("data", Intent::class.java)
        else @Suppress("DEPRECATION") intent?.getParcelableExtra("data")
        val got = data?.let { getSystemService(MediaProjectionManager::class.java).getMediaProjection(Activity.RESULT_OK, it) }
        if (got == null) { tell("Ekranı okuma izni verilmedi"); stopSelf(); return }
        projection = got
        forTv = settings.task == "reader"
        sight = Sight()
        album.clear()
        got.registerCallback(object : MediaProjection.Callback() {
            override fun onStop() { ui.post { tell("Ekran okuma durduruldu"); stopSelf() } }
        }, ui)
        val local = DeviceEngine().also { device = it }
        pack = settings.pack()
        chooseEngines()
        tell(PREPARES)
        local.prepare { problem ->
            // what the television answered must not be written over
            if (problem != null) tell("Çeviri dili indirilemedi. İnternete bağlı mısın?")
            else if (status == PREPARES) tell("Çalışıyor")
            if (problem != null) Log.w(TAG, "model", problem)
        }
        openDoor()          // a reader too: the laptop copies the texts of the game to it once
        if (forTv) greetTv()
        loop = Thread({ read(got) }, "eye-loop").apply { start() }
    }

    /** A laptop translates best; without one Gemini, and without that this device. */
    private fun chooseEngines() {
        val engines = mutableListOf<Engine>()
        settings.laptop.takeIf { it.contains(':') && settings.laptopToken.isNotEmpty() }?.let {
            engines += LaptopEngine(it.substringBefore(':'), it.substringAfter(':').toIntOrNull() ?: 0, settings.laptopToken)
        }
        if (settings.geminiKey.isNotEmpty()) engines += GeminiEngine(settings.geminiKey, pack)
        device?.let { engines += it }
        translator = Translator(pack, TextCache(settings.cacheFile), engines)
    }

    private fun read(source: MediaProjection) {
        val reader = Reader()
        var eye: Eye? = null
        try {
            val metrics = DisplayMetrics()
            @Suppress("DEPRECATION")
            getSystemService(WindowManager::class.java).defaultDisplay.getRealMetrics(metrics)
            val (wide, tall) = captureSize(metrics.widthPixels, metrics.heightPixels, if (settings.method == "codec") LINES_CODEC else LINES)
            if (forTv) area = gameArea(wide, tall)
            eye = if (settings.method == "codec") CodecEye(source, wide, tall / 16 * 16, metrics.densityDpi)
            else PlainEye(source, wide, tall, metrics.densityDpi)
            Log.i(TAG, "Yakalama başladı: ${wide}x$tall, yöntem ${settings.method}")
            watch(eye, reader)
        } catch (problem: Exception) {
            Log.e(TAG, "Okuma durdu", problem)
            tell("Okuma durdu: ${problem.message}")
        } finally {
            runCatching { eye?.close() }
            reader.close()
        }
    }

    private fun watch(eye: Eye, reader: Reader) {
        val tracker = TalkTracker()
        val change = ChangeWatch()
        val (top, bottom) = settings.band
        var lines: List<Line> = emptyList()
        var black = 0
        var seenAny = false
        var started = now()
        Thread({ showing(tracker) }, "eye-show").start()
        while (running) {
            val began = now()
            val away = notebook || upright
            if (away) {          // the notebook and the list of programs are no game
                eye.next()?.recycle()
                if (notebook) sight.rest(began) else sight.pause(began)
                black = 0
                change.forget()
                lines = emptyList()
            }
            // a screen that stands still gives no new picture
            val picture = if (away) null else eye.next()?.let(::game) ?: if (wholeAsked) lastPicture else null
            if (picture != null) {
                lastPicture = picture
                seenAny = true
                val dark = isBlack(cells(picture, 0f, 1f))
                if (sight.look(began, dark, picture.width, picture.height)) album.clear()
                album.offer(began) { Bitmap.createScaledBitmap(picture, SMALL_WIDE, SMALL_WIDE * picture.height / picture.width, true) }
                black = if (dark) black + 1 else 0
                if (black == BLACK_PICTURES) {
                    Log.w(TAG, "Görüntü siyah (${settings.method})")
                    tell(if (settings.method == "plain") "Görüntü siyah geliyor. Okuma sayfasından okuma yolunu \"Uyumluluk\" yap."
                    else "Görüntü yine siyah. Bu cihaz oyunu göremiyor, oyunu laptop okumalı.")
                }
                if (wholeAsked) {
                    wholeAsked = false
                    wholeScreen(picture, reader)
                    tracker.clear(now())
                    conversation.clear()
                    continue
                }
                if (change.changed(cells(picture, top, bottom))) {
                    val mine = overlay?.covered
                    lines = reader.read(picture, top, bottom).filter { mine == null || it.box.overlap(mine) < 0.4f }
                    sight.read(reader.lastMs, lines.map { it.text })
                    Log.d(TAG, "okuma ${reader.lastMs} ms | " + lines.joinToString(" / ") { it.text })
                }
            } else if (!seenAny && !away && now() - started > 6) {
                started = now()
                tell("Görüntü gelmiyor. Okuma sayfasından okuma yolunu değiştir.")
            }
            for (talk in tracker.feed(lines, began, reader.slow)) {
                conversation.add(talk)
                ask(talk)
            }
            if (settings.watch) {
                val text = "okuma ${reader.lastMs} ms\n" + lines.joinToString("\n") { it.text }
                ui.post { overlay?.showDebug(text) }
            }
            val took = now() - began
            Thread.sleep((1000 * maxOf(0.12 - took, 0.35 * took)).toLong().coerceIn(20, 600))
        }
    }

    /** It stays on the screen for a moment after it was left. */
    private val notebook get() = front || now() - leftAt < LEAVING

    /** A phone held upright shows no game that could be read. */
    private val upright: Boolean get() {
        val metrics = DisplayMetrics()
        @Suppress("DEPRECATION")
        getSystemService(WindowManager::class.java).defaultDisplay.getRealMetrics(metrics)
        return metrics.heightPixels > metrics.widthPixels
    }

    /** The game without the bars of a long phone, so that its places are right on the television. */
    private fun game(picture: Bitmap): Bitmap {
        if (area.w == 1f && area.h == 1f) return picture
        val cut = Bitmap.createBitmap(picture, (area.x * picture.width).roundToInt(), (area.y * picture.height).roundToInt(),
            (area.w * picture.width).roundToInt(), (area.h * picture.height).roundToInt())
        if (cut !== picture) picture.recycle()
        return cut
    }

    /** The Turkish does not wait for the next reading, which may be a second away. */
    private fun showing(tracker: TalkTracker) {
        val ceilings = ArrayDeque<Pair<Double, Float>>()
        while (running) {
            val at = now()
            if (at >= wholeUntil) {
                val shown = conversation.show(at)
                if (shown != null && shown.shownAt == at) {
                    Log.i(TAG, "GÖSTER ${"%.1f".format(at - shown.bornAt)} sn sonra | ${shown.turkish}")
                }
                // a longer sentence of the last minute keeps its room, so the Turkish stands still
                shown?.let { ceilings += at to it.box.y }
                while (ceilings.isNotEmpty() && at - ceilings.first().first > 60) ceilings.removeFirst()
                show(shown, ceilings.minOfOrNull { it.second }, tracker)
            }
            try { Thread.sleep(80) } catch (_: InterruptedException) { return }
        }
    }

    private fun ask(talk: Talk) {
        val version = talk.version
        val english = pack.fixSpeaker(talk.english)
        val begun = now()
        pool.execute {
            val answer = runCatching { translator?.translate(english) }.getOrNull()
            conversation.answer(talk, answer?.text ?: "", version)
            Log.i(TAG, "KONUŞMA ${answer?.engine ?: "cevap yok"} | ${"%.2f".format(now() - begun)} sn | $english => ${answer?.text ?: "-"}")
        }
    }

    private fun show(talk: Talk?, ceiling: Float?, tracker: TalkTracker) {
        val text = talk?.turkish ?: ""
        tracker.own = text
        if (forTv) {
            sendToTv(talk, text)
        } else {
            ui.post {
                overlay?.setCeiling(ceiling)
                overlay?.show(text, if (settings.english) talk?.english ?: "" else "", talk?.box)
            }
        }
        if (talk != null) last = talk.english to text
    }

    private fun sendToTv(talk: Talk?, turkish: String) {
        if (turkish == sentText) return
        sentText = turkish
        val body = JSONObject().put("english", talk?.english ?: "").put("turkish", turkish)
        talk?.box?.let { b -> body.put("box", JSONArray(listOf(b.x, b.y, b.w, b.h).map { it.toDouble() })) }
        sender.execute { tell(tvState(toTv("/subtitle", body))) }
    }

    private fun toTv(path: String, body: JSONObject): Result<JSONObject> = runCatching {
        post(settings.tv.substringBefore(':'), settings.tv.substringAfter(':', "").toIntOrNull() ?: LINK_PORT, path, body.put("code", settings.tvCode))
    }

    private fun tvState(sent: Result<JSONObject>) = tvState(sent.getOrNull(), sent.exceptionOrNull())

    /** Tells at once whether the television is there; one that waits for its button opens the notebook. */
    private fun greetTv() = sender.execute {
        val sent = toTv("/subtitle", JSONObject().put("hide", true))
        // a language that is still on its way is the more important news
        if (sent.getOrNull()?.optBoolean("waiting") != false || device?.ready == true) tell(tvState(sent))
        if (sent.getOrNull()?.optBoolean("waiting") == true) toTv("/open", JSONObject())
    }

    /** Nobody would take the last words away from the television. */
    private fun leaveTv() {
        if (sentText.isEmpty()) return
        sentText = ""
        Thread { toTv("/subtitle", JSONObject().put("hide", true)) }.start()
    }

    // the whole screen, once --------------------------------------------------------------
    @Volatile private var wholeUntil = 0.0

    private fun wholeScreen(picture: Bitmap, reader: Reader) {
        if (now() < wholeUntil) { endWhole(); return }
        ui.post { overlay?.show(""); overlay?.showNote("Ekran çevriliyor...") }
        val found = reader.read(picture, 0f, 1f).filter { line -> line.text.count(Char::isLetter) >= 3 && !looksTurkish(line.text) }
        val blocks = rows(found)
        val answers = runCatching { translator?.translate(blocks.map { it.text }) }.getOrNull() ?: emptyList()
        val patches = blocks.zip(answers).mapNotNull { (block, answer) ->
            answer?.let { Patch(it.text, block.box.within(area), around(picture, block.box)) }
        }
        Log.i(TAG, "EKRAN ${patches.size}/${blocks.size} yazı")
        ui.post { overlay?.showNote(if (patches.isEmpty()) "Çevrilecek yazı bulunamadı" else ""); overlay?.showPatches(patches) }
        wholeUntil = now() + WHOLE_SECONDS
        val end = wholeUntil
        ui.postDelayed({ if (wholeUntil == end) endWhole() }, (WHOLE_SECONDS * 1000).toLong())
        while (running && now() < wholeUntil) {      // the talk below is covered, so nothing is read meanwhile
            if (wholeAsked) { wholeAsked = false; endWhole() }
            Thread.sleep(80)
        }
    }

    private fun endWhole() {
        wholeUntil = 0.0
        ui.post { overlay?.showPatches(emptyList()); overlay?.showNote("") }
    }

    /** The colour next to a text. */
    private fun around(picture: Bitmap, box: Box): Int {
        val spots = mutableListOf<Int>()
        val y0 = (box.y * picture.height).toInt() - 2
        val y1 = (box.bottom * picture.height).toInt() + 2
        for (n in 0..12) {
            val x = ((box.x + box.w * n / 12) * picture.width).toInt().coerceIn(0, picture.width - 1)
            for (y in listOf(y0, y1)) spots += picture.getPixel(x, y.coerceIn(0, picture.height - 1))
        }
        fun middle(part: (Int) -> Int) = spots.map(part).sorted()[spots.size / 2]
        return Color.rgb(middle(Color::red), middle(Color::green), middle(Color::blue))
    }

    // showing what others send --------------------------------------------------------------
    private fun about() = mapOf("app" to "Efelingo", "kind" to (if (settings.task == "reader") "reader" else "tv"), "name" to settings.deviceName, "port" to LINK_PORT,
        "look" to sight.numbers().joinToString("/"))        // three numbers, no text

    private fun startScreen() {
        if (openDoor()) tell("Laptop bekleniyor. Kod: ${settings.code}")
    }

    /** Whether the player wants to see anything over the game now. */
    private val quiet get() = front || !settings.playing

    private fun refresh() {
        if (settings.task != "screen") return
        val now = if (quiet) Sent() else sent
        overlay?.show(now.turkish, if (settings.english) now.english else "", now.box, now.place)
        overlay?.showPieces(if (quiet || !settings.all) emptyList() else pieces)
    }

    /** Only pictures that fit on this screen; a bad one must not fill the memory. */
    private fun picture(bytes: ByteArray): Bitmap? {
        val size = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeByteArray(bytes, 0, bytes.size, size)
        if (size.outWidth !in 1..WIDEST.toInt() || size.outHeight !in 1..WIDEST.toInt()) return null
        return BitmapFactory.decodeByteArray(bytes, 0, bytes.size)
    }

    /** The laptop connected: the player sees the film and the notebook, BAŞLAT goes back to the game. */
    private fun openNotebook(): Boolean {
        if (!android.provider.Settings.canDrawOverlays(this)) return false      // Android would refuse it
        settings.playing = false
        ui.post {
            refresh()
            runCatching {
                startActivity(Intent(this, MainActivity::class.java).putExtra("open", "film")
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP))
            }.onFailure { Log.w(TAG, "notebook", it) }
        }
        return true
    }

    /** Lets the laptop in: it sends subtitles, texts of a game, or helps to translate. */
    private fun openDoor(): Boolean {
        lock = (applicationContext.getSystemService(Context.WIFI_SERVICE) as WifiManager)
            .createMulticastLock("efelingo").apply { setReferenceCounted(false); acquire() }
        return try {
            server = LinkServer(LINK_PORT, { settings.code }, ::about, ::received).also { it.start() }
            finder = FindAnswer(::about).also { it.start() }
            true
        } catch (problem: Exception) {
            Log.w(TAG, "server", problem)
            if (settings.task == "screen") tell("Ağa bağlanılamadı: ${problem.message}")
            false
        }
    }

    private fun received(path: String, body: JSONObject): JSONObject {
        when (path) {
            "/subtitle" -> {
                if (settings.task != "screen") return JSONObject().put("ok", false).put("solo", true)
                val turkish = if (body.optBoolean("hide")) "" else body.optString("turkish").take(600)
                val english = body.optString("english").take(600)
                if (turkish.isNotEmpty()) last = english to turkish
                // where the English stands on the sender's picture of the game
                val now = Sent(turkish, english, Shelf.box(body.optJSONArray("box")), Place.sent(body.optString("place"), body.optDouble("move", 0.0)))
                ui.post { sent = now; refresh() }
                tell(if (settings.playing) "Çalışıyor" else "Laptop bağlı. BAŞLAT'a bas")
                return JSONObject().put("ok", true).put("waiting", !settings.playing)
            }
            "/screen" -> {       // everything else the laptop translated
                if (settings.task != "screen") return JSONObject().put("ok", false).put("solo", true)
                val all = settings.all
                val (shown, missing) = shelf.take(body.optJSONArray("pieces")?.takeIf { all } ?: JSONArray())
                ui.post { pieces = shown; refresh() }
                if (shown.size != seen) {
                    seen = shown.size
                    Log.i(TAG, "Laptoptan $seen resim")
                }
                return JSONObject().put("ok", true).put("missing", JSONArray(missing)).put("waiting", !settings.playing).put("all", all)
            }
            "/open" -> return JSONObject().put("ok", true).put("opened", settings.task == "screen" && openNotebook())
            "/hello" -> {        // a laptop that may be asked for translations
                val token = body.optString("token")
                val address = "${body.optString("address")}:${body.optInt("port")}"
                // another laptop takes the place only after the old one was removed on this screen
                if (token.length < 16 || settings.laptopToken.isNotEmpty() && settings.laptopToken != token) {
                    tell("Başka bir laptop bağlanmak istedi. Önce Bağlantı sayfasında eskisini sil.")
                    return JSONObject().put("ok", false).put("taken", true)
                }
                settings.laptop = address
                settings.laptopToken = token
                settings.laptopName = body.optString("name").take(40)
                if (translator != null) chooseEngines()
                tell("${settings.laptopName} bağlandı")
            }
            "/pack" -> {
                val data = body.optJSONObject("pack") ?: return JSONObject().put("ok", false)
                val patch = data.optString("patch")
                data.remove("patch")
                val pack = GamePack.parse(data.toString())
                if (pack.game.isEmpty()) return JSONObject().put("ok", false)
                settings.savePack(pack.game, data.toString(), patch)
                if (settings.game.isEmpty()) settings.game = pack.game       // the only game there is
                packsCame++
                val all = pack.size + PatchTexts.parse(patch).size
                if (translator != null && pack.game == settings.game) {
                    this.pack = settings.pack()
                    chooseEngines()
                }
                tell("${pack.game}: $all yazı geldi")
                return JSONObject().put("ok", true).put("lines", all)
            }
            "/note" -> ui.post { overlay?.showNote(body.optString("text").take(120)) }
            else -> return JSONObject().put("ok", false)
        }
        return JSONObject().put("ok", true).put("name", settings.deviceName)
    }

    private fun tell(text: String) {
        status = text
        Log.i(TAG, text)
        ui.post { listener?.invoke(text) }
    }

    override fun onDestroy() {
        running = false
        self = null
        server?.stop()
        finder?.stop()
        lock?.release()
        loop?.join(1500)
        if (forTv) leaveTv()
        projection?.stop()
        overlay?.detach()
        overlay = null
        pool.shutdownNow()
        sender.shutdownNow()
        device?.close()
        status = "Kapalı"
        ui.post { listener?.invoke(status) }
        super.onDestroy()
    }

    companion object {
        const val STOP = "com.efe.altyazitr.STOP"
        const val WHOLE = "com.efe.altyazitr.WHOLE"
        private const val PANEL_MS = 2500L
        private const val PREPARES = "Çeviri dili hazırlanıyor (ilk seferde yaklaşık 30 MB iner)"
        private const val WIDEST = 1920f
        private const val LINES = 1080
        private const val LINES_CODEC = 720
        private const val LEAVING = 1.5
        private const val SMALL_WIDE = 320
        private const val BLACK_PICTURES = 10
        private const val WHOLE_SECONDS = 20.0
        @Volatile var self: EyeService? = null
        /** The notebook is on the screen, so nothing is written over it. */
        @Volatile var front = false
            set(v) {
                if (field && !v) leftAt = System.nanoTime() / 1e9
                field = v
                renew()
            }
        @Volatile private var leftAt = -1e9

        fun renew() { self?.let { it.ui.post { it.refresh() } } }

        /** How many times the laptop sent the texts of a game. */
        @Volatile var packsCame = 0
        @Volatile var sight = Sight()
        /** What was seen last, only to be looked at in the notebook; it is never saved or sent. */
        val album = Album<Bitmap>(5.0, 4)
        @Volatile var status = "Kapalı"
        @Volatile var last: Pair<String, String>? = null
        fun sample(turkish: String, english: String) {
            val service = self ?: return
            service.ui.post { service.overlay?.show(turkish, english, Box(0.3f, 0.84f, 0.4f, 0.05f)) }
            service.ui.postDelayed({ if (service.settings.task == "screen") service.refresh() else service.overlay?.show("") }, 5000)
        }

        var listener: ((String) -> Unit)? = null
        val works get() = self != null
    }
}
