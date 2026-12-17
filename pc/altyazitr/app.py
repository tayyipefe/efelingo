"""Efelingo for PC: tray icon, settings and the subtitle loop."""
import ctypes
import sys
import threading
import time
from datetime import date
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import QApplication, QFileDialog, QMenu, QSystemTrayIcon

from . import dub, ink, slips
from .area_picker import AreaPicker
from .badge import dress, make_icon
from .cache import TranslationCache
from .full_overlay import FullOverlay
from .hotkeys import Hotkeys
from .intro import Intro
from .learn_badges import tray_text
from .learn_views import Speaker
from .learning import Learning
from .local_model import LocalTranslator
from .log import get_logger, log_uncaught, note_end, note_start, record_crashes
from .overlay import Spot, SubtitleOverlay
from .pack_builder import PackBuilder
from .packs import SHIPPED, GamePack, PackLibrary, read_text_file
from .patch_file import PatchError, read_patch
from .place_editor import PlaceEditor
from .private import PrivateWords
from .progress import evening_reminder
from .recall_card import RecallCard
from .feedback import FeedbackBook
from .records import Records
from .saves import Saves
from .measure import STAGES
from .settings import APP_DIR, APP_NAME, GENERAL, Settings
from .settings_window import SettingsWindow
from .single_instance import SingleInstance
from .talks import History, Notebook
from .teacher import GeminiTeacher
from .text_logic import split_speaker
from .translation import ArgosTranslator, GeminiTranslator, TranslationService, build_prompt
from .tv_control import TvControl
from .tv_link import pack_for_tv
from .usage import Usage
from .window_finder import Rect, find_game_window
from .worker import SubtitleWorker

SAMPLE = "Gandalf: Tanrı aşkına! Thorin, ona haritayı göster!"
SAMPLE_SPOT = Spot((0.25, 0.82, 0.5, 0.045), (30, 26, 22))
SAMPLE_MS = 5000
TV_QUIET = 600.0      # seconds without a question of the television
STATUS_MS = 1500     # how often the open window shows the newest state
REMINDER_MS = 60_000           # how often the evening reminder is checked
REMINDER_SHOWN_MS = 10_000     # how long it stays in the corner
TIP_LETTERS = 127              # the most a tray icon's tip can have on Windows
LANGUAGES = (("both", "İkisi birden"), ("tr", "Yalnız Türkçe"),
             ("english_first", "Önce İngilizce"))
log = get_logger()


