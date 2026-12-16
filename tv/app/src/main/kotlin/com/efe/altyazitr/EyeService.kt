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
import android.os.PowerManager
import android.os.SystemClock
import android.util.DisplayMetrics
import android.util.Log
import android.view.WindowManager
import com.efe.altyazitr.adb.AdbKey
import com.efe.altyazitr.adb.TvOpenResult
import com.efe.altyazitr.adb.TvOpener
import com.efe.altyazitr.local.Glossary
import com.efe.altyazitr.local.PhoneEngine
import com.efe.altyazitr.play.PlayEye
import com.efe.altyazitr.play.PlayStatus
import com.efe.altyazitr.play.PlayStore
import com.efe.altyazitr.play.SessionState
import com.efe.altyazitr.play.StreamSession
import com.efe.altyazitr.play.SubtitleOffTip
import com.efe.altyazitr.steady.LineCleaner
import com.efe.altyazitr.steady.LineTiming
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.io.IOException
import java.util.concurrent.ArrayBlockingQueue
import java.util.concurrent.ThreadPoolExecutor
import java.util.concurrent.TimeUnit
import kotlin.math.roundToInt
import kotlin.math.roundToLong

/** Runs behind the game: reads the screen, translates, writes the Turkish; or shows what others send. */
class EyeService : Service() {
    private lateinit var settings: Settings
    private val ui = Handler(Looper.getMainLooper())
    private var overlay: Overlay? = null
    private var projection: MediaProjection? = null
    private var server: LinkServer? = null
    private var finder: FindAnswer? = null
    private var lock: WifiManager.MulticastLock? = null
    // the PS5's picture: the phone and its Wi-Fi stay awake while it comes
    private var session: StreamSession? = null
    private var awake: PowerManager.WakeLock? = null
    private var wifi: WifiManager.WifiLock? = null
    @Volatile private var ps5Mode = false
    @Volatile private var playState: SessionState? = null
    @Volatile private var tvLine: String? = null
    private val offTip = SubtitleOffTip()
    private var device: DeviceEngine? = null
    @Volatile private var running = false
    private var loop: Thread? = null
    @Volatile private var translator: Translator? = null
    @Volatile private var pack = GamePack()
    @Volatile private var glossary = Glossary.Empty
    /** This device's own translation, the way CouchSubs does it; it keeps the speakers it learned all along. */
    private val phone = PhoneEngine({ text -> device?.machine(text) ?: throw IOException("ML Kit is not there") }, { glossary })
    @Volatile private var conversation = Conversation()
    /** The last lines said in this game, for Gemini only (TalkContext.kt). */
    private val talkContext = TalkContext()
    private val pool = ThreadPoolExecutor(3, 3, 1, TimeUnit.MINUTES, ArrayBlockingQueue(64), ThreadPoolExecutor.DiscardOldestPolicy())
    private val sender = ThreadPoolExecutor(1, 1, 1, TimeUnit.MINUTES, ArrayBlockingQueue(8), ThreadPoolExecutor.DiscardOldestPolicy())
    @Volatile private var lastPicture: Bitmap? = null
    @Volatile private var wholeAsked = false
    /** Her şeyi çevir: the translated texts of the last whole reading, and whether the phone keeps up with it. */
    @Volatile private var livePatches: List<Patch> = emptyList()
    @Volatile private var liveSlow = false
    private val liveWork = ThreadPoolExecutor(1, 1, 1, TimeUnit.MINUTES, ArrayBlockingQueue(1), ThreadPoolExecutor.DiscardOldestPolicy())
    /** A whole reading translated: the screen it was read on, kept in the screen memory if it still stands there. */
    @Volatile private var liveDone: Pair<FloatArray, List<Patch>>? = null
    /** The screens of the game being played that were translated before; only the reading loop's thread uses it. */
    private var screensOf: Pair<String, ScreenMemory>? = null
    /** Bulanık: the PS5's frame blurred, made when the subtitle place changed; it goes with the Turkish. */
    @Volatile private var talkSheet: Blur? = null
    private val blurTalk get() = settings.boxColor == TalkColors.BLUR && settings.style != "paper"
    private var sentText = ""
    /** This run's stamp on every line for a television, and the line said again while it stands (TvLease.kt). */
    @Volatile private var tvRenewal: JSONObject? = null
    private val renewTv = Runnable { renewTv() }
    /** A television's side: the line a phone or laptop sent goes away when its sender is gone. */
    private val leaseKeeper = LeaseKeeper()
    private val leaseCheck = Runnable { checkLease() }
    private var overlaid = ""
    /** The Turkish last put into the lesson book. */
    private var studied = ""
    /** Dublaj: the voice of the spoken lines, and the line it said last. */
    @Volatile private var dubber: Dubber? = null
    private var dubbed: Pair<Talk, String>? = null
    private var forTv = false               // reads for a television
    private var area = Box(0f, 0f, 1f, 1f)  // where the game stands on this screen

