package com.efe.altyazitr

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.app.PictureInPictureParams
import android.content.ActivityNotFoundException
import android.content.Intent
import android.content.pm.PackageManager
import android.content.res.Configuration
import android.graphics.Color
import android.media.projection.MediaProjectionConfig
import android.media.tv.TvContract
import android.media.projection.MediaProjectionManager
import android.net.Uri
import android.os.Build
import android.os.SystemClock
import android.os.Bundle
import android.text.InputType
import android.util.Rational
import android.view.Gravity
import android.view.KeyEvent
import android.view.View
import android.view.ViewGroup
import android.view.WindowInsets
import android.view.WindowManager
import android.window.OnBackInvokedCallback
import android.window.OnBackInvokedDispatcher
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.TextView
import android.widget.Toast
import com.efe.altyazitr.play.Consoles
import com.efe.altyazitr.play.NativeBridge
import com.efe.altyazitr.play.PlayStore
import com.efe.altyazitr.play.Psn
import com.efe.altyazitr.play.PsnLoginActivity
import com.efe.altyazitr.play.RegistrationException
import com.efe.altyazitr.play.RegistrationFailure
import com.efe.altyazitr.play.SetupSteps
import com.efe.altyazitr.steady.ReadPlausibility
import java.io.File
import java.net.Inet4Address
import java.net.NetworkInterface
import kotlin.concurrent.thread

class MainActivity : Activity() {
    private lateinit var settings: Settings
    private lateinit var book: NotebookView
    private var film: FilmView? = null
    private lateinit var root: FrameLayout
    private var learning = false
    /** Öğren's "Defter ve ayarlar" is open. */
    private var learnMore = false
    private val play by lazy { PlayStore(File(filesDir, "play.json")) }
    /** In the small window only the status line is shown. */
    private var small: TextView? = null
    private val dimmer = ScreenDimmer()
    private var curtain: Curtain? = null
    private var sawStreaming = false
    /** The Görünüm page's full screen, while it is open. */
    private var placer: Placer? = null
    /** Ekranı çevir's full screen, while it is open; [screenAsked] while a translation is awaited. */
    private var screenView: ScreenView? = null
    private var screenAsked = false
    private var screensSeen = 0
    /** The Öğren page's full screen, while it is open. */
    private var lesson: LessonView? = null
    private var picker: GamePicker? = null
    /** Turkish meanings of the game's words, from the teacher or the translator on the phone; made when first needed. */
    private var dictionary: Dictionary? = null
    /** Android 13+: the back gesture lights the darkened screen or closes the Görünüm screen (an OnBackInvokedCallback, kept untyped for older phones). */
    private var backCatcher: Any? = null

    override fun onCreate(saved: Bundle?) {
        super.onCreate(saved)
        settings = Settings(this)
        if (settings.geminiCheck == GeminiCheck.CHECKING) settings.geminiCheck = ""   // a try cut off when the app was closed
        book = NotebookView(this, pages(), { HelpText.note(EyeService.status, isScreen && playing()) }, ::lastTalk, ::playing, ::toggle, ::canDim, ::dimNow,
            ::lastWords, if (isTelevision) null else ({ openLesson(quizFirst = false) }),
            { !isTelevision && EyeService.works && EyeService.readsPs5 }, ::translateScreen, { screenAsked }, AppVersion.of(this))
        root = FrameLayout(this).apply { setBackgroundColor(FilmView.DESK) }
        root.addView(book, ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
        setContentView(root)
        book.requestFocus()
        if (saved == null) playFilm()
        if (!isTelevision && settings.remind) Reminder.schedule(this, true)     // set again: Android forgets it after a restart
        when (intent.getStringExtra("open")) {
            "start" -> book.post { if (!playing()) toggle() }
            "demo" -> startActivity(Intent(this, DemoActivity::class.java))
            "quiz" -> book.post { openLesson(quizFirst = true) }
        }
        intent.getIntExtra("page", -1).takeIf { it >= 0 }?.let { film?.let(root::removeView); film = null; book.openPage(it) }
    }

    /** Opened again, from the list of programs or because the laptop connected. */
    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        if (intent.action == Intent.ACTION_MAIN || intent.getStringExtra("open") == "film") playFilm()
        // the phone opened Efelingo here while it waited in the background: BAŞLAT is pressed as on a first opening
        if (intent.getStringExtra("open") == "start") book.post { if (!playing()) toggle() }
        if (intent.getStringExtra("open") == "quiz") book.post { openLesson(quizFirst = true) }
    }

    private fun playFilm() {
        if (film != null) return
        film = FilmView.make(this) { film?.let(root::removeView); film = null; book.alpha = 0f; book.animate().alpha(1f).duration = 350; book.requestFocus() }
            ?.also { root.addView(it, ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT) }
    }

    /** A screen that shows what others send waits for them as long as it can. */
    private val isScreen get() = settings.task == "screen"
    private fun playing() = EyeService.works && (!isScreen || settings.playing)

    private fun waitForLaptop() {
        if (!isScreen || EyeService.works || !android.provider.Settings.canDrawOverlays(this)) return
        settings.playing = false
        startForegroundService(Intent(this, EyeService::class.java))
        soon()
    }

    override fun onResume() {
        super.onResume()
        EyeService.front = true
        waitForLaptop()
        EyeService.listener = { updateScreen(); screenCame(); book.invalidate() }
        screensSeen = EyeService.screens
        // a picture that came while the app was away does not darken the screen on return
        sawStreaming = EyeService.streaming
        updateScreen()
        book.invalidate()
        hideBars()
    }

    override fun onDestroy() {
        dictionary?.close()
        dictionary = null
        tester?.second?.close()
        tester = null
        super.onDestroy()
    }

    override fun onPause() {
        wake(stopped = false)
        EyeService.listener = null
        EyeService.front = false
        super.onPause()
    }

    /** Like CouchSubs, the app stays in a small window while the PS5's picture is read, so Android keeps it in front. */
    override fun onUserLeaveHint() {
        super.onUserLeaveHint()
        if (!EyeService.readsPs5 || !packageManager.hasSystemFeature(PackageManager.FEATURE_PICTURE_IN_PICTURE)) return
        runCatching { enterPictureInPictureMode(PictureInPictureParams.Builder().setAspectRatio(Rational(16, 9)).build()) }
            .onFailure { android.util.Log.w(TAG, "small window", it) }
    }