class AltyaziApp(QObject):
    problem = Signal(str)  # raised on the translation thread, shown on the UI thread

    def __init__(self, app: QApplication, show_in_capture: bool = False):
        super().__init__()
        self._app = app
        self.settings = Settings.load()
        self._cache = TranslationCache(APP_DIR / "cache.db")
        self._library = PackLibrary([SHIPPED, APP_DIR / "packs"], self._cache, APP_DIR / "packs")
        self._pack = GamePack()
        self._service: TranslationService | None = None
        self._builder: PackBuilder | None = None
        self._local: LocalTranslator | None = None
        self._argos = ArgosTranslator()
        self.overlay = SubtitleOverlay(self.settings.profile, not show_in_capture)
        self.full = FullOverlay(self.settings.profile, not show_in_capture)
        self.page = FullOverlay(self.settings.profile, not show_in_capture)  # whole screen once
        self.card = RecallCard(not show_in_capture)
        self.history, self.book = History(), Notebook(APP_DIR / "defter.json")
        self._usage = Usage(APP_DIR / "usage.json")
        self.saves = Saves(APP_DIR / "kayitlar.json")
        self.records = Records()
        self.feedback = FeedbackBook(APP_DIR / "geri-bildirim.json")  # the player's scores, only here
        self._teacher_lock, self._taught_by = threading.Lock(), None
        self.learning = Learning(APP_DIR, self._argos.translate, teacher=self._teacher, busy=self._reading,
                                 private=lambda: PrivateWords(self.settings.data["private"]))
        self.window = SettingsWindow(self.settings, self.book, self.history, self.saves,
                                     self.records, self.learning, Speaker(), self._cache, self.feedback)
        self._state = "Başlıyor"
        self._editor: PlaceEditor | None = None
        self._intro: Intro | None = None
        self._hidden = False
        self._worker: SubtitleWorker | None = None
        self._picker: AreaPicker | None = None
        self._build_tray()
        self.tv = TvControl(self.settings, self._translate_for_tv, lambda: pack_for_tv(self._pack))
        self._tv_rest = QTimer(self, interval=60_000)
        self._tv_rest.timeout.connect(self._rest_for_tv)
        self._tv_rest.start()
        self._connect_tv()
        self.problem.connect(self._show_problem)
        self.window.look_changed.connect(self._apply_look)
        self.window.engine_changed.connect(self._apply_engine)
        self.window.place_requested.connect(self.edit_place)
        self.window.pack_file_requested.connect(self.add_pack_file)
        self.window.intro_requested.connect(lambda: self.play_intro(self.open_settings))
        self._show_packs()
        self.window.area_requested.connect(self.pick_area)
        self.window.move_requested.connect(self.edit_position)
        self.window.sample_requested.connect(self.show_sample)
        self.overlay.offset_saved.connect(self.window.set_offset)
        self._hotkeys = Hotkeys(app, {
            "T": self._pause.toggle, "M": self._next_mode, "H": self._toggle_hidden,
            "L": self.next_language, "K": self.keep_sentence,
            "F": self.translate_screen, "R": self.recall})
        self._status_timer = QTimer(self, interval=STATUS_MS)
        self._status_timer.timeout.connect(self._refresh_window)
        self._status_timer.start()
        self._rung_day: int | None = None          # the evening the reminder was shown
        self._reminder_shown = 0.0
        self._reminder = QTimer(self, interval=REMINDER_MS)
        self._reminder.timeout.connect(self.check_reminder)
        self._reminder.timeout.connect(self._tray_tip)          # a new day starts again from zero
        self._reminder.start()
        self.learning.changed.connect(self._tray_tip)
        self._tray_tip()
        self.tray.messageClicked.connect(self._message_clicked)
        self.window.learn.remind_changed.connect(self._remind_changed)
        self._dubber: dub.Dubber | None = None
        self._renew_dub()
        self.window.dub.changed.connect(lambda _engine: self._renew_dub())
        self.window.engine_changed.connect(self._renew_dub)     # the key may be new

    def start(self) -> None:
        if not self.settings.gemini_key:
            self.window.ask_key()
        self._start_worker()
        # after Gemini: both load the same library, at the same time that can fail
        threading.Thread(target=self._prepare_offline, daemon=True).start()

    def _prepare_offline(self) -> None:
        try:
            self._argos.prepare()
            log.info("Çevrimdışı çeviri hazır")
            self.learning.catch_up()
        except Exception:
            log.exception("Çevrimdışı çeviri hazırlanamadı")

    # tray --------------------------------------------------------------------
    def _build_tray(self) -> None:
        self.tray = QSystemTrayIcon(make_icon())
        menu = QMenu()
        menu.setStyleSheet(ink.STYLE)
        self._status = QAction("Başlıyor", menu)
        self._status.setEnabled(False)
        self._pause = QAction("Çeviriyi duraklat (Ctrl+Alt+T)", menu, checkable=True)
        self._pause.toggled.connect(self._toggle_pause)
        menu.addAction(self._status)
        menu.addAction(self._pause)
        self._game_menu = menu.addMenu("Oyun")
        self._game_menu.aboutToShow.connect(self._fill_games)
        languages, group = menu.addMenu("Altyazı dili (Ctrl+Alt+L)"), QActionGroup(menu)
        self._language_actions = {}
        for key, label in LANGUAGES:
            action = QAction(label, group, checkable=True)
            action.triggered.connect(lambda _=False, k=key: self.choose_language(k))
            languages.addAction(action)
            self._language_actions[key] = action
        for text, what in (("Ekranı çevir (Ctrl+Alt+F)", self.translate_screen),
                           ("Son sözü göster (Ctrl+Alt+R)", self.recall),
                           ("Son konuşmayı deftere kaydet (Ctrl+Alt+K)", self.keep_sentence)):
            action = QAction(text, menu)
            action.triggered.connect(what)
            menu.addAction(action)
        modes, group = menu.addMenu("Okunan yazılar (Ctrl+Alt+M)"), QActionGroup(menu)
        self._mode_actions = {}
        for key, label in (("full", "Bütün yazılar"), ("above", "Yalnız altyazı, Türkçe üstte"),
                           ("cover", "Yalnız altyazı, İngilizcenin üstüne")):
            action = QAction(label, group, checkable=True)
            action.triggered.connect(lambda _=False, k=key: self._choose_mode(k))
            modes.addAction(action)
            self._mode_actions[key] = action
        action = QAction("Pencereyi aç...", menu)
        action.triggered.connect(self.open_settings)
        menu.addAction(action)
        menu.addSeparator()
        leave = QAction("Çıkış", menu)
        leave.triggered.connect(self._app.quit)
        menu.addAction(leave)
        menu.aboutToShow.connect(self._check_mode)
        self._menu = menu
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(
            lambda reason: reason == QSystemTrayIcon.DoubleClick and self.open_settings())
        self.tray.setToolTip(APP_NAME)
        self.tray.show()

    def _check_mode(self) -> None:
        self._mode_actions[self.settings.profile["mode"]].setChecked(True)
        self._language_actions[self.settings.profile["language"]].setChecked(True)

    def _choose_mode(self, mode: str) -> None:
        self.settings.profile["mode"] = mode
        self.settings.save()
        self.window.reload()
        self._apply_look()

    def _next_mode(self) -> None:
        order = list(self._mode_actions)
        mode = order[(order.index(self.settings.profile["mode"]) + 1) % len(order)]
        self._choose_mode(mode)
        self.tray.showMessage(APP_NAME, f"Mod: {self._mode_actions[mode].text()}",
                              make_icon(), 1500)

    # languages and notebook ------------------------------------------------------
    def choose_language(self, language: str) -> None:
        self.settings.profile["language"] = language
        self.settings.save()
        self.window.reload()
        self._apply_look()

    def next_language(self) -> None:
        order = [key for key, _ in LANGUAGES]
        language = order[(order.index(self.settings.profile["language"]) + 1) % len(order)]
        self.choose_language(language)
        self._say(f"Altyazı dili: {dict(LANGUAGES)[language]}")

    def keep_sentence(self) -> None:
        talk = self.history.last()
        if talk is None:
            self._say("Henüz kaydedilecek bir konuşma yok")
            return
        new = self.book.add(talk.english, talk.turkish, self.settings.profile["game"])
        self._say("Deftere kaydedildi: " if new else "Zaten defterinde: ", talk.english)
        self.window.notebook.reload()

    # the whole screen once, and what was said last ------------------------------
    def translate_screen(self) -> None:
        if self._worker is None:
            self.card.say("Program daha hazır değil")
            return
        self._worker.toggle_whole()

    def show_whole(self, items: list | None) -> None:
        self.page.show_items(items or [])
        if items and self.card.talk is None:
            self.card.put_away()

    def recall(self) -> None:
        self.card.recall(self.history.all())

    def _say(self, text: str, more: str = "") -> None:
        self.tray.showMessage(APP_NAME, text + more, make_icon(), 1500)

    # the evening reminder of the Öğren page, while the program runs ----------------
    def check_reminder(self, now: int | None = None) -> None:
        if not self.settings.data.get("remind"):
            return
        now = int(time.time() * 1000) if now is None else now
        text = evening_reminder(now, self.learning.progress.today(), self._rung_day)
        if text:
            self._rung_day = date.fromtimestamp(now / 1000).toordinal()
            self._reminder_shown = time.monotonic()
            self.tray.showMessage(APP_NAME, text + " Tıkla, kelime sına.", make_icon(), REMINDER_SHOWN_MS)

    def learn_talk(self, key: str, english: str, turkish: str) -> None:
        """Something said in the game goes to the lesson book of the Öğren page."""
        self.learning.record(english, turkish, self.settings.profile["game"])

    def _message_clicked(self) -> None:
        if time.monotonic() - self._reminder_shown < REMINDER_SHOWN_MS / 1000 + 5:
            self._reminder_shown = 0.0
            self.open_settings()
            self.window.open_quiz()

    def _remind_changed(self, on: bool) -> None:
        self._say("Hedefin tamam değilse akşam 8'de hatırlatırım" if on else "Hatırlatma kapalı")
        if on:
            self.check_reminder()

    def _refresh_window(self) -> None:
        if not self.window.isVisible() or self._service is None:
            return
        gemini = bool(self.settings.gemini_key) and self.settings.data["engine"] == "gemini"
        self.window.show_status(self.settings.profile["game"], self._service.engine_now,
                                self._usage.left() if gemini else None, self._state)
        talk = self.history.last()
        if talk is not None:
            self.window.show_talk(talk.english, talk.turkish)
        if self.window.notebook.isVisible():
            self.window.notebook.reload()
        if self.window.check.isVisible():
            self.window.check.reload()

    def _toggle_hidden(self) -> None:
        self._hidden = not self._hidden
        self.full.set_hidden(self._hidden)
        self.page.set_hidden(self._hidden)
        self.overlay.set_hidden(self._hidden)

    # game packs ----------------------------------------------------------------
    def _fill_games(self) -> None:
        self._game_menu.clear()
        for game in self.window.games.names():
            action = QAction(game, self._game_menu, checkable=True)
            action.setChecked(game == self.settings.profile["game"])
            action.triggered.connect(lambda _=False, g=game: self.window.games.choose(g))
            self._game_menu.addAction(action)

    def _show_packs(self) -> None:
        about = {}
        for game in self._library.games:
            pack = self._library.load(game)
            about[game] = (f"{pack.prepared} hazır yazı, {len(pack) - pack.prepared} öğrenilen yazı, "
                           f"{len(pack.names)} ad, {len(pack.terms)} terim"
                           + (f", {pack.patched} yama yazısı" if pack.patched else ""))
        self.window.show_packs(about)

    def add_pack_file(self) -> None:
        if self._builder is not None and self._builder.isRunning():
            return
        path, _ = QFileDialog.getOpenFileName(
            self.window, "Yama ya da İngilizce yazı dosyası seç", "",
            "Yama ve yazı dosyaları (*.pak *.locres *.txt *.srt *.csv *.json);;Bütün dosyalar (*)")
        if not path:
            return
        kind = Path(path).suffix.lower()
        if kind in (".rar", ".zip", ".7z"):
            self.window.show_file_note("Bu bir arşiv. Önce sağ tıklayıp klasöre çıkar, sonra "
                                       "içindeki .pak dosyasını seç.")
            return
        if kind in (".pak", ".locres"):
            self._add_patch(Path(path))
            return
        try:
            pairs = read_text_file(path)
        except (OSError, ValueError, KeyError, IndexError, TypeError) as error:
            self.window.show_pack_end(0, f"Dosya okunamadı ({type(error).__name__})")
            return
        if self._service is None or not pairs:
            self.window.show_pack_end(0, "Dosyada yazı bulunamadı" if not pairs else "Program hazır değil")
            return
        self._builder = PackBuilder(self._service, self._pack, pairs)
        self._builder.progress.connect(self.window.show_pack_progress)
        self._builder.ended.connect(self._pack_ended)
        self._builder.start()

    def _add_patch(self, path: Path) -> None:
        game = self.settings.profile["game"]
        try:
            texts = read_patch(path)
            self._library.save_patch(game, texts)
        except (PatchError, OSError) as error:
            log.warning("Yama eklenemedi: %s", error)
            self.window.show_file_note(f"Yama eklenemedi: {error}")
            return
        self._apply_engine()
        self._show_packs()
        self.window.show_file_note(f"{len(texts)} yama yazısı {game} oyununa eklendi.")

    def _pack_ended(self, new: int, message: str) -> None:
        self._show_packs()
        self.window.show_pack_end(new, message)

    def play_intro(self, then, prepare=None) -> None:
        if self._intro is not None:
            return

        def over() -> None:
            self._intro.deleteLater()
            self._intro = None
            self.window.raise_()
            self.window.activateWindow()
        self._intro = Intro(APP_DIR)
        self._intro.goal = lambda: (self.window.geometry(), self.window.grab())
        self._intro.opening.connect(then)
        self._intro.finished.connect(over)
        self._intro.start(prepare)

    def open_settings(self) -> None:
        if self._intro is not None and not self._intro.leaving:
            self._intro.leave()     # opens the window itself
            return
        self.window.reload()
        dress(self.window)
        self.window.show()
        self._refresh_window()
        self.window.raise_()
        self.window.activateWindow()

    # the English teacher of the Öğren page ----------------------------------------
    def _teacher(self) -> GeminiTeacher | None:
        """The teacher, when it is chosen for the meanings and there is a key; asked from its own thread too."""
        if not self.settings.teacher_on:
            return None
        profile = self.settings.profile
        game = "" if profile["game"] == GENERAL["game"] else (self._pack.game or profile["game"])
        wanted = (self.settings.gemini_key, self.settings.data["gemini_model"], game)
        with self._teacher_lock:
            if self._taught_by is None or self._taught_by[0] != wanted:
                try:
                    self._taught_by = (wanted, GeminiTeacher(*wanted))
                except Exception:
                    log.exception("Gemini öğretmen başlatılamadı")
                    return None
            return self._taught_by[1]

    def _reading(self) -> bool:
        """The game is being read and the Öğren page is closed: the teacher waits longer between its questions."""
        worker = self._worker
        return worker is not None and not worker.paused and not self.learning.open

    # engine and worker ---------------------------------------------------------
    def _make_service(self) -> TranslationService:
        profile, online = self.settings.profile, None
        general = profile["game"] == GENERAL["game"]
        pack = self._pack = self._library.load("" if general else profile["game"])
        game = pack.game or profile["game"]
        if self.settings.gemini_key and self.settings.data["engine"] == "gemini":
            try:
                online = GeminiTranslator(
                    self.settings.gemini_key, self.settings.data["gemini_model"],
                    build_prompt(game, list(dict.fromkeys(profile["names"] + pack.names)),
                                 profile["tone"], pack.terms, pack.notes))
            except Exception:
                log.exception("Gemini başlatılamadı")
        names = list(dict.fromkeys(profile["names"] + pack.names))
        engine, model = self.settings.data["engine"], self.settings.data["local_model"]
        if engine != "offline" and model:
            if self._local is None:
                self._local = LocalTranslator(model, pack, names, profile["tone"])
            self._local.set_game(pack, names, profile["tone"])
            if engine == "local":
                self._local.wake()
        local = self._local if engine != "offline" and model else None
        pictures = self.settings.data["read_pictures"]
        log.info("Çeviri motoru: %s%s%s",
                 "Gemini" if online else "Qwen" if local else "Argos (çevrimdışı)",
                 ", resimden okuma" if online and pictures else "",
                 f", paket: {pack.game} ({len(pack)} yazı)" if pack.game else "")
        self._service = TranslationService(
            online, self._argos, self._cache, game, on_problem=self.problem.emit,
            pictures=pictures, per_minute=self.settings.data["requests_per_minute"], pack=pack,
            local=local, private=PrivateWords(self.settings.data["private"]), usage=self._usage)
        return self._service

    def _start_worker(self) -> None:
        worker = SubtitleWorker(self._make_service(), self.settings.profile,
                                self.settings.data["window_title"])
        worker.records = self.records
        worker.translated.connect(self.overlay.show_text)
        worker.cleared.connect(self.overlay.hide_text)
        worker.hide_subtitle.connect(self.overlay.hide_text)
        worker.screen.connect(self.full.show_items)
        worker.moved.connect(self.overlay.follow)
        worker.moved.connect(self.full.follow)
        worker.moved.connect(self.page.follow)
        worker.moved.connect(self.card.follow)
        worker.whole.connect(self.show_whole)
        worker.whole_told.connect(self.card.say)
        worker.talked.connect(self.history.add)
        worker.talked.connect(self.learn_talk)
        worker.talked.connect(self.dub_talk)
        worker.said.connect(self.tv.show)
        worker.screen.connect(self.tv.show_screen)
        worker.moved.connect(self.tv.follow)
        worker.whole.connect(self.tv.show_whole)
        worker.status.connect(self._set_status)
        self._worker = worker
        worker.start()

    # the television -----------------------------------------------------------------
    def _connect_tv(self) -> None:
        page = self.window.tv
        page.changed.connect(self.tv.apply)
        page.chosen.connect(self.tv.choose)
        page.search_requested.connect(self.tv.look_for)
        page.connect_requested.connect(self.tv.connect_now)
        page.pack_requested.connect(self.tv.send_pack)
        page.moved.connect(self.tv.sample)
        self.tv.found.connect(page.show_found)
        self.tv.told.connect(page.state.setText)
        self.tv.apply()

    def _translate_for_tv(self, texts: list[str]) -> list[str]:
        service = self._service
        if service is None:
            return [""] * len(texts)
        service.game_started()       # the model of this computer may sleep
        return [answer.text for answer in service.translate_many(texts)]

    def _rest_for_tv(self) -> None:
        """The graphics card is free again when the television has been quiet for long."""
        at = self.tv.asked_at
        if at is None or time.monotonic() - at < TV_QUIET:
            return
        self.tv.asked_at = None
        if self._service is not None and not (self._worker and self._worker.sees_game):
            self._service.game_ended()

    def _apply_look(self) -> None:
        self.overlay.apply(self.settings.profile)
        self.full.apply(self.settings.profile)
        self.page.apply(self.settings.profile)

    def _apply_engine(self) -> None:
        self._apply_look()
        if self._worker:
            self._worker.configure(self._make_service(), self.settings.profile)

    def _set_status(self, text: str) -> None:
        self._state = text
        self._status.setText(text)
        self._tray_tip()

    def _tray_tip(self) -> None:
        """The state and, under it, the streak and today: the phone's home screen box, on the computer. Windows
        shows at most 127 letters, so a long state is cut, never the streak."""
        streak = tray_text(self.learning.progress.today())
        room = TIP_LETTERS - len(APP_NAME) - len(streak) - 3
        self.tray.setToolTip(f"{APP_NAME}: {self._state[:room]}\n{streak}")

    def _show_problem(self, message: str) -> None:
        self.tray.showMessage(APP_NAME, f"{message}. Şimdilik çevrimdışı çeviri kullanılıyor.",
                              QSystemTrayIcon.Warning)

    # Dublaj ---------------------------------------------------------------------------
    def _renew_dub(self) -> None:
        """The Dublaj page changed: the voice changes while the reading goes on."""
        if self._dubber is not None:
            self._dubber.close()
        data = self.settings.data
        self._dubber = None if data["dub"] == dub.OFF else dub.Dubber(data, heard=self.window.dub.show_verdict)

    def dub_talk(self, key: str, english: str, turkish: str) -> None:
        """The line being said ends first, new ones queue; each character keeps its voice."""
        if self._dubber is not None and turkish and not (self._worker and self._worker.paused):
            self._dubber.say(turkish, split_speaker(english.strip())[0], key)

    def _toggle_pause(self, paused: bool) -> None:
        if paused and self._dubber is not None:
            self._dubber.stop()
        if self._worker:
            self._worker.paused = paused
        self._set_status("Duraklatıldı" if paused else "Çalışıyor")

    # position, area and sample ---------------------------------------------------
    def _game_rect(self) -> Rect:
        """The game picture, or the whole screen when no game is open."""
        window = find_game_window(self.settings.data["window_title"])
        if window is not None:
            return window.client
        screen = self._app.primaryScreen()
        area, ratio = screen.geometry(), screen.devicePixelRatio()
        return Rect(round(area.x() * ratio), round(area.y() * ratio),
                    round((area.x() + area.width()) * ratio),
                    round((area.y() + area.height()) * ratio))

    def show_sample(self) -> None:
        self.overlay.follow(self._game_rect())
        self.overlay.show_text(SAMPLE, False, SAMPLE_SPOT)
        QTimer.singleShot(SAMPLE_MS, self.overlay.hide_text)

    def edit_place(self) -> None:
        if self._editor is not None:
            self._editor.close()
        self._editor = PlaceEditor(self._game_rect(), self.settings.profile["own_place"])
        self._editor.placed.connect(self.window.set_own_place)
        self._editor.show()
        self._editor.raise_()

    def edit_position(self) -> None:
        if not self.overlay.text:
            self.overlay.follow(self._game_rect())
            self.overlay.show_text(SAMPLE, False, SAMPLE_SPOT)
        self.overlay.set_edit_mode(True)

    def pick_area(self) -> None:
        picture = self._worker.picture() if self._worker else None
        if picture is None:
            slips.tell(self.window, "Önce Remote Play'de oyunu aç. Alan, oyunun son karesi "
                                    "üzerinde çizilir.")
            return
        self._picker = AreaPicker(picture, self.settings.profile["region"])
        self._picker.picked.connect(self.window.set_region)
        self._picker.show()
        self._picker.raise_()
        self._picker.activateWindow()

    def close(self) -> None:
        self._hotkeys.close()
        self.tv.close()
        if self._dubber is not None:
            self._dubber.close()
        self.window.dub.close_voice()
        self.window.save_now()
        if self._builder is not None:
            self._builder.stop()
            self._builder.wait(5000)
        if self._worker:
            self._worker.stop()
        if self._local is not None:
            self._local.close()
        self._cache.close()