    /** What a laptop or phone wants to have on this screen; it stays here while the notebook is open. */
    private class Sent(
        val turkish: String = "", val english: String = "", val box: Box? = null, val place: Place? = null, val look: Look = Look(),
        val behind: Blur? = null,
    )
    private var sent = Sent()
    private var pieces: List<Piece<Bitmap>> = emptyList()
    private val shelf = Shelf(::picture)
    private var seen = 0

    private fun now() = System.nanoTime() / 1e9
    private fun nowMs() = System.nanoTime() / 1_000_000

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
        // the game's picture straight from the PS5, without recording this screen
        val play = reads && intent?.action == PLAY
        // a screen comes back by itself when the memory was needed for something else
        val after = if (reads) START_NOT_STICKY else START_STICKY
        if (running) return after
        if (!goForeground(reads, play)) { stopSelf(); return START_NOT_STICKY }
        running = true
        self = this
        // a phone that only reads for the TV shows nothing itself
        overlay = Overlay(this, settings).also { runCatching { it.attach() }.onFailure { e -> Log.w(TAG, "overlay", e) } }
        if (settings.task == "screen") startScreen() else startReading(intent, play)
        return after
    }

    private fun goForeground(reads: Boolean, play: Boolean): Boolean {
        val manager = getSystemService(NotificationManager::class.java)
        manager.createNotificationChannel(NotificationChannel("eye", "Efelingo çalışıyor", NotificationManager.IMPORTANCE_LOW))
        fun pending(code: Int, intent: Intent, service: Boolean) =
            if (service) PendingIntent.getService(this, code, intent, PendingIntent.FLAG_IMMUTABLE)
            else PendingIntent.getActivity(this, code, intent, PendingIntent.FLAG_IMMUTABLE)
        val note = Notification.Builder(this, "eye")
            .setSmallIcon(R.drawable.ic_note)
            .setContentTitle(if (play) "Efelingo PS5'ten okuyor" else "Efelingo çalışıyor")
            .setContentText(when {
                play -> "Oyundaki İngilizce okunuyor"
                reads -> "Ekrandaki İngilizce okunuyor"
                else -> "Altyazı bekleniyor"
            })
            .setContentIntent(pending(1, Intent(this, MainActivity::class.java), false))
            .apply {
                if (reads) addAction(Notification.Action.Builder(null, "Ekranı çevir",
                    pending(3, Intent(this@EyeService, EyeService::class.java).setAction(WHOLE).putExtra("panel", true), true)).build())
            }
            .addAction(Notification.Action.Builder(null, "Durdur", pending(2, Intent(this, EyeService::class.java).setAction(STOP), true)).build())
            .setOngoing(true).build()
        return try {
            // the PS5's picture records nothing on this phone: no screen recording type, no permission for it
            val records = reads && !play
            when {
                Build.VERSION.SDK_INT >= 34 -> startForeground(1, note,
                    if (records) ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION else ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE)
                Build.VERSION.SDK_INT >= 29 && records -> startForeground(1, note, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION)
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
    private fun startReading(intent: Intent?, play: Boolean) {
        val got = if (play) null else {
            val data: Intent? = if (Build.VERSION.SDK_INT >= 33) intent?.getParcelableExtra("data", Intent::class.java)
            else @Suppress("DEPRECATION") intent?.getParcelableExtra("data")
            data?.let { getSystemService(MediaProjectionManager::class.java).getMediaProjection(Activity.RESULT_OK, it) }
                ?: run { tell("Ekranı okuma izni verilmedi"); stopSelf(); return }
        }
        projection = got
        ps5Mode = play
        forTv = settings.task == "reader"
        sight = Sight()
        album.clear()
        got?.registerCallback(object : MediaProjection.Callback() {
            override fun onStop() { ui.post { tell("Ekran okuma durduruldu"); stopSelf() } }
        }, ui)
        val local = DeviceEngine().also { device = it }
        pack = settings.pack()
        chooseEngines()
        renewDub()
        tell(PREPARES)
        local.prepare { problem ->
            // what the television answered must not be written over
            if (problem != null) tell("Çeviri dili indirilemedi. İnternete bağlı mısın?")
            else if (status == PREPARES) tell("Çalışıyor")
            if (problem != null) Log.w(TAG, "model", problem)
        }
        openDoor()          // a reader too: the laptop copies the texts of the game to it once
        // from the PS5 the television is opened too; the stream never waits for it
        if (forTv) { if (ps5Mode) Thread({ openTv() }, "tv-open").start() else greetTv() }
        loop = Thread({ if (got != null) read(got) else readPs5() }, "eye-loop").apply { start() }
    }

    /** The translator chosen on the Okuma page first, and this device's own after it when that one cannot answer. */
    /** The voice chosen on the Dublaj page now; reading goes on. */
    private fun renewDub() {
        val old = dubber
        dubber = if (settings.dub == DubText.OFF) null else Dubber(this, settings)
        old?.close()
    }

    private fun chooseEngines() {
        talkContext.clear()          // another game, or another start: the talk begins anew
        glossary = Glossary.of(pack)
        val laptop = settings.laptop.takeIf { it.contains(':') && settings.laptopToken.isNotEmpty() }
        val order = engineOrder(settings.translator, laptop != null, settings.geminiKey.isNotEmpty())
        val engines = order.map { name ->
            when (name) {
                "laptop" -> LaptopEngine(laptop!!.substringBefore(':'), laptop.substringAfter(':').toIntOrNull() ?: 0, settings.laptopToken)
                "gemini" -> GeminiEngine(settings.geminiKey, pack)
                else -> if (order.size == 1) phone else unkept(phone)
            }
        }
        translator = Translator(pack, TextCache(File(filesDir, cacheName(settings.translator))), engines)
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

    /** The game's picture straight from the PS5 (Remote Play); the pairing comes from the Bağlantı page. */
    private fun readPs5() {
        val reader = Reader()
        var eye: PlayEye? = null
        try {
            val store = PlayStore(File(filesDir, "play.json"))
            val console = store.console
            val account = store.accountId
            if (console == null || account == null) {
                tell("Önce Bağlantı sayfasında PSN'e gir ve PS5'i eşle")
                return
            }
            area = Box(0f, 0f, 1f, 1f)          // the PS5's picture is the game itself
            val stream = StreamSession(console, account, ::played) { moved -> store.console = moved }
            session = stream
            eye = PlayEye(stream)
            readsPs5 = true
            hold(true)
            stream.start()
            Log.i(TAG, "PS5'ten okuma başladı: $console")
            watch(eye, reader)
        } catch (problem: Exception) {
            Log.e(TAG, "Okuma durdu", problem)
            tell("Okuma durdu: ${problem.message}")
        } finally {
            readsPs5 = false
            streaming = false
            runCatching { eye?.close() }
            hold(false)
            reader.close()
            ui.post { listener?.invoke(status) }     // the notebook lets the screen turn off again
        }
    }

    private fun played(state: SessionState) {
        playState = state
        streaming = state is SessionState.Streaming
        if (state is SessionState.Streaming) offTip.streaming(nowMs()) else offTip.stopped()
        tellPlay()
    }

    /** The PS5's line, with the television's part after it. */
    private fun tellPlay() {
        val state = playState ?: return
        val tip = LIVE_SLOW.takeIf { liveSlow && settings.wholeAlways } ?: SubtitleOffTip.TEXT.takeIf { offTip.shouldTell(nowMs()) }
        val line = PlayStatus.line(state, session?.framesPerSecond ?: 0f, tvLine, tip)
        if (line != status) tell(line)
    }

    /** What the television answered; while the PS5 is read, it follows the PS5's line. */
    private fun tellTv(text: String) {
        if (!ps5Mode) { tell(text); return }
        tvLine = text
        tellPlay()
    }

    /** Partial wake lock and Wi-Fi lock while the PS5's picture comes. */
    @Synchronized
    private fun hold(on: Boolean) {
        runCatching { awake?.release() }
        runCatching { wifi?.release() }
        awake = null
        wifi = null
        if (!on) return
        awake = getSystemService(PowerManager::class.java).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "Efelingo:ps5")
            .apply { setReferenceCounted(false); acquire() }
        // since Android 10 the low latency lock; it works while the screen is on and Efelingo is in front (or small)
        val mode = if (Build.VERSION.SDK_INT >= 29) WifiManager.WIFI_MODE_FULL_LOW_LATENCY
        else @Suppress("DEPRECATION") WifiManager.WIFI_MODE_FULL_HIGH_PERF
        wifi = (applicationContext.getSystemService(Context.WIFI_SERVICE) as WifiManager).createWifiLock(mode, "Efelingo:ps5")
            .apply { setReferenceCounted(false); acquire() }
    }

    private fun watch(eye: Eye, reader: Reader) {
        val tracker = TalkTracker()
        val change = ChangeWatch()
        val live = LiveScreen()
        val whole = ChangeWatch()
        val (top, bottom) = settings.band
        var lines: List<Line> = emptyList()
        var heard: List<Line> = emptyList()     // what the talks are made of: the PS5's lines cleaned as CouchSubs does
        var black = 0
        var seenAny = false
        var started = now()
        // the PS5's picture: its line is told again now and then, its pace is written to the log
        val ps5 = eye is PlayEye
        var paceFrom = now()
        var looks = 0
        var toldAt = 0.0
        Thread({ showing(tracker) }, "eye-show").start()
        while (running) {
            val began = now()
            // the PS5's picture is the game whatever this phone shows
            val away = !ps5 && (notebook || upright)
            if (away) {          // the notebook and the list of programs are no game
                eye.next()?.recycle()
                if (notebook) sight.rest(began) else sight.pause(began)
                black = 0
                change.forget()
                lines = emptyList()
                heard = emptyList()
            }
            // a screen that stands still gives no new picture
            val picture = if (away) null else eye.next()?.let(::game) ?: if (wholeAsked) lastPicture else null
            // a talk of the PS5 is born when its picture was taken, not when it was read
            val frameAt = (eye as? PlayEye)?.takeIf { picture != null }?.let { now() - (SystemClock.elapsedRealtime() - it.lastFrameAtMs) / 1000.0 } ?: began
            if (picture != null) {
                lastPicture = picture
                seenAny = true
                looks++
                val all = cells(picture, 0f, 1f)
                val dark = isBlack(all)
                if (sight.look(began, dark, picture.width, picture.height)) album.clear()
                album.offer(began) { Bitmap.createScaledBitmap(picture, SMALL_WIDE, SMALL_WIDE * picture.height / picture.width, true) }
                black = if (dark) black + 1 else 0
                if (black == BLACK_PICTURES && !ps5) {
                    Log.w(TAG, "Görüntü siyah (${settings.method})")
                    tell(if (settings.method == "plain") "Görüntü siyah geliyor. Okuma sayfasından okuma yolunu \"Uyumluluk\" yap."
                    else "Görüntü yine siyah. Bu cihaz oyunu göremiyor, oyunu laptop okumalı.")
                }
                if (wholeAsked) {
                    wholeAsked = false
                    if (ps5) gameScreen((eye as? PlayEye)?.colourPicture()?.let(::game) ?: picture, reader) else wholeScreen(picture, reader)
                    tracker.clear(now())
                    conversation.clear()
                    continue
                }
                if (change.changed(cells(picture, top, bottom))) {
                    val mine = overlay?.covered
                    lines = reader.read(picture, top, bottom).filter { mine == null || it.box.overlap(mine) < 0.4f }
                    sight.read(reader.lastMs, lines.map { it.text })
                    heard = if (ps5) LineCleaner.clean(lines) else lines
                    Log.d(TAG, "okuma ${reader.lastMs} ms | " + lines.joinToString(" / ") { it.text })
                    if (eye is PlayEye && blurTalk) eye.wantSheet()
                }
                if (eye is PlayEye) talkSheet = eye.sheet
                if (eye is PlayEye && settings.wholeAlways) followLive(eye, picture, all, reader, heard, live, whole, began)
            } else if (!seenAny && !away && !ps5 && now() - started > 6) {
                started = now()
                tell("Görüntü gelmiyor. Okuma sayfasından okuma yolunu değiştir.")
            }
            // without a new picture of the PS5 there is no new look: a second look at the same picture confirms nothing
            if (!ps5 || picture != null) for (talk in tracker.feed(heard, frameAt, ps5 || reader.slow)) {
                conversation.add(talk)
                ask(talk)
                offTip.line(nowMs())
            }
            if (ps5) shareLive(live)
            if (ps5 && began - toldAt >= PLAY_LINE_SECONDS) {
                toldAt = began
                tellPlay()
            }
            if (ps5 && began - paceFrom >= PACE_SECONDS) {
                Log.i(TAG, "PS5 ${"%.0f".format(session?.framesPerSecond ?: 0f)} kare/sn, ${"%.1f".format(looks / (began - paceFrom))} bakış/sn")
                paceFrom = began
                looks = 0
            }
            if (settings.watch) {
                val pace = if (ps5) " · ${"%.0f".format(session?.framesPerSecond ?: 0f)} kare/sn" else ""
                val text = "okuma ${reader.lastMs} ms$pace\n" + lines.joinToString("\n") { it.text }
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
        val speaker = splitSpeaker(english).first
        speaker?.let(phone::noteSpeaker)      // the translator gives the phone only what is said
        val begun = now()
        pool.execute {
            val answer = runCatching { translator?.translate(english, talkContext.lines(listOf(english))) }.getOrNull()
            if (!answer?.text.isNullOrEmpty()) talkContext.add(english)
            conversation.answer(talk, answer?.text ?: "", version)
            answer?.text?.let { dubber?.prepare(it, speaker) }
            Log.i(TAG, "KONUŞMA ${answer?.engine ?: "cevap yok"} | ${"%.2f".format(now() - begun)} sn | $english => ${answer?.text ?: "-"}")
        }
    }

    private fun show(talk: Talk?, ceiling: Float?, tracker: TalkTracker) {
        val text = talk?.turkish ?: ""
        tracker.own = text
        if (forTv) {
            sendToTv(talk, text)
        } else {
            if (talk != null && text.isNotEmpty() && text != overlaid) timed(talk, "screen")
            overlaid = text
            ui.post {
                overlay?.setCeiling(ceiling)
                overlay?.show(text, if (settings.english) talk?.english ?: "" else "", talk?.box, behind = talkSheet.takeIf { blurTalk })
            }
        }
        if (talk != null) last = talk.english to text
        if (talk != null && text.isNotEmpty() && dubbed?.let { it.first === talk && it.second == text } != true) {
            dubbed = talk to text
            dubber?.say(text, splitSpeaker(pack.fixSpeaker(talk.english)).first, talk)
        }
        // only a Turkish that answers the English as it stands now: a line that grew on the screen still shows the
        // Turkish of its start for a moment, and that pair would teach a wrong meaning
        if (talk != null && text.isNotEmpty() && text != studied && talk.answered == talk.version) {
            studied = text
            // the notebook shows the new line's words with their meanings
            runCatching { if (LessonBook.of(this).record(talk.english, text, settings.game)) ui.post { listener?.invoke(status) } }
        }
    }

    private fun sendToTv(talk: Talk?, turkish: String) {
        if (turkish == sentText) return
        sentText = turkish
        val body = subtitle(talk?.english ?: "", turkish, talk?.box)
        keepOnTv(body, turkish)
        val shown = talk?.takeIf { turkish.isNotEmpty() }
        sender.execute {
            val sent = toTv("/subtitle", body)
            if (shown != null && sent.isSuccess) timed(shown, "tv")
            tellTv(tvState(sent))
        }
    }

    /** A shown line is said again every RENEW_SECONDS, so the television knows this phone is still there. */
    private fun keepOnTv(body: JSONObject, turkish: String) {
        tvRenewal = if (turkish.isEmpty()) null else JSONObject(body.toString()).put("renew", true)
        ui.removeCallbacks(renewTv)
        if (tvRenewal != null) ui.postDelayed(renewTv, (RENEW_SECONDS * 1000).toLong())
    }

    private fun renewTv() {
        val line = tvRenewal ?: return
        // a slow television: what waits to be sent says it anyway, renewals must not pile up
        if (sender.queue.isEmpty()) sender.execute { toTv("/subtitle", JSONObject(line.toString())) }
        ui.postDelayed(renewTv, (RENEW_SECONDS * 1000).toLong())
    }

    /** The sender of the line on this television said nothing for its whole lease: the line goes. */
    private fun checkLease() {
        if (leaseKeeper.expired(now())) {
            sent = Sent()
            refresh()
            Log.i(TAG, "TV: gönderen sustu, altyazı kalktı")
        } else {
            leaseKeeper.left(now())?.let { ui.postDelayed(leaseCheck, (it * 1000).toLong() + 20) }
        }
    }

    /** A line for the television, with the place and look chosen on this phone's Görünüm page. */
    private fun subtitle(english: String, turkish: String, box: Box?): JSONObject {
        val place = settings.placeNow
        val body = JSONObject().put("english", english).put("turkish", turkish).put("place", place.kind).put("move", place.move.toDouble())
        box?.let { b -> body.put("box", JSONArray(listOf(b.x, b.y, b.w, b.h).map { it.toDouble() })) }
        if (blurTalk) talkSheet?.let { body.put("sheet", it.encode()).put("sw", it.width) }
        return Look(settings.size, settings.style, settings.english, settings.textColor, settings.nameColor, settings.boxColor).into(body)
    }

    /** From the picture the English was first seen in to the screen that shows its Turkish. */
    private fun timed(talk: Talk, screen: String) {
        val ms = ((now() - talk.bornAt) * 1000).roundToLong()
        timing.add(ms)
        Log.i(TAG, "line $ms ms frame→$screen")
    }

    private fun toTv(path: String, body: JSONObject): Result<JSONObject> = runCatching {
        if (path == "/subtitle") tvStamp.stamp(body)
        post(settings.tv.substringBefore(':'), settings.tv.substringAfter(':', "").toIntOrNull() ?: LINK_PORT, path, body.put("code", settings.tvCode))
    }

    private fun tvState(sent: Result<JSONObject>) = tvState(sent.getOrNull(), sent.exceptionOrNull())

    /** Tells at once whether the television is there; one that waits for its button opens the notebook. */
    private fun greetTv() = sender.execute {
        val sent = toTv("/subtitle", JSONObject().put("hide", true))
        // a language that is still on its way is the more important news
        if (sent.getOrNull()?.optBoolean("waiting") != false || device?.ready == true) tellTv(tvState(sent))
        if (sent.getOrNull()?.optBoolean("waiting") == true) toTv("/open", JSONObject())
    }

    /**
     * Efelingo on the television: one that already runs and was started is left alone; otherwise the television's
     * network debugging opens it and it presses its own BAŞLAT. Without network debugging the old way stays.
     */
    private fun openTv() {
        val asked = toTv("/subtitle", JSONObject().put("hide", true))
        val answer = asked.getOrNull()
        if (answer?.optBoolean("solo") == true) { tellTv(tvState(asked)); return }
        if (answer != null && !answer.optBoolean("waiting")) { tellTv(TvOpenResult.OPENED.turkish); return }
        val result = runCatching {
            TvOpener.open(settings.tv.substringBefore(':'), AdbKey(File(filesDir, "adb")), { tellTv(TvOpenResult.WAITING_APPROVAL.turkish) })
        }.getOrDefault(TvOpenResult.FAILED)
        Log.i(TAG, "TV: $result")
        if (result != TvOpenResult.OPENED && answer != null) {
            // the television's Efelingo runs but waits: its notebook opens for its BAŞLAT
            tellTv(tvState(asked))
            toTv("/open", JSONObject())
        } else {
            tellTv(result.turkish)
        }
    }

    /** Nobody would take the last words away from the television. */
    private fun leaveTv() {
        tvRenewal = null
        ui.removeCallbacks(renewTv)
        if (sentText.isEmpty()) return
        sentText = ""
        Thread { toTv("/subtitle", JSONObject().put("hide", true)) }.start()
    }

    // the whole screen, once --------------------------------------------------------------
    @Volatile private var wholeUntil = 0.0
    /** How many screens the phone sent; an older one does not take a newer away. */
    @Volatile private var patchesShown = 0

    private fun wholeScreen(picture: Bitmap, reader: Reader) {
        if (now() < wholeUntil) { endWhole(); return }
        ui.post { overlay?.show(""); overlay?.showNote("Ekran çevriliyor...") }
        val found = reader.read(picture, 0f, 1f).filter { line -> line.text.count(Char::isLetter) >= 3 && !looksTurkish(line.text) }
        val blocks = blocks(found)
        val pixels = pixelsOf(picture)
        val answers = runCatching { translator?.translate(blocks.map { it.text }) }.getOrNull() ?: emptyList()
        val patches = blocks.zip(answers).mapNotNull { (block, answer) ->
            answer?.let { patchFor(picture, pixels, block, it.text).copy(box = block.box.within(area), lineHeight = block.lineHeight * area.h) }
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

    /**
     * The PS5's picture, once, asked on this phone: every English text on it is translated and the picture is shown
     * with the Turkish on it on the phone (Ekranı çevir), and on the television in Okuyucu. Only the texts are
     * translated; the picture never leaves the phone and is not saved.
     */
    private fun gameScreen(picture: Bitmap, reader: Reader) {
        // a reading that fails still shows the picture: the phone is not left waiting and the subtitles go on
        val (patches, count) = try {
            readScreen(picture, reader)
        } catch (error: Exception) {
            if (error is InterruptedException) Thread.currentThread().interrupt()
            Log.w(TAG, "EKRAN (PS5) okunamadı", error)
            emptyList<Patch>() to 0
        }
        Log.i(TAG, "EKRAN (PS5) ${patches.size}/$count yazı")
        screen = runCatching { GameScreen(picture.copy(Bitmap.Config.ARGB_8888, false), patches, count) }.getOrNull() ?: return
        screens++
        if (forTv) {
            val body = JSONObject().put("patches", Patches.toJson(patches)).put("seconds", WHOLE_SECONDS)
            sender.execute { toTv("/patches", body) }
        }
        ui.post { listener?.invoke(status) }
    }

    /**
     * Her şeyi çevir, once a picture: a translation that came back is remembered when its screen still stands there;
     * a changed screen is read again, and one seen before gets its Turkish at once, before the reading.
     */
    private fun followLive(eye: PlayEye, picture: Bitmap, all: FloatArray, reader: Reader, talks: List<Line>, live: LiveScreen, whole: ChangeWatch, began: Double) {
        liveDone?.let { (read, patches) ->
            liveDone = null
            // the file is written on another thread: the reading loop does not wait for it
            if (ScreenMemory.alike(ScreenMemory.print(read), ScreenMemory.print(all))) screens().let { memory -> pool.execute { memory.keep(read, patches) } }
        }
        if (!live.ready(began) || !whole.changed(all)) return
        screens().find(all)?.let { known ->
            livePatches = known
            Log.d(TAG, "HER ŞEY bilinen ekran, ${known.size} yazı")
        }
        readLive(eye, picture, all, reader, talks, live)
    }

    /** Her şeyi çevir: the whole picture is read on this thread, its texts are translated on their own. */
    private fun readLive(eye: PlayEye, picture: Bitmap, all: FloatArray, reader: Reader, talks: List<Line>, live: LiveScreen) {
        val began = SystemClock.elapsedRealtime()
        // the game's colours, to put the Turkish on the English's own background; without them a plain box
        val coloured = runCatching { eye.colourPicture(COLOUR_WAIT_MS)?.let(::game) }.getOrNull()
        val seen = try {
            val sheet = coloured ?: picture
            // the colours around each text are taken now: the next frame writes over this picture
            val blocks = live.texts(reader.read(sheet, 0f, 1f), talks)
            val pixels = if (coloured != null && blocks.isNotEmpty()) pixelsOf(sheet) else null
            blocks.map { block ->
                if (pixels != null) patchFor(sheet, pixels, block) else Patch("", block.box, around(sheet, block.box), block.text, lineHeight = block.lineHeight)
            }
        } catch (error: Exception) {
            if (error is InterruptedException) Thread.currentThread().interrupt()
            Log.w(TAG, "HER ŞEY okunamadı", error)
            emptyList()
        }
        val ms = SystemClock.elapsedRealtime() - began
        live.read(now(), ms)
        liveSlow = live.slow
        Log.d(TAG, "HER ŞEY ${seen.size} yazı, $ms ms" + if (coloured == null) " (renksiz)" else "")
        val read = all.copyOf()
        liveWork.execute {
            val answers = runCatching { translator?.translate(seen.map { it.english }) }.getOrNull() ?: emptyList()
            val patches = seen.zip(answers).mapNotNull { (patch, answer) -> answer?.text?.takeIf { it.isNotBlank() }?.let { patch.copy(turkish = it) } }
            livePatches = patches
            liveDone = read to patches
        }
    }

    /** The screens of the game being played: one file a game, on this phone only. */
    private fun screens(): ScreenMemory {
        val game = settings.game
        screensOf?.takeIf { it.first == game }?.let { return it.second }
        return ScreenMemory(File(File(filesDir, "screens"), ScreenMemory.fileName(game))).also { screensOf = game to it }
    }

    /**
     * A text of the screen where its English stands: the game around it blurred (the English goes under the blur),
     * the colours over and under it, and its letters' colour. [pixels] are [picture]'s, taken once for all its texts.
     */
    private fun patchFor(picture: Bitmap, pixels: IntArray, block: Block, turkish: String = ""): Patch {
        val width = picture.width
        val height = picture.height
        val pixel = { x: Int, y: Int -> pixels[y * width + x] }
        val (top, bottom) = Backdrop.edges(pixel, width, height, block.box)
        val ink = Backdrop.ink(pixel, width, height, block.box, top, bottom)
        val place = Blur.around(block.box, block.lineHeight)
        val (cols, rows) = Blur.cells(place, block.lineHeight, width, height)
        val blur = Blur.of(pixels, width, height, place, cols, rows)
        return Patch(turkish, block.box, around(picture, block.box), block.text, top, bottom, ink, block.lineHeight, blur)
    }

    private fun pixelsOf(picture: Bitmap) = IntArray(picture.width * picture.height).also {
        picture.getPixels(it, 0, picture.width, 0, 0, picture.width, picture.height)
    }

    /** The texts of Her şeyi çevir go where the Turkish goes: to the television, or over this phone's screen. */
    private fun shareLive(live: LiveScreen) {
        if (!settings.wholeAlways) livePatches = emptyList()
        val patches = livePatches
        if (!live.send(now(), patches)) return
        if (forTv) {
            val body = JSONObject().put("patches", Patches.toJson(patches)).put("seconds", LiveScreen.HOLD).put("live", true)
            sender.execute { toTv("/patches", body) }
        } else {
            ui.post { overlay?.showPatches(patches, live = true) }
        }
    }

    private fun readScreen(picture: Bitmap, reader: Reader): Pair<List<Patch>, Int> {
        val found = reader.read(picture, 0f, 1f).filter { line -> line.text.count(Char::isLetter) >= 3 && !looksTurkish(line.text) }
        val blocks = blocks(found)
        val pixels = pixelsOf(picture)
        val answers = runCatching { translator?.translate(blocks.map { it.text }) }.getOrNull() ?: emptyList()
        val patches = blocks.zip(answers).mapNotNull { (block, answer) ->
            answer?.takeIf { it.text.isNotBlank() }?.let { patchFor(picture, pixels, block, it.text) }
        }
        return patches to blocks.size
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
        overlay?.show(now.turkish, now.english, now.box, now.place, now.look, now.behind)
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
                // a late message, or another sender's renewal or hiding while the owner's line stands (TvLease.kt)
                if (!leaseKeeper.take(body, now())) return JSONObject().put("ok", true).put("late", true).put("waiting", !settings.playing)
                ui.post { ui.removeCallbacks(leaseCheck); checkLease() }
                // the same line said again only keeps it standing
                if (body.optBoolean("renew") && body.optString("turkish").take(600) == sent.turkish && sent.turkish.isNotEmpty())
                    return JSONObject().put("ok", true).put("waiting", !settings.playing)
                val turkish = if (body.optBoolean("hide")) "" else body.optString("turkish").take(600)
                val english = body.optString("english").take(600)
                if (turkish.isNotEmpty()) last = english to turkish
                // where the English stands on the sender's picture of the game
                val behind = Blur.decode(body.optInt("sw"), body.optString("sheet").takeIf { body.has("sheet") }, Blur.SHEET_WIDE, Blur.SHEET_TALL)
                val now = Sent(turkish, english, Shelf.box(body.optJSONArray("box")), Place.sent(body.optString("place"), body.optDouble("move", 0.0)),
                    Look.from(body), behind)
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
            "/patches" -> {      // the phone translated the whole screen of the PS5 (Ekranı çevir)
                if (settings.task != "screen") return JSONObject().put("ok", false).put("solo", true)
                val patches = Patches.from(body.optJSONArray("patches"))
                val seconds = body.optDouble("seconds", WHOLE_SECONDS).coerceIn(1.0, 60.0)
                val shownAt = ++patchesShown
                val live = body.optBoolean("live")         // Her şeyi çevir: the talk stays under them
                ui.post { overlay?.showPatches(patches, live) }
                if (patches.isNotEmpty()) ui.postDelayed({ if (patchesShown == shownAt) overlay?.showPatches(emptyList()) }, (seconds * 1000).toLong())
                return JSONObject().put("ok", true)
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
        ui.removeCallbacks(renewTv)
        ui.removeCallbacks(leaseCheck)
        running = false
        self = null
        server?.stop()
        finder?.stop()
        lock?.release()
        loop?.join(1500)
        if (forTv) leaveTv()
        projection?.stop()
        session = null
        hold(false)
        overlay?.detach()
        overlay = null
        pool.shutdownNow()
        sender.shutdownNow()
        device?.close()
        dubber?.close()
        dubber = null
        status = "Kapalı"
        ui.post { listener?.invoke(status) }
        super.onDestroy()
    }

    companion object {
        /** This phone as a sender to the television: one for the whole run, so a restart of reading keeps its order. */
        private val tvStamp = LeaseStamp()
        const val STOP = "com.efe.altyazitr.STOP"
        const val WHOLE = "com.efe.altyazitr.WHOLE"
        /** Reading the game's picture straight from the PS5; no screen recording is asked for. */
        const val PLAY = "com.efe.altyazitr.PLAY"
        private const val PLAY_LINE_SECONDS = 10.0
        private const val PACE_SECONDS = 30.0
        private const val PANEL_MS = 2500L
        private const val PREPARES = "Çeviri dili hazırlanıyor (ilk seferde yaklaşık 30 MB iner)"
        private const val WIDEST = 1920f
        private const val LINES = 1080
        private const val LINES_CODEC = 720
        private const val LEAVING = 1.5
        private const val SMALL_WIDE = 320
        private const val BLACK_PICTURES = 10
        private const val WHOLE_SECONDS = 20.0
        /** How long Her şeyi çevir waits for a frame with its colours; without them the reading goes on in gray. */
        private const val COLOUR_WAIT_MS = 150L
        private const val LIVE_SLOW = "Her şeyi çevir bu telefonu yoruyor. Yavaşsa Başla'da \"Basınca\" seç."
        @Volatile var self: EyeService? = null
        /** The PS5's picture is being read: the app keeps a small window when it is left. */
        @Volatile var readsPs5 = false
        /** The PS5's picture is coming in now. */
        @Volatile var streaming = false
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
        /** The PS5's picture last translated as a whole, for the phone's Ekranı çevir screen; [screens] counts them. */
        @Volatile var screen: GameScreen? = null
        @Volatile var screens = 0

        /** Ekranı çevir on the phone: the next picture of the PS5 is translated as a whole. */
        fun translateScreen(): Boolean {
            val service = self ?: return false
            if (!readsPs5) return false
            service.wholeAsked = true
            return true
        }

        /** The phone's Ekranı çevir screen was closed: the television takes the texts away too. */
        fun hideScreenOnTv() {
            val service = self ?: return
            if (!service.forTv) return
            service.sender.execute { service.toTv("/patches", JSONObject().put("patches", JSONArray())) }
        }

        /** Picture to screen of the last lines, for the Okuma page (the phone has no adb to read the log). */
        val timing = LineTiming()
        fun sample(turkish: String, english: String) {
            val service = self ?: return
            service.ui.post { service.overlay?.show(turkish, english, Box(0.3f, 0.84f, 0.4f, 0.05f)) }
            service.ui.postDelayed({ if (service.settings.task == "screen") service.refresh() else service.overlay?.show("") }, 5000)
        }

        /** Görünüm, while this phone reads for a television: a sample with the look just chosen; empty hides it. */
        fun preview(turkish: String, english: String, box: Box?) {
            val service = self ?: return
            if (!service.forTv) return
            service.sentText = turkish
            val body = service.subtitle(english, turkish, box)
            service.keepOnTv(body, turkish)
            service.sender.execute { service.toTv("/subtitle", body) }
        }

        var listener: ((String) -> Unit)? = null
        val works get() = self != null

        /** The Dublaj page changed: the voice changes while reading goes on. */
        fun dubChanged() { self?.renewDub() }
    }
}