    override fun onPictureInPictureModeChanged(inSmallWindow: Boolean, config: Configuration) {
        super.onPictureInPictureModeChanged(inSmallWindow, config)
        small?.let(root::removeView)
        small = null
        if (!inSmallWindow) return
        val line = TextView(this).apply {
            setBackgroundColor(FilmView.DESK)
            setTextColor(Color.WHITE)
            textSize = 13f
            gravity = Gravity.CENTER
            setPadding(12, 12, 12, 12)
        }
        small = line
        root.addView(line, ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
        // paused in the small window: the line is asked for, not told
        fun refresh() {
            if (small !== line) return
            line.text = "Efelingo\n" + EyeService.status
            line.postDelayed(::refresh, 1000)
        }
        refresh()
    }

    private fun hideBars() {
        if (Build.VERSION.SDK_INT >= 30) window.insetsController?.hide(WindowInsets.Type.systemBars())
        else @Suppress("DEPRECATION") {
            window.decorView.systemUiVisibility = View.SYSTEM_UI_FLAG_FULLSCREEN or View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
        }
    }

    /**
     * A screen that turns off stops the app and its fast Wi-Fi, and the PS5 drops; so while the PS5 is read it
     * stays on, and in "Okuyucu" it turns black when the first picture comes (Başla › Başlayınca karart).
     */
    private fun updateScreen() {
        val reading = ScreenDimmer.keepOn(EyeService.works, EyeService.readsPs5)
        if (reading) window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        else window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        if (!reading) {
            wake(stopped = true)
            sawStreaming = false
            return
        }
        val streaming = EyeService.streaming
        if (streaming && !sawStreaming && placer == null && lesson == null && screenView == null && picker == null && dimmer.streamingStarted(settings.dimOnStart, canDim(), window.attributes.screenBrightness)) darken()
        sawStreaming = streaming
    }

    private fun canDim() = ScreenDimmer.allowed(EyeService.works, EyeService.readsPs5, settings.task)

    private fun dimNow() {
        if (dimmer.dim(window.attributes.screenBrightness, canDim())) darken()
    }

    private fun darken() {
        window.attributes = window.attributes.apply { screenBrightness = ScreenDimmer.DIMMED_BRIGHTNESS }
        hideBars()
        curtain?.let(root::removeView)
        curtain = Curtain(this, dimmer.hintSpot) { wake(stopped = false) }.also {
            root.addView(it, ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
            it.requestFocus()
        }
        catchBack()
        android.util.Log.i(TAG, "Ekran karartıldı")
    }

    /** Lights the darkened screen; [stopped]: the reading ended, so the next start darkens it again. */
    private fun wake(stopped: Boolean) {
        val brightness = dimmer.wake(stopped) ?: return
        window.attributes = window.attributes.apply { screenBrightness = brightness }
        curtain?.let(root::removeView)
        curtain = null
        catchBack()
        (screenView ?: picker ?: placer ?: lesson ?: book).requestFocus()
        book.invalidate()
        android.util.Log.i(TAG, "Ekran açıldı")
    }

    /** On Android 13+ the back gesture comes as a callback; it is held only while a black or Görünüm screen is open. */
    private fun catchBack() {
        if (Build.VERSION.SDK_INT < 33) return
        val wanted = curtain != null || placer != null || lesson != null || screenView != null || picker != null
        if (wanted == (backCatcher != null)) return
        if (wanted) {
            val back = OnBackInvokedCallback {
                when {
                    curtain != null -> wake(stopped = false)
                    screenView != null -> closeScreen()
                    picker != null -> closePicker()
                    placer != null -> closePlacer()
                    else -> closeLesson()
                }
            }
            onBackInvokedDispatcher.registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT, back)
            backCatcher = back
        } else {
            (backCatcher as? OnBackInvokedCallback)?.let(onBackInvokedDispatcher::unregisterOnBackInvokedCallback)
            backCatcher = null
        }
    }

    // Görünüm: where the Turkish stands and how big it is ------------------------------------
    private fun openPlacer() {
        if (placer != null) return
        placer = Placer(this, settings, isTelevision, ::previewLook, ::closePlacer).also {
            root.addView(it, ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
            it.requestFocus()
        }
        catchBack()
        previewLook()
    }

    /** The Görünüm page's sample: the Turkish in the chosen colours over a made-up evening game. */
    private fun drawSample(c: android.graphics.Canvas, area: android.graphics.RectF) {
        drawScene(c, area)
        // the letters stand a fifth of the strip tall: the strip is the middle of a much taller television
        val tall = area.height() * 0.19f / 0.040f
        val frame = android.graphics.RectF(area.left, area.centerY() - tall / 2, area.right, area.centerY() + tall / 2)
        val style = TalkPainter.Style(100, settings.style == "paper", settings.english, settings.textColor, settings.nameColor, settings.boxColor)
        val behind = if (settings.boxColor == TalkColors.BLUR && settings.style != "paper") Behind(sceneBlur(area), area) else null
        TalkPainter.draw(c, frame, Placing.SAMPLE_TURKISH, Placing.SAMPLE_ENGLISH_TEXT, null, Place("fixed", 0.5f), null, style, behind)
    }

    /** The drawn game of the sample, small and blurred: what Bulanık shows behind the Turkish. */
    private var sceneBlur: Pair<Int, Blur>? = null

    private fun sceneBlur(area: android.graphics.RectF): Blur {
        val wide = 96
        val tall = (wide * area.height() / area.width()).toInt().coerceIn(6, 96)
        sceneBlur?.takeIf { it.first == tall }?.let { return it.second }
        val picture = android.graphics.Bitmap.createBitmap(wide, tall, android.graphics.Bitmap.Config.ARGB_8888)
        drawScene(android.graphics.Canvas(picture), android.graphics.RectF(0f, 0f, wide.toFloat(), tall.toFloat()))
        val pixels = IntArray(wide * tall).also { picture.getPixels(it, 0, wide, 0, 0, wide, tall) }
        picture.recycle()
        return Blur.of(pixels, wide, tall, Box(0f, 0f, 1f, 1f), wide / 2, maxOf(3, tall / 2)).also { sceneBlur = tall to it }
    }

    private fun drawScene(c: android.graphics.Canvas, area: android.graphics.RectF) {
        val sky = android.graphics.LinearGradient(0f, area.top, 0f, area.bottom,
            intArrayOf(Color.parseColor("#6f86ad"), Color.parseColor("#d8ae7e"), Color.parseColor("#41513f")), floatArrayOf(0f, 0.55f, 1f),
            android.graphics.Shader.TileMode.CLAMP)
        c.drawRect(area, android.graphics.Paint().apply { shader = sky })
        val hills = android.graphics.Path().apply {
            moveTo(area.left, area.bottom)
            lineTo(area.left, area.top + area.height() * 0.62f)
            quadTo(area.left + area.width() * 0.22f, area.top + area.height() * 0.38f, area.left + area.width() * 0.45f, area.top + area.height() * 0.6f)
            quadTo(area.left + area.width() * 0.72f, area.top + area.height() * 0.8f, area.right, area.top + area.height() * 0.48f)
            lineTo(area.right, area.bottom)
            close()
        }
        c.drawPath(hills, Sketch.fill(Color.parseColor("#2f3b2e")))
    }

    /** While this phone reads for a television, the television shows the sample too. */
    private fun previewLook() = EyeService.preview(Placing.SAMPLE_TURKISH, Placing.SAMPLE_ENGLISH_TEXT, Placing.SAMPLE_ENGLISH)

    private fun closePlacer() {
        val open = placer ?: return
        root.removeView(open)
        placer = null
        catchBack()
        EyeService.preview("", "", null)
        book.requestFocus()
        book.invalidate()
    }

    // Oyun: the game whose names and terms the translation keeps --------------------------
    private fun openPicker() {
        if (picker != null) return
        val packs = runCatching { settings.packs() }.getOrElse { emptyList() }
        picker = GamePicker(this, packs, settings.game, isTelevision, { game ->
            if (game != settings.game) { settings.game = game; stopIfWorks() }
        }, ::closePicker).also {
            root.addView(it, ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
            it.requestFocus()
        }
        catchBack()
    }

    private fun closePicker() {
        val open = picker ?: return
        root.removeView(open)
        picker = null
        catchBack()
        book.requestFocus()
        book.invalidate()
    }

    // Ekranı çevir: the PS5's whole picture with the Turkish on it ----------------------------
    private fun translateScreen() {
        if (screenAsked) return
        if (!EyeService.translateScreen()) { toast("Önce BAŞLAT'a bas, PS5'in görüntüsü gelsin"); return }
        screenAsked = true
        book.invalidate()
        // a PS5 that sends no new picture is not waited for forever
        book.postDelayed({ if (screenAsked) { screenAsked = false; toast("PS5'ten görüntü gelmedi, yeniden dene"); book.invalidate() } }, 25_000)
    }

    /** A translated screen came: it opens, or the open one shows it. */
    private fun screenCame() {
        if (EyeService.screens == screensSeen) return
        screensSeen = EyeService.screens
        val shot = EyeService.screen ?: return
        screenAsked = false
        screenView?.let { it.show(shot); return }
        if (curtain != null) wake(stopped = false)
        screenView = ScreenView(this, shot, { if (!EyeService.translateScreen()) toast("Okuma durdu") }, ::closeScreen).also {
            root.addView(it, ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
            it.requestFocus()
        }
        catchBack()
    }

    private fun closeScreen() {
        val open = screenView ?: return
        root.removeView(open)
        screenView = null
        catchBack()
        EyeService.hideScreenOnTv()
        EyeService.screen = null        // the picture is not kept
        book.requestFocus()
        book.invalidate()
    }

    // Öğren: the game's lines word by word, and the words asked as flash cards ----------------
    private fun words(): Dictionary = dictionary ?: Dictionary(LessonBook.of(this), ::teacher, { EyeService.works && lesson == null }) {
        lesson?.refresh()
        book.invalidate()
    }.also { dictionary = it }

    /** The English teacher, when it is chosen for the meanings and there is a Gemini key. */
    private fun teacher(): GeminiTeacher? =
        if (teacherOn()) GeminiTeacher(settings.geminiKey, settings.game) else null

    private fun teacherOn() = settings.meanings == "gemini" && settings.geminiKey.isNotEmpty()

    /** The teacher is chosen only with a key: without one, the key window comes first and Vazgeç keeps the phone. */
    private fun chooseMeanings(choice: String) {
        if (choice == "gemini" && settings.geminiKey.isEmpty()) {
            askGeminiKey { settings.meanings = "gemini"; book.invalidate() }
            return
        }
        settings.meanings = choice
        book.invalidate()
    }

    private fun openLesson(quizFirst: Boolean) {
        if (lesson != null || isTelevision) return
        lesson = LessonView(this, LessonBook.of(this), words(), Progress.of(this), quizFirst, ::closeLesson, ::offerReminder,
            { closeLesson(); returnToGame() }).also {
            root.addView(it, ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
            it.requestFocus()
        }
        catchBack()
    }

    private fun closeLesson() {
        val open = lesson ?: return
        root.removeView(open)
        lesson = null
        catchBack()
        book.requestFocus()
        book.invalidate()
    }

    /** The last talk; after a restart, the last line of the lesson book. */
    private fun lastTalk(): Pair<String, String>? =
        EyeService.last ?: if (isTelevision) null else LessonBook.of(this).lines().lastOrNull()?.let { it.english to it.turkish }

    /** The words to learn of the last line, the less common first, with their meanings in it; missing ones are looked up. */
    private fun lastWords(english: String): List<Pair<String, String?>> {
        if (isTelevision) return emptyList()
        val keys = (LessonBook.fresh(english) + LessonBook.keys(english)).distinct().take(4)
        val book = LessonBook.of(this)
        val line = book.lineOf(english)
        if (line != null && !line.checked) words().study(listOf(line))
        else if (book.missing(keys).isNotEmpty()) words().want(keys)
        return keys.map { it to (line?.let { l -> book.meaningIn(l, it) } ?: book.meaning(it)) }
    }

    /** The words heard most that are not the most common ones, with their meanings. */
    private fun frequentWords(): String {
        val book = LessonBook.of(this)
        val top = book.frequent(60).filter { it.first !in ReadPlausibility.COMMON }.take(8)
        if (top.isEmpty()) return "Oyun oynadıkça en çok geçen kelimeler burada görünür."
        words().want(top.map { it.first })
        return "En çok geçenler: " + top.joinToString(", ") { (word, _) -> book.meaning(word)?.let { "$word ($it)" } ?: word }
    }

    /** The evening reminder; Android 13 and later ask whether Efelingo may show it. */
    private fun remind(on: Boolean) {
        settings.remind = on
        settings.remindAsked = true
        Reminder.schedule(this, on)
        if (on && Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED)
            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), ASK_REMIND)
        toast(if (on) "Hedefin tamam değilse akşam 8'de hatırlatırım" else "Hatırlatma kapalı")
    }

    /** Asked once, the first time the day's goal is met while the evening reminder is off. */
    private fun offerReminder() {
        if (!Reminder.offer(settings.remind, settings.remindAsked)) return
        settings.remindAsked = true
        AlertDialog.Builder(this)
            .setTitle("Serin başladı")
            .setMessage("Serini korumak için her akşam 8'de hatırlatayım mı? O günün hedefini bitirdiysen hiçbir şey demem. Öğren sayfasından istediğin zaman kapatabilirsin.")
            .setPositiveButton("Hatırlat") { _, _ -> remind(true); book.invalidate() }
            .setNegativeButton("Gerek yok", null).show()
    }

    private fun clearLessons() {
        AlertDialog.Builder(this).setMessage("Öğren defterindeki bütün cümleler, kelimeler, seri, puanlar ve rozetler silinsin mi? Geri alınamaz.")
            .setPositiveButton("Sil") { _, _ ->
                LessonBook.of(this).clear(); Progress.of(this).clear(); StreakWidget.update(this); toast("Defter silindi"); book.invalidate()
            }
            .setNegativeButton("Vazgeç", null).show()
    }

    /** Phones whose home screen lets an app put a box on it; others add it by holding the home screen. */
    private fun canPinStreak(): Boolean = !isTelevision &&
        runCatching { getSystemService(android.appwidget.AppWidgetManager::class.java)?.isRequestPinAppWidgetSupported == true }.getOrDefault(false)

    private fun pinStreak() {
        val manager = getSystemService(android.appwidget.AppWidgetManager::class.java) ?: return
        val asked = runCatching { manager.requestPinAppWidget(android.content.ComponentName(this, StreakWidget::class.java), null, null) }.getOrDefault(false)
        if (!asked) toast("Ana ekranda boş bir yere basılı tut › Widget'lar › Efelingo")
    }

    private fun badgeStats(): Badges.Stats =
        LessonBook.of(this).tally().let { Badges.Stats(Progress.of(this).today().best, it.learned, it.words) }

    /** The badges, one line for each kind: earned ones in gold, the ones to come in pencil. */
    private fun drawBadges(c: android.graphics.Canvas, area: android.graphics.RectF) {
        val u = area.height() / BADGE_ROWS
        val stats = badgeStats()
        val shown = Badges.shown(stats, Progress.of(this).badges()).map { it.id }.toSet()
        c.drawColor(Sketch.PAPER)
        val names = mapOf(Badges.Kind.STREAK to "Seri", Badges.Kind.LEARNED to "Öğrenilen", Badges.Kind.MET to "Oyunda")
        Badges.Kind.values().forEachIndexed { row, kind ->
            val mid = area.top + (row * 10 + 5.5f) * u
            val label = android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG).apply { typeface = Sketch.hand; textSize = 2.8f * u; color = Sketch.PENCIL }
            Sketch.write(c, names.getValue(kind), area.left + 2 * u, mid + u, label)
            Badges.ALL.filter { it.kind == kind }.forEachIndexed { n, badge ->
                val have = badge.id in shown
                val x = area.left + 22 * u + n * 11 * u
                val ring = android.graphics.RectF(x - 4.2f * u, mid - 4.2f * u, x + 4.2f * u, mid + 4.2f * u)
                if (have) c.drawOval(ring, Sketch.fill(Sketch.GOLD))
                c.drawPath(Sketch.ring(ring, n + row * 7), Sketch.pen(if (have) Sketch.PENCIL else Sketch.FAINT, (if (have) 0.35f else 0.2f) * u))
                val mark = android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG).apply {
                    typeface = Sketch.title; textSize = (if (badge.mark.length > 3) 2.4f else 3.2f) * u
                    color = if (have) Sketch.BLUE else Sketch.FAINT
                }
                Sketch.write(c, badge.mark, x - Sketch.measure(mark, badge.mark) / 2, mid + 1.1f * u, mark)
            }
        }
    }

    /** The words with a meaning go to a file the person picks; nothing leaves the phone otherwise. */
    private fun exportAnki() {
        val ask = Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("text/plain")
            .putExtra(Intent.EXTRA_TITLE, "efelingo-kelimeler.txt")
        try {
            @Suppress("DEPRECATION") startActivityForResult(ask, ASK_ANKI)
        } catch (_: ActivityNotFoundException) {
            say("Bu cihazda dosya kaydetme penceresi açılmadı.")
        }
    }

    private fun ankiAnswered(result: Int, data: Intent?) {
        val place = data?.data
        if (result != RESULT_OK || place == null) return
        val text = AnkiFile.write(LessonBook.of(this).cards())
        Thread {
            val written = runCatching { contentResolver.openOutputStream(place)?.use { it.write(text.toByteArray(Charsets.UTF_8)) } != null }
                .getOrDefault(false)
            runOnUiThread { toast(if (written) "Kaydedildi. Anki'de İçe aktar ile bu dosyayı aç." else "Dosya yazılamadı.") }
        }.start()
    }

    /** The translation memory, counted now and then off the screen's thread. */
    @Volatile private var memoryCount: MemoryFiles.Tally? = null
    private var memoryCountAt = 0L

    private fun memoryLine(): String {
        val now = SystemClock.elapsedRealtime()
        if (memoryCountAt == 0L || now - memoryCountAt > 5000) {
            memoryCountAt = now
            Thread { memoryCount = MemoryFiles.tally(filesDir); runOnUiThread { book.invalidate() } }.start()
        }
        val count = memoryCount ?: return "Hafıza sayılıyor..."
        if (count.translations == 0 && count.screens == 0) return "Hafıza boş. Çevrilen her yazı bu cihazda saklanır, bir daha anında gelir."
        return "Hafızada yaklaşık ${count.translations} çeviri ve ${count.screens} ekran var. Hepsi bu cihazda; aynısı bir daha anında gelir."
    }

    private fun clearMemory() {
        AlertDialog.Builder(this).setMessage("Hafızadaki bütün çeviriler ve ekranlar silinsin mi? Öğren defteri kalır. Geri alınamaz.")
            .setPositiveButton("Sil") { _, _ ->
                stopIfWorks()
                MemoryFiles.clear(filesDir)
                memoryCount = MemoryFiles.Tally(0, 0)
                memoryCountAt = SystemClock.elapsedRealtime()
                toast("Hafıza silindi")
                book.invalidate()
            }
            .setNegativeButton("Vazgeç", null).show()
    }

    override fun dispatchKeyEvent(event: KeyEvent): Boolean {
        film?.let { if (event.action == KeyEvent.ACTION_DOWN) it.skip(); return true }
        // while dark, a key (the back key too, on older Androids) lights the screen; the volume keys still work
        if (curtain != null && event.keyCode !in VOLUME) {
            if (event.action == KeyEvent.ACTION_UP) wake(stopped = false)
            return true
        }
        screenView?.let { if (it.key(event)) return true }
        picker?.let { if (it.key(event)) return true }
        placer?.let { if (it.key(event)) return true }
        lesson?.let { if (it.key(event)) return true }
        if (learning && event.action == KeyEvent.ACTION_DOWN) {
            learning = false
            settings.key = if (event.keyCode in FIXED) 0 else event.keyCode
            toast(if (settings.key == 0) "Bu tuş kullanılamaz, başka bir tuş seç" else "Tuş seçildi: ${keyName()}")
            book.invalidate()
            return true
        }
        return super.dispatchKeyEvent(event)
    }

    private fun keyName() = if (settings.key == 0) "seçilmedi" else KeyEvent.keyCodeToString(settings.key).removePrefix("KEYCODE_").replace('_', ' ')

    private fun address(): String = runCatching {
        NetworkInterface.getNetworkInterfaces().asSequence().filter { it.isUp && !it.isLoopback }
            .flatMap { it.inetAddresses.asSequence() }.filterIsInstance<Inet4Address>().firstOrNull { it.isSiteLocalAddress }?.hostAddress
    }.getOrNull() ?: "ağa bağlı değil"

    private fun keysOn(): Boolean = (android.provider.Settings.Secure.getString(contentResolver, android.provider.Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES) ?: "")
        .contains(packageName)

    /**
     * The phone has a page for each thing; the television, a screen that receives, only two: its code and state
     * ("Bağlan"), and every other setting it has in one "Diğer ayarlar" page, none of them taken away.
     */
    private fun pages(): List<Page> = if (isTelevision) televisionPages() else listOf(
        Page("Başla", "Başla", startRows()),
        Page("Öğren", "Oyundan İngilizce", learnRows()),
        Page("Görünüm", "Altyazının görünüşü", lookRows()),
        Page("Dublaj", "Türkçe seslendirme", dubRows()),
        Page("Okuma", "Okuma ve çeviri", readRows()),
        Page("Bağlantı", "Laptop ve telefon", linkRows()),
        Page("Yardım", "Yardım", helpRows()),
    )

    private fun televisionPages(): List<Page> = listOf(
        Page("Bağlan", "Bu ekran", listOf(
            Row.Info { "Laptopta ya da telefonda bu kodu yaz:" }.onlyWhen { isScreen },
            Row.Drawing(24f) { c, area -> drawCode(c, area) }.onlyWhen { isScreen },
            Row.Info { TvHome.address(address()) }.onlyWhen { isScreen },
            Row.Info { TvHome.state(settings.task, playing(), settings.laptopName) },
            Row.Action(TvHome.MORE, { "görev, görünüm, dublaj, okuma, tuş" }) { book.openPage(TvHome.MORE) })),
        Page(TvHome.MORE, TvHome.MORE, listOf<Row>(Row.Heading("Görev ve oyun")) + startRows() +
            Row.Heading("Görünüm") + lookRows() + Row.Heading("Dublaj") + dubRows() +
            Row.Heading("Okuma ve çeviri") + readRows() + Row.Heading("Bağlantı") + linkRows() +
            Row.Heading("Yardım") + helpRows()),
    )

    /** The television's code, a box for each digit, big enough to be read from the sofa. */
    private fun drawCode(c: android.graphics.Canvas, area: android.graphics.RectF) {
        val digits = TvHome.digits(settings.code)
        val gap = area.height() * 0.1f
        val tall = area.height() - 2 * gap
        val wide = if (digits.size == 1) area.width() - 2 * gap else minOf(tall * 0.8f, (area.width() - gap * (digits.size + 1)) / digits.size)
        val p = android.text.TextPaint(android.graphics.Paint.ANTI_ALIAS_FLAG).apply {
            typeface = Sketch.title; textSize = tall * 0.7f; color = Sketch.BLUE; isFakeBoldText = true
        }
        while (digits.size == 1 && Sketch.measure(p, digits[0]) > wide * 0.9f && p.textSize > 4f) p.textSize *= 0.9f
        var x = area.centerX() - (digits.size * wide + (digits.size - 1) * gap) / 2
        digits.forEachIndexed { n, digit ->
            val box = android.graphics.RectF(x, area.top + gap, x + wide, area.bottom - gap)
            c.drawRoundRect(box, gap / 2, gap / 2, Sketch.fill(Color.WHITE))
            c.drawPath(Sketch.box(box, n + 3, gap * 0.1f), Sketch.pen(Sketch.BLUE, gap * 0.25f))
            Sketch.write(c, digit, box.centerX() - Sketch.measure(p, digit) / 2, box.centerY() - (p.ascent() + p.descent()) / 2, p)
            x += wide + gap
        }
    }

    private fun startRows(): List<Row> = listOfNotNull(
        Row.Choice("Görev", listOf("solo" to "Tek başına", "screen" to "Yalnız ekran", "reader" to "Okuyucu"), { settings.task }) { settings.task = it; stopIfWorks() },
        Row.Info { "İlk kez: şu adımları sırayla yap. Sonra yalnız BAŞLAT'a basılır." }.onlyWhen { settingUp },
        Row.Action("PSN'e gir (ikinci hesap)", { stepValue(1) }) { signInToPsn() }.onlyWhen { settingUp },
        Row.Info { "Sony'nin sayfası açılır. Şifreni oraya sen yazarsın, Efelingo görmez." }.onlyWhen { settingUp && setupStep() == 1 },
        Row.Action("PS5 kodunu yaz", { stepValue(2) }) { pairPs5() }.onlyWhen { settingUp },
        Row.Info { "PS5'te ikinci hesapla: Ayarlar › Sistem › Uzaktan Oynatma › Cihaz Bağla. Ekrandaki 8 haneli kodu yaz." }
            .onlyWhen { settingUp && setupStep() == 2 },
        Row.Action("TV'yi seç", { stepValue(3) }) { chooseTv() }.onlyWhen { settingUp && settings.task == "reader" },
        Row.Info { "Aynı ağdaki TV aranır. Sonra TV'nin ekranındaki 4 rakamı yaz." }.onlyWhen { settingUp && setupStep() == 3 },
        if (isTelevision) null else Row.Info {
            when (settings.task) {
                "screen" -> "Oyunu laptop ya da telefon okur, Türkçesi burada çıkar. Laptopta Bağlan'a bas, sonra burada BAŞLAT'a bas: oyuna dönülür.\nBu ekranın kodu: ${settings.code}     Adresi: ${address().replace(".", " . ")}"
                "reader" -> if (EyeService.works) EyeService.sight.text(readsPs5)
                else "Bu cihaz oyunu okur, Türkçesini televizyona gönderir. Önce Bağlantı sayfasından televizyonu seç."
                else -> if (readsPs5) "Bu cihaz oyunu doğrudan PS5'ten okur ve Türkçesini bu ekrana yazar."
                else "Bu cihaz ekrandaki İngilizceyi kendisi okur ve Türkçesini üstüne yazar. PS Remote Play bu cihazda açık olmalı."
            }
        }.onlyWhen { !settingUp },
        Row.Pictures("Son görülenler (yalnız bu cihazda)") { if (settings.task == "reader") EyeService.album.all() else emptyList() }
            .onlyWhen { !settingUp },
        if (isTelevision) null else Row.Choice("Başlayınca karart", listOf("yes" to "Açık", "no" to "Kapalı"), { if (settings.dimOnStart) "yes" else "no" }) { settings.dimOnStart = it == "yes" }
            .onlyWhen { settings.task == "reader" && readsPs5 },
        if (isTelevision) null else Row.Info { "PS5'ten görüntü gelince bu ekran kararır, okuma ve çeviri sürer. Dokununca açılır." }
            .onlyWhen { settings.task == "reader" && readsPs5 && settings.dimOnStart },
        if (!isTelevision) null else Row.Choice("Her şeyi çevir", listOf("yes" to "Açık", "no" to "Kapalı"), { if (settings.all) "yes" else "no" }) { changeAll(it == "yes") },
        Row.Action("Oyun", { settings.game.ifEmpty { "Her oyun" } }) { openPicker() },
        if (isTelevision) null else Row.Choice("Her şeyi çevir", listOf("press" to "Basınca", "always" to "Her zaman"), { if (settings.wholeAlways) "always" else "press" }) {
            settings.wholeAlways = it == "always"
            toast(if (settings.wholeAlways) "Menüler ve ekrandaki bütün yazılar kendiliğinden çevrilecek" else "Ekranın tamamı yalnız Ekranı çevir'e basınca çevrilir")
        }.onlyWhen { readsPs5 },
        Row.Info { "Menüler, görevler, ekrandaki bütün yazılar kendiliğinden çevrilir; altyazı da sürer. Telefon yetişemezse \"Basınca\"ya dön." }
            .onlyWhen { readsPs5 && settings.wholeAlways },
        // the scene is read by recording the screen, which the Google Play build never does
        Row.Action("Deneme sahnesi", { "oyunsuz dene: önce BAŞLAT" }) { startActivity(Intent(this, DemoActivity::class.java)) }.onlyWhen { canRecord },
        // Örnek altyazı stands on the Görünüm rows, which the television has on the same Diğer ayarlar page
    )

    /**
     * Öğren, the phone's only: today first, then Kısa pratik and Oyuna dön; reading the book, the week and the badges
     * under them; the goal, the reminder, the meanings and the rest folded under "Defter ve ayarlar".
     */
    private fun learnRows(): List<Row> = listOf(
        Row.Info { "Oyunda geçen her cümle bu telefondaki bir deftere yazılır; her kelimenin Türkçesi altında durur." }
            .onlyWhen { LessonBook.of(this).tally().lines == 0 },
        Row.Info { LearnText.today(Progress.of(this).today()) },
        Row.Action("Kısa pratik", { LearnText.practice(LessonBook.of(this).tally().learned) }) { openLesson(quizFirst = true) },
        Row.Action("Oyuna dön", { if (playing()) "çeviri açık" else "önce BAŞLAT" }) { returnToGame() },
        Row.Action("Kelime kelime oku", { LessonBook.of(this).tally().let { "${it.lines} cümle, ${it.words} kelime" } }) { openLesson(quizFirst = false) },
        Row.Info { LearnText.week(Progress.of(this).week(), LessonBook.of(this).newWords(System.currentTimeMillis() - 7 * 86_400_000L)) },
        Row.Info { LearnText.badges(badgeStats(), Progress.of(this).badges()) },
        Row.Drawing(BADGE_ROWS) { c, area -> drawBadges(c, area) },
        Row.Info { LearnText.TEACHER_ON }.onlyWhen { !learnMore && teacherOn() },
        Row.Action("Defter ve ayarlar", { if (learnMore) "gizle" else "hedef, hatırlatma, anlamlar, Anki" }) { learnMore = !learnMore; book.invalidate() },
        Row.Choice("Günlük hedef", Progress.GOALS.map { "$it" to "$it kelime" }, { "${Progress.of(this).goal}" }) {
            Progress.of(this).goal = it.toInt()
            StreakWidget.update(this)
        }.onlyWhen { learnMore },
        Row.Choice("Hatırlatma", listOf("off" to "Kapalı", "on" to "Akşam 8'de"), { if (settings.remind) "on" else "off" }) { remind(it == "on") }
            .onlyWhen { learnMore },
        Row.Choice("Kelime anlamları", listOf("gemini" to "Gemini öğretmen", "phone" to "Telefon"), { if (teacherOn()) "gemini" else "phone" }) {
            chooseMeanings(it)
        }.onlyWhen { learnMore },
        Row.Info { LearnText.meanings(teacherOn()) }.onlyWhen { learnMore },
        Row.Action("Ana ekrana ekle", { "seri kutusu" }) { pinStreak() }.onlyWhen { learnMore && canPinStreak() },
        Row.Info { "Seri kutusu ana ekranda serini ve bugünkü hedefini gösterir; dokununca kelime sınavı açılır." }
            .onlyWhen { learnMore && canPinStreak() },
        Row.Info { frequentWords() }.onlyWhen { learnMore },
        Row.Action("Anki'ye aktar", { "${LessonBook.of(this).known()} kelime, dosyaya" }) { exportAnki() }
            .onlyWhen { learnMore && LessonBook.of(this).known() > 0 },
        Row.Info { "Anlamı bulunan kelimeler geçtikleri cümleyle bir dosyaya yazılır; Anki'de İçe aktar ile açılır." }
            .onlyWhen { learnMore && LessonBook.of(this).known() > 0 },
        Row.Action("Defteri sil") { clearLessons() }.onlyWhen { learnMore && LessonBook.of(this).tally().lines > 0 },
    )

    private fun lookRows(): List<Row> = listOf(
        Row.Action("Yeri ve boyu", { Placing.label(settings.placeNow.kind, settings.size) }) { openPlacer() },
        Row.Info {
            if (isTelevision) "Açılan resimde oklarla Türkçe yazının yerini ve boyunu seç."
            else "Açılan televizyon resminde Türkçe yazıyı parmağınla kaydır, iki parmakla büyüt." +
                (if (settings.task == "reader") " Okurken televizyona da gider." else "")
        },
        Row.Choice("Arka plan", TalkColors.BACKS, { TalkColors.back(settings.style, settings.boxColor) }) {
            if (it == TalkColors.PAPER) settings.style = "paper" else { settings.style = "soft"; settings.boxColor = it }
        },
        Row.Choice("Yazı rengi", TalkColors.TEXTS, { settings.textColor }) { settings.textColor = it }.onlyWhen { settings.style != "paper" },
        Row.Choice("İsim rengi", TalkColors.NAMES, { settings.nameColor }) { settings.nameColor = it }.onlyWhen { settings.style != "paper" },
        Row.Choice("İngilizcesi de", listOf("no" to "Görünmesin", "yes" to "Altına yazılsın"), { if (settings.english) "yes" else "no" }) { settings.english = it == "yes" },
        Row.Drawing(17f) { c, area -> drawSample(c, area) },
        Row.Action("Örnek altyazı") { sample() }
    )

    private fun dubRows(): List<Row> = listOf(
        Row.Info { dubIntro() },
        Row.Choice("Dublaj", listOf(DubText.OFF to "Kapalı", DubText.DEVICE to "Cihazın sesi", DubText.GOOGLE to "Google sesi"),
            { settings.dub }) { chooseDub(it) },
        Row.Info { dubNote() }.onlyWhen { settings.dub != DubText.OFF },
        Row.Action("Gemini anahtarı", { GeminiCheck.label(settings.geminiKey.isNotEmpty(), settings.geminiCheck) }) { geminiKeyWindow(dubKeySaved) }
            .onlyWhen { settings.dub == DubText.GOOGLE },
        Row.Action("Türkçe ses", { "ayarı aç" }) { open("com.android.settings.TTS_SETTINGS") }
            .onlyWhen { settings.dub == DubText.DEVICE && DeviceVoice.found in setOf("online", "missing", "broken") },
        Row.Choice("Hız", listOf("normal" to "Normal", "fast" to "Hızlı", "faster" to "Çok hızlı"), { settings.dubSpeed }) {
            settings.dubSpeed = it
            EyeService.dubChanged()
        }.onlyWhen { settings.dub != DubText.OFF },
        Row.Choice("Karakterler", listOf("many" to "Ayrı sesler", "one" to "Tek ses"), { settings.dubVoices }) {
            settings.dubVoices = it
            EyeService.dubChanged()
        }.onlyWhen { settings.dub != DubText.OFF },
        Row.Action("Sesi dene", { "örnek bir cümle" }) { trySample() }.onlyWhen { settings.dub != DubText.OFF }
    )

    private fun readRows(): List<Row> = listOfNotNull(
        if (isTelevision || !NativeBridge.available || !canRecord) null
        else Row.Choice("Görüntü", listOf("ps5" to "PS5'ten", "screen" to "Ekrandan oku"), { settings.source }) { settings.source = it; stopIfWorks() },
        Row.Choice("Okunan yer", listOf("low" to "Alt yarı", "lower" to "Alt şerit", "wide" to "Geniş"), { settings.area }) { settings.area = it; stopIfWorks() },
        Row.Choice("Okuma yolu", listOf("plain" to "Normal", "codec" to "Uyumluluk"), { settings.method }) { settings.method = it; stopIfWorks() }.onlyWhen { !readsPs5 },
        Row.Info { "Görüntü siyah gelirse Uyumluluk'u seç." }.onlyWhen { !readsPs5 },
        Row.Info { if (isScreen) "" else EyeService.sight.text(readsPs5) },
        if (isTelevision) null else Row.Info { EyeService.timing.text() },
        Row.Choice("Ne okudu", listOf("no" to "Gösterme", "yes" to "Köşede göster"), { if (settings.watch) "yes" else "no" }) { settings.watch = it == "yes" },
        if (!isTelevision) null else Row.Action("Ekranı çevirme tuşu", { if (learning) "şimdi bir tuşa bas..." else keyName() + if (settings.key != 0 && !keysOn()) " (izin gerekli)" else "" }) { learning = true },
        if (!isTelevision) null else Row.Action("Tuş izni", { if (keysOn()) "verildi" else "ayarı aç" }) { open(android.provider.Settings.ACTION_ACCESSIBILITY_SETTINGS) },
        Row.Choice("Çevirici", listOf("phone" to (if (isTelevision) "Bu cihazda" else "Telefonda (hızlı)"), "gemini" to "Gemini", "laptop" to "Laptop"),
            { settings.translator }) { chooseTranslator(it) },
        Row.Action("Gemini anahtarı", { GeminiCheck.label(settings.geminiKey.isNotEmpty(), settings.geminiCheck) }) { geminiKeyWindow() }
            .onlyWhen { settings.translator == "gemini" },
        Row.Info { "Gemini ya da laptop cevap veremezse bu cihaz kendisi çevirir." },
        Row.Info { memoryLine() },
        Row.Action("Hafızayı sil") { clearMemory() }.onlyWhen { memoryCount?.let { it.translations + it.screens > 0 } == true }
    )

    private fun linkRows(): List<Row> = listOfNotNull(
        if (isTelevision) null else Row.Info { "PS5 bağlantısı: " + if (NativeBridge.available) "hazır" else "bu yapıda yok" },
        if (isTelevision || !NativeBridge.available) null
        else Row.Action("PS5 eşlemesini sil", { play.describe() }) { forgetPs5() }.onlyWhen { play.accountId != null || play.console != null },
        if (isTelevision) null else Row.Info { "Bu ekranın kodu: ${settings.code}     Adresi: ${address().replace(".", " . ")}" },
        Row.Action("Laptop", { settings.laptopName.ifEmpty { "bağlı değil" } }) {
            if (settings.laptopToken.isEmpty()) say("Önce burada BAŞLAT'a bas. Sonra laptopta Efelingo'nun TV sayfasını aç, \"Ara\"ya bas ve bu ekranın kodunu yaz.")
            else AlertDialog.Builder(this).setMessage("${settings.laptopName} silinsin mi?")
                .setPositiveButton("Sil") { _, _ -> settings.laptop = ""; settings.laptopToken = ""; settings.laptopName = ""; stopIfWorks(); book.invalidate() }
                .setNegativeButton("Vazgeç", null).show()
        },
        Row.Info { "Okuma sayfasında Çevirici \"Laptop\" ise çeviriyi laptoptaki yama, Gemini ve Qwen yapar; laptop kapalıysa bu cihaz kendisi çevirir." },
        Row.Action("Televizyonu bul", { settings.tvName.ifEmpty { "seçilmedi" } }) { findTv() },
        Row.Action("Televizyonun kodu", { settings.tvCode.ifEmpty { "yazılmadı" } }) { askTvCode() },
        Row.Info { "Telefon \"Okuyucu\" görevindeyken televizyonu bulmalı. İkisi aynı Wi-Fi ağında olmalı." }
    )

    private fun helpRows(): List<Row> = listOfNotNull(
        Row.Action("Üstte gösterme izni", { if (android.provider.Settings.canDrawOverlays(this)) "verildi" else "ayarı aç" }) { askOverlay() },
        if (isTelevision) null else Row.Action("Arka planda çalışma", { "pil ayarını aç" }) { openBattery() },
        Row.Info { HelpText.steps(readsPs5 && !isScreen, isTelevision) },
        Row.Action("Kaynak kod", { "GitHub'da aç" }) { openSource() },
        Row.Action("Lisanslar", { "AGPL-3.0" }) { showLicenses() },
        Row.Info { Licenses.SONY }
    )

    // Gemini key ---------------------------------------------------------------------------
    /** Gemini is chosen only with a key: without one, the key window comes first and Vazgeç keeps the old choice. */
    private fun chooseTranslator(choice: String) {
        if (choice == "gemini" && settings.geminiKey.isEmpty()) { askGeminiKey(); return }
        settings.translator = choice
        stopIfWorks()
    }

    /** A key saved from the Okuma page makes Gemini the translator. */
    private val translatorKeySaved: () -> Unit = {
        settings.translator = "gemini"
        stopIfWorks()
    }

    /** A key saved from the Dublaj page only changes the voice, and the translation if it is Gemini already. */
    private val dubKeySaved: () -> Unit = {
        settings.dub = DubText.GOOGLE
        EyeService.dubChanged()
        if (settings.translator == "gemini") stopIfWorks()
    }

    private fun geminiKeyWindow(saved: () -> Unit = translatorKeySaved) {
        if (settings.geminiKey.isEmpty()) { askGeminiKey(saved); return }
        AlertDialog.Builder(this).setTitle("Gemini anahtarı")
            .setMessage("Anahtar: " + GeminiCheck.label(true, settings.geminiCheck))
            .setPositiveButton("Değiştir") { _, _ -> askGeminiKey(saved) }
            .setNeutralButton("Yeniden dene") { _, _ -> tryGeminiKey() }
            .setNegativeButton("Sil") { _, _ ->
                settings.geminiKey = ""
                settings.geminiCheck = ""
                settings.translator = "phone"
                val voiced = settings.dub == DubText.GOOGLE
                if (voiced) settings.dub = DubText.DEVICE
                stopIfWorks()
                EyeService.dubChanged()
                book.invalidate()
                toast("Gemini anahtarı silindi. Çeviriyi telefon yapar." + if (voiced) " Dublajı cihazın sesi okur." else "")
            }.show()
    }

    // Dublaj ------------------------------------------------------------------------------
    /** The voice of "Sesi dene", made again when the page's choices change. */
    private var tester: Pair<String, Dubber>? = null

    private fun tester(): Dubber {
        val sign = "${settings.dub}|${settings.dubSpeed}|${settings.dubVoices}|${settings.geminiKey.hashCode()}"
        tester?.let { (was, dubber) -> if (was == sign) return dubber; dubber.close() }
        // the device's voice tells whether it has Turkish only after it started
        book.postDelayed({ book.invalidate() }, 1500)
        return Dubber(this, settings).also { tester = sign to it }
    }

    /** Google's voice is chosen only with a key: without one, the key window comes first. */
    private fun chooseDub(choice: String) {
        if (choice == DubText.GOOGLE && settings.geminiKey.isEmpty()) { askGeminiKey(dubKeySaved); return }
        settings.dub = choice
        EyeService.dubChanged()
        if (choice == DubText.DEVICE) tester()
    }

    private fun trySample() {
        tester().say("Merhaba! Ben Efelingo. Oyundaki konuşmaları Türkçe okuyacağım.", null)
        book.postDelayed({ book.invalidate() }, 3000)
    }

    private fun dubIntro(): String =
        if (settings.task == "screen") "Bu ekran Türkçeyi yalnız gösterir. Dublaj açıksa sesi oyunu okuyan telefon ya da laptop çıkarır."
        else "Altyazının Türkçesi sesli okunur, konuşanın adı okunmaz. Cümle hep sonuna kadar okunur; arada gelenler sıraya girer ve oyuna yetişmek için biraz hızlı okunur."

    private fun dubNote(): String {
        if (settings.dub == DubText.DEVICE && DeviceVoice.found.isEmpty()) tester()
        val first = if (settings.dub == DubText.GOOGLE) {
            "Google'ın yapay zekâ sesi: daha doğal. Senin Gemini anahtarınla çalışır; Google'a yalnız Türkçe metin gider." +
                Dubber.googleSays.takeIf { it.isNotEmpty() && it != "works" }
                    ?.let { "\nSon durum: ${GeminiCheck.label(true, it)}. O cümleleri cihazın sesi okudu." }.orEmpty()
        } else {
            "Cihazın kendi Türkçe sesi: ücretsiz ve internetsiz, biraz robot gibi." + when (DeviceVoice.found) {
                "online" -> "\nTürkçe ses bu cihaza inmemiş: internet varken okunur. İnternetsiz okusun diye \"Türkçe ses\"e bas, Türkçeyi indir."
                "missing" -> "\nBu cihazda Türkçe ses yok. \"Türkçe ses\"e bas, Türkçeyi indir."
                "broken" -> "\nBu cihazda metin okuma çalışmıyor. \"Türkçe ses\"e bas, bir ses motoru seç."
                else -> ""
            }
        }
        return "$first\nOyunun sesini biraz kıs ya da kulaklık tak."
    }

    /** The window stays open while Google's key page is visited, so the key can be pasted on return. */
    private fun askGeminiKey(saved: () -> Unit = translatorKeySaved) {
        val field = EditText(this).apply {
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
            hint = "Anahtarı buraya yapıştır"
        }
        val window = AlertDialog.Builder(this).setTitle("Gemini anahtarı")
            .setMessage("Gemini için Google'dan ücretsiz bir anahtar gerekir.\n" +
                "1. \"Anahtar al\"a bas. Google'ın sayfası açılır, orada anahtar oluştur ve kopyala.\n" +
                "2. Anahtarı buraya yapıştır ve Kaydet'e bas.")
            .setView(field)
            .setPositiveButton("Kaydet", null)
            .setNeutralButton("Anahtar al", null)
            .setNegativeButton("Vazgeç", null)
            .show()
        window.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener { openKeyPage() }
        window.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener {
            val key = field.text.toString().filterNot { it.isWhitespace() }
            if (key.isEmpty()) { toast("Önce anahtarı yapıştır"); return@setOnClickListener }
            window.dismiss()
            settings.geminiKey = key
            saved()
            tryGeminiKey()
        }
    }

    private fun openKeyPage() {
        try { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(GEMINI_KEY_PAGE))) }
        catch (_: ActivityNotFoundException) { say("Bu cihazda tarayıcı yok. Şu adresi telefonda aç:\naistudio.google.com/apikey") }
    }

    /** Sends the single word "Hello" with the saved key; the row then tells what Gemini answered. */
    private fun tryGeminiKey() {
        val key = settings.geminiKey
        if (key.isEmpty()) return
        settings.geminiCheck = GeminiCheck.CHECKING
        book.invalidate()
        thread(name = "gemini-check") {
            val problem = runCatching { GeminiEngine(key, GamePack()).translate(listOf("Hello")) }.exceptionOrNull()
            val verdict = GeminiCheck.verdict(problem)
            android.util.Log.i(TAG, "Gemini key tried: $verdict")
            runOnUiThread {
                if (settings.geminiKey != key) return@runOnUiThread
                settings.geminiCheck = verdict
                if (isFinishing || isDestroyed) return@runOnUiThread
                book.invalidate()
                toast("Gemini anahtarı: " + GeminiCheck.label(true, verdict))
            }
        }
    }

    /** Menus and all other texts of the laptop, or only what is said. */
    private fun changeAll(on: Boolean) {
        settings.all = on
        EyeService.renew()
        toast(when {
            !isScreen -> "Bu, \"Yalnız ekran\" görevinde çalışır"
            on -> "Laptopta çevrilen her şey burada da çıkacak"
            else -> "Yalnız konuşmalar çıkacak"
        })
    }

    private fun stopIfWorks() {
        if (EyeService.works) { stopService(Intent(this, EyeService::class.java)); toast("Değişiklik için yeniden BAŞLAT'a bas") }
    }

    private fun sample() {
        if (!EyeService.works) { toast("Önce BAŞLAT'a bas"); return }
        if (settings.task == "reader") {
            previewLook()
            book.postDelayed({ if (placer == null) EyeService.preview("", "", null) }, 5000)
            toast("Örnek televizyona gönderildi")
            return
        }
        EyeService.sample(Placing.SAMPLE_TURKISH, Placing.SAMPLE_ENGLISH_TEXT)
    }

    // starting ------------------------------------------------------------------------------
    private fun toggle() {
        if (playing()) {
            if (isScreen) { settings.playing = false; EyeService.renew() }
            else stopService(Intent(this, EyeService::class.java))
            return
        }
        if (setupFirst()) return
        if (settings.task != "reader" && !android.provider.Settings.canDrawOverlays(this)) { askOverlay(); return }
        if (settings.task == "reader" && settings.tv.isEmpty()) { toast("Önce Bağlantı sayfasından televizyonu bul"); book.openPage("Bağlantı"); return }
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), ASK_NOTE)      // goes on whatever is answered
            return
        }
        begin()
    }

    override fun onRequestPermissionsResult(code: Int, names: Array<out String>, results: IntArray) {
        if (code == ASK_NOTE) begin()
    }

    private fun begin() {
        if (isScreen) {
            settings.playing = true
            startForegroundService(Intent(this, EyeService::class.java))
            soon()
            backToGame()
            return
        }
        if (readsPs5) {
            if (setupFirst()) return
            // no screen recording: the picture comes from the PS5
            startForegroundService(Intent(this, EyeService::class.java).setAction(EyeService.PLAY))
            soon()
            return
        }
        if (!canRecord) { say("Bu sürüm oyunu yalnız PS5'ten okur, ama PS5 bağlantısı bu telefonda açılamadı."); return }
        val manager = getSystemService(MediaProjectionManager::class.java)
        val ask = if (Build.VERSION.SDK_INT >= 34) manager.createScreenCaptureIntent(MediaProjectionConfig.createConfigForDefaultDisplay())
        else manager.createScreenCaptureIntent()
        try {
            @Suppress("DEPRECATION") startActivityForResult(ask, ASK_SCREEN)
        } catch (_: ActivityNotFoundException) {
            say("Bu cihaz ekran okuma iznini sormuyor. \"Yalnız ekran\" görevini seç; oyunu laptop ya da telefon okusun.")
        }
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(code: Int, result: Int, data: Intent?) {
        if (code == ASK_PSN) { psnAnswered(result, data); return }
        if (code == ASK_ANKI) { ankiAnswered(result, data); return }
        if (code != ASK_SCREEN) return
        if (result != RESULT_OK || data == null) { toast("Ekran okuma izni verilmedi"); return }
        startForegroundService(Intent(this, EyeService::class.java).putExtra("data", data))
        soon()
    }

    /** Sony's own page; the password is typed there, this app gets only a one-time code. */
    private fun signInToPsn() {
        @Suppress("DEPRECATION") startActivityForResult(Intent(this, PsnLoginActivity::class.java), ASK_PSN)
    }

    /** The one-time code becomes the account ID off the main thread; only the ID is kept. */
    private fun psnAnswered(result: Int, data: Intent?) {
        val code = data?.getStringExtra(PsnLoginActivity.EXTRA_CODE)
        if (result != RESULT_OK || code == null) { data?.getStringExtra(PsnLoginActivity.EXTRA_PROBLEM)?.let(::say); return }
        toast("PSN hesabı alınıyor...")
        thread {
            val id = runCatching { Psn.accountId(code) }
            id.onSuccess { play.accountId = it }
            runOnUiThread {
                if (isFinishing || isDestroyed) return@runOnUiThread
                id.onSuccess { toast("PSN hesabı kaydedildi") }.onFailure { say(Psn.problemText(it)) }
                book.invalidate()
            }
        }
    }

    /**
     * The code from the PS5's Ayarlar › Sistem › Uzaktan Oynatma › Cihaz Bağla screen. The PS5 is searched for on the home
     * network (the paired one first, else the only awake PS5) and paired; the keys stay in play.json.
     */
    private fun pairPs5() {
        val account = play.accountId ?: run { say("Önce \"PSN'e gir\" satırından PSN hesabına gir."); return }
        ask("PS5'teki 8 haneli kod", "", false) { text ->
            val pin = Consoles.pin(text) ?: run { toast("Kod 8 rakam olmalı"); return@ask }
            toast("PS5 aranıyor...")
            thread {
                val saved = play.console
                val seen = Consoles.discover(also = saved?.host)
                val ps5 = saved?.let { Consoles.find(it, seen) } ?: seen.filter { it.ps5 && it.awake }.singleOrNull()
                val paired = if (ps5 == null) Result.failure(RegistrationException(RegistrationFailure.NOT_FOUND))
                else Consoles.register(ps5.host, account, pin, ps5.ps5)
                paired.onSuccess { play.console = it }
                runOnUiThread {
                    if (isFinishing || isDestroyed) return@runOnUiThread
                    paired.onSuccess { toast("PS5 eşlendi: ${it.name}") }.onFailure {
                        say((it as? RegistrationException)?.failure?.turkish ?: RegistrationFailure.OTHER.turkish)
                    }
                    book.invalidate()
                }
            }
        }
    }

    /**
     * Öğren's "Oyuna dön": with the reading on, PS Remote Play is opened when this phone reads its screen; when the PS5's
     * picture comes straight to the phone, the game is on the television, so Efelingo only steps aside. Off, it is
     * BAŞLAT, with all its questions.
     */
    private fun returnToGame() {
        if (!playing()) { toggle(); book.invalidate(); return }
        val remotePlay = if (readsPs5) null else packageManager.getLaunchIntentForPackage(REMOTE_PLAY)
        if (remotePlay == null || runCatching { startActivity(remotePlay) }.isFailure) moveTaskToBack(true)
    }

    /** Opened by the laptop, the game is right behind; opened by hand, the home screen is, so the inputs are asked for. */
    private fun backToGame() {
        val inputs = if (intent.getStringExtra("open") == "film") null else inputsOfTelevision()
        if (inputs == null || runCatching { startActivity(inputs) }.isFailure) moveTaskToBack(true)
    }

    private fun inputsOfTelevision(): Intent? {
        if (!packageManager.hasSystemFeature(PackageManager.FEATURE_LIVE_TV)) return null
        val viewer = Intent(Intent.ACTION_VIEW, TvContract.Channels.CONTENT_URI).resolveActivity(packageManager) ?: return null
        return packageManager.getLeanbackLaunchIntentForPackage(viewer.packageName)
    }

    private fun soon() = book.postDelayed({ book.invalidate() }, 400)

    private fun askOverlay() {
        if (android.provider.Settings.canDrawOverlays(this)) { toast("İzin zaten verilmiş"); return }
        val exact = Intent(android.provider.Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:$packageName"))
        for (way in listOf(exact, Intent(android.provider.Settings.ACTION_MANAGE_OVERLAY_PERMISSION))) {
            try { startActivity(way); return } catch (_: ActivityNotFoundException) { }
        }
        say(HelpText.OVERLAY_HIDDEN)
    }

    private fun open(action: String) {
        try { startActivity(Intent(action)) } catch (_: ActivityNotFoundException) { say("Bu cihazda bu ayar sayfası yok.") }
    }

    private val isTelevision get() = packageManager.hasSystemFeature(PackageManager.FEATURE_LEANBACK)

    /** The phone build reads the game's picture straight from the PS5 unless the screen was chosen. */
    private val readsPs5 get() = !isTelevision && ScreenSource.source(settings.source, NativeBridge.available, canRecord) == "ps5"
    /** False in the Google Play build: it reads the game only from the PS5. */
    private val canRecord by lazy { ScreenSource.canRecord(this) }

    /** Some phones stop programs that work behind a game; the page of the program has the switch. */
    private fun openBattery() = try {
        toast("Pil tasarrufu: Kısıtlama yok")
        startActivity(Intent(android.provider.Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:$packageName")))
    } catch (_: ActivityNotFoundException) { toast("Bu cihazda bu ayar sayfası yok") }

    /** The whole source in a browser; a device without one (many televisions) gets the address to type elsewhere. */
    private fun openSource() {
        try {
            startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(Licenses.SOURCE)))
        } catch (_: ActivityNotFoundException) {
            say("Kaynak kodun tamamı şu adreste: ${Licenses.SOURCE}")
        }
    }

    private fun showLicenses() {
        AlertDialog.Builder(this).setTitle("Lisanslar").setMessage(Licenses.page(this)).setPositiveButton("Tamam", null).show()
    }

    /** The step of the first run that comes next on a phone that reads the PS5; [SetupSteps.DONE] when none is left. */
    private fun setupStep() = SetupSteps.next(play.accountId != null, play.console != null,
        settings.task != "reader" || settings.tv.isNotEmpty() && settings.tvCode.isNotEmpty())

    private val settingUp get() = readsPs5 && !isScreen && setupStep() != SetupSteps.DONE

    private fun stepValue(n: Int): String {
        val next = setupStep()
        return when {
            next == SetupSteps.DONE || n < next -> "tamam"
            n == next -> "şimdi bu"
            else -> ""
        }
    }

    /** BAŞLAT before the first run's steps are done shows the step that is next instead. */
    private fun setupFirst(): Boolean {
        if (!settingUp) return false
        toast(when (setupStep()) {
            1 -> "Önce PSN'e gir (ikinci hesap)"
            2 -> "Önce PS5 kodunu yaz"
            else -> "Önce TV'yi seç ve kodunu yaz"
        })
        book.openPage(0)
        return true
    }

    /** The television for the first run: found on the network, then its code, which the link asks for. */
    private fun chooseTv() {
        if (settings.tv.isNotEmpty() && settings.tvCode.isEmpty()) askTvCode()
        else findTv { if (settings.tvCode.isEmpty()) askTvCode() }
    }

    private fun askTvCode() = ask("Televizyonun ekranındaki 4 rakam", settings.tvCode, false) { settings.tvCode = it.trim() }

    /** Asks first; then the PSN account and the PS5's keys leave this phone and the first run's steps come back. */
    private fun forgetPs5() {
        AlertDialog.Builder(this).setMessage("PSN hesabı ve PS5 eşlemesi bu telefondan silinsin mi? Sonra ilk adımlar yeniden sorulur.")
            .setPositiveButton("Sil") { _, _ -> stopIfWorks(); play.forget(); book.invalidate(); toast("PS5 eşlemesi silindi") }
            .setNegativeButton("Vazgeç", null).show()
    }

    private fun findTv(then: () -> Unit = {}) {
        toast("Televizyon aranıyor...")
        thread {
            val found = runCatching { findOthers() }.getOrDefault(emptyList()).filter { it.kind == "tv" }
            runOnUiThread {
                if (found.isEmpty()) {
                    ask("Televizyon bulunamadı. Adresini yaz (örnek 192.168.1.20)", settings.tv.substringBefore(':'), false) {
                        if (it.isNotBlank()) { settings.tv = "${it.trim()}:$LINK_PORT"; settings.tvName = it.trim(); then() }
                    }
                } else AlertDialog.Builder(this).setTitle("Televizyonu seç (adresi televizyonda yazanla aynı olmalı)").setItems(found.map { "${it.name} (${it.address})" }.toTypedArray()) { _, n ->
                    settings.tv = "${found[n].address}:${found[n].port}"
                    settings.tvName = found[n].name
                    book.invalidate()
                    then()
                }.show()
            }
        }
    }

    private fun ask(title: String, now: String, secret: Boolean, done: (String) -> Unit) {
        val field = EditText(this).apply {
            setText(now)
            inputType = if (secret) InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD else InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS
        }
        AlertDialog.Builder(this).setTitle(title).setView(field)
            .setPositiveButton("Tamam") { _, _ -> done(field.text.toString()); book.invalidate() }
            .setNegativeButton("Vazgeç", null).show()
    }

    private fun say(text: String) = AlertDialog.Builder(this).setMessage(text).setPositiveButton("Tamam", null).show()
    private fun toast(text: String) = Toast.makeText(this, text, Toast.LENGTH_LONG).show()

    private companion object {
        const val ASK_SCREEN = 1
        const val ASK_NOTE = 2
        const val ASK_PSN = 3
        const val ASK_ANKI = 4
        const val ASK_REMIND = 5
        /** How tall the badges' drawing is, in the notebook's units: three lines of badges. */
        const val BADGE_ROWS = 31f
        /** PS Remote Play on Android, opened by Öğren's "Oyuna dön". */
        const val REMOTE_PLAY = "com.playstation.remoteplay"
        const val GEMINI_KEY_PAGE = "https://aistudio.google.com/apikey"
        val FIXED = setOf(KeyEvent.KEYCODE_BACK, KeyEvent.KEYCODE_HOME, KeyEvent.KEYCODE_DPAD_CENTER, KeyEvent.KEYCODE_ENTER, KeyEvent.KEYCODE_DPAD_UP,
            KeyEvent.KEYCODE_DPAD_DOWN, KeyEvent.KEYCODE_DPAD_LEFT, KeyEvent.KEYCODE_DPAD_RIGHT, KeyEvent.KEYCODE_VOLUME_UP, KeyEvent.KEYCODE_VOLUME_DOWN, KeyEvent.KEYCODE_POWER)
        val VOLUME = setOf(KeyEvent.KEYCODE_VOLUME_UP, KeyEvent.KEYCODE_VOLUME_DOWN, KeyEvent.KEYCODE_VOLUME_MUTE)
    }
}