def begin(program: "AltyaziApp", arguments: list[str]) -> None:
    def ready() -> None:
        program.start()
        if "--quiet" not in arguments:
            program.open_settings()      # so the player sees that it is there
    if not program.settings.data["intro"] or "--quiet" in arguments:
        ready()
    elif program.settings.gemini_key:
        program.play_intro(program.open_settings, prepare=program.start)
    else:
        program.play_intro(ready)        # it asks for the key, so the film comes first


def main() -> int:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName(APP_NAME)
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_NAME)  # own taskbar icon
    app.setWindowIcon(make_icon())
    APP_DIR.mkdir(parents=True, exist_ok=True)
    single = SingleInstance(APP_DIR)
    if not single.take():
        return 0
    record_crashes()
    log_uncaught()
    note_start(APP_DIR / "acik")
    altyazi = AltyaziApp(app, show_in_capture="--show-in-capture" in sys.argv)
    single.asked.connect(altyazi.open_settings)
    single.replaced.connect(app.quit)
    begin(altyazi, sys.argv)
    code = app.exec()
    altyazi.close()
    try:
        STAGES.save(APP_DIR / "olcumler.json")
    except OSError:
        log.warning("Ölçümler yazılamadı")
    note_end(APP_DIR / "acik")
    single.leave()
    return code


if __name__ == "__main__":
    sys.exit(main())
