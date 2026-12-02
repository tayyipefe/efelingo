"""Altyazı TR for PC: tray icon, settings and the subtitle loop."""
import sys
import threading

from PySide6.QtCore import QLockFile, QObject, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QActionGroup, QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (QApplication, QFileDialog, QMenu, QMessageBox,
                               QSystemTrayIcon)

from .area_picker import AreaPicker
from .cache import TranslationCache
from .full_overlay import FullOverlay
from .hotkeys import Hotkeys
from .local_model import LocalTranslator
from .log import get_logger
from .overlay import Spot, SubtitleOverlay
from .pack_builder import PackBuilder
from .packs import SHIPPED, GamePack, PackLibrary, read_text_file
from .settings import APP_DIR, Settings
from .settings_window import SettingsWindow
from .translation import ArgosTranslator, GeminiTranslator, TranslationService, build_prompt
from .window_finder import Rect, find_game_window
from .worker import SubtitleWorker

SAMPLE = "Gandalf: Tanrı aşkına! Thorin, ona haritayı göster!"
SAMPLE_SPOT = Spot((0.25, 0.82, 0.5, 0.045), (30, 26, 22))
SAMPLE_MS = 5000
log = get_logger()


def make_icon() -> QIcon:
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setBrush(QColor("#c8102e"))
    painter.setPen(Qt.NoPen)
    painter.drawRoundedRect(2, 10, 60, 44, 10, 10)
    painter.setPen(QColor("white"))
    painter.setFont(QFont("Segoe UI", 20, QFont.Bold))
    painter.drawText(pixmap.rect(), Qt.AlignCenter, "TR")
    painter.end()
    return QIcon(pixmap)


class AltyaziApp(QObject):
    problem = Signal(str)  # raised on the translation thread, shown on the UI thread

    def __init__(self, app: QApplication, show_in_capture: bool = False):
        super().__init__()
        self._app = app
        self.settings = Settings.load()
        self._cache = TranslationCache(APP_DIR / "cache.db")
        self._library = PackLibrary([SHIPPED, APP_DIR / "packs"], self._cache)
        self._pack = GamePack()
        self._service: TranslationService | None = None
        self._builder: PackBuilder | None = None
        self._local: LocalTranslator | None = None
        self._argos = ArgosTranslator()
        self.overlay = SubtitleOverlay(self.settings.profile, not show_in_capture)
        self.full = FullOverlay(self.settings.profile, not show_in_capture)
        self.window = SettingsWindow(self.settings)
        self._hidden = False
        self._worker: SubtitleWorker | None = None
        self._picker: AreaPicker | None = None
        self._build_tray()
        self.problem.connect(self._show_problem)
        self.window.look_changed.connect(self._apply_look)
        self.window.engine_changed.connect(self._apply_engine)
        self.window.pack_changed.connect(self._apply_engine)
        self.window.pack_file_requested.connect(self.add_pack_file)
        self._show_packs()
        self.window.area_requested.connect(self.pick_area)
        self.window.move_requested.connect(self.edit_position)
        self.window.sample_requested.connect(self.show_sample)
        self.overlay.offset_saved.connect(self.window.set_offset)
        self._hotkeys = Hotkeys(app, {
            "T": self._pause.toggle, "M": self._next_mode, "H": self._toggle_hidden})

    def start(self) -> None:
        threading.Thread(target=self._prepare_offline, daemon=True).start()
        if not self.settings.gemini_key:
            self.window.ask_key()
        self._start_worker()

    def _prepare_offline(self) -> None:
        try:
            self._argos.prepare()
            log.info("Çevrimdışı çeviri hazır")
        except Exception:
            log.exception("Çevrimdışı çeviri hazırlanamadı")

    # tray --------------------------------------------------------------------
    def _build_tray(self) -> None:
        self.tray = QSystemTrayIcon(make_icon())
        menu = QMenu()
        self._status = QAction("Başlıyor", menu)
        self._status.setEnabled(False)
        self._pause = QAction("Çeviriyi duraklat (Ctrl+Alt+T)", menu, checkable=True)
        self._pause.toggled.connect(self._toggle_pause)
        menu.addAction(self._status)
        menu.addAction(self._pause)
        modes, group = menu.addMenu("Mod (Ctrl+Alt+M)"), QActionGroup(menu)
        self._mode_actions = {}
        for key, label in (("full", "Tam ekran (her yazı)"), ("above", "Üstte (altyazı)"),
                           ("cover", "Üstüne kapat (altyazı)")):
            action = QAction(label, group, checkable=True)
            action.triggered.connect(lambda _=False, k=key: self._choose_mode(k))
            modes.addAction(action)
            self._mode_actions[key] = action
        self._pack_menu = menu.addMenu("Oyun paketi")
        self._pack_menu.aboutToShow.connect(self._fill_packs)
        self._profile_menu = menu.addMenu("Oyun profili")
        self._profile_menu.aboutToShow.connect(self._fill_profiles)
        for label, slot in (("Örnek altyazı göster", self.show_sample),
                            ("Ayarlar...", self.open_settings)):
            action = QAction(label, menu)
            action.triggered.connect(slot)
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
        self.tray.setToolTip("Altyazı TR")
        self.tray.show()

    def _check_mode(self) -> None:
        self._mode_actions[self.settings.profile["mode"]].setChecked(True)

    def _choose_mode(self, mode: str) -> None:
        self.settings.profile["mode"] = mode
        self.settings.save()
        self.window.reload()
        self._apply_look()

    def _next_mode(self) -> None:
        order = list(self._mode_actions)
        mode = order[(order.index(self.settings.profile["mode"]) + 1) % len(order)]
        self._choose_mode(mode)
        self.tray.showMessage("Altyazı TR", f"Mod: {self._mode_actions[mode].text()}",
                              make_icon(), 1500)

    def _toggle_hidden(self) -> None:
        self._hidden = not self._hidden
        self.full.set_hidden(self._hidden)
        self.overlay.set_hidden(self._hidden)

    # game packs ----------------------------------------------------------------
    def _fill_packs(self) -> None:
        self._pack_menu.clear()
        for game in ["", *self._library.games]:
            action = QAction(game or "Paket kullanma", self._pack_menu, checkable=True)
            action.setChecked(game == self.settings.data["pack"])
            action.triggered.connect(lambda _=False, g=game: self._choose_pack(g))
            self._pack_menu.addAction(action)

    def _choose_pack(self, game: str) -> None:
        self.settings.data["pack"] = game
        self.settings.save()
        self._show_packs()
        self._apply_engine()

    def _show_packs(self) -> None:
        about = {}
        for game in self._library.games:
            pack = self._library.load(game)
            about[game] = (f"{pack.prepared} hazır yazı, {len(pack) - pack.prepared} öğrenilen yazı, "
                           f"{len(pack.names)} ad, {len(pack.terms)} terim")
        self.window.show_packs(about)

    def add_pack_file(self) -> None:
        if self._builder is not None and self._builder.isRunning():
            return
        path, _ = QFileDialog.getOpenFileName(self.window, "İngilizce yazı dosyası seç", "",
                                              "Yazı dosyaları (*.txt *.srt *.csv *.json)")
        if not path:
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

    def _pack_ended(self, new: int, message: str) -> None:
        self._show_packs()
        self.window.show_pack_end(new, message)

    def _fill_profiles(self) -> None:
        self._profile_menu.clear()
        for game in self.settings.profile_names:
            action = self._profile_menu.addAction(game)
            action.setCheckable(True)
            action.setChecked(game == self.settings.profile["game"])
            action.triggered.connect(
                lambda _=False, g=game: self.window.profile_box.setCurrentText(g))

    def open_settings(self) -> None:
        self.window.reload()
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()

    # engine and worker ---------------------------------------------------------
    def _make_service(self) -> TranslationService:
        profile, online = self.settings.profile, None
        pack = self._pack = self._library.load(self.settings.data["pack"])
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
            local=local)
        return self._service

    def _start_worker(self) -> None:
        worker = SubtitleWorker(self._make_service(), self.settings.profile,
                                self.settings.data["window_title"])
        worker.translated.connect(self.overlay.show_text)
        worker.cleared.connect(self.overlay.hide_text)
        worker.hide_subtitle.connect(self.overlay.hide_text)
        worker.screen.connect(self.full.show_items)
        worker.moved.connect(self.overlay.follow)
        worker.moved.connect(self.full.follow)
        worker.status.connect(self._set_status)
        self._worker = worker
        worker.start()

    def _apply_look(self) -> None:
        self.overlay.apply(self.settings.profile)
        self.full.apply(self.settings.profile)

    def _apply_engine(self) -> None:
        self._apply_look()
        if self._worker:
            self._worker.configure(self._make_service(), self.settings.profile)

    def _set_status(self, text: str) -> None:
        self._status.setText(text)
        self.tray.setToolTip(f"Altyazı TR: {text}")

    def _show_problem(self, message: str) -> None:
        self.tray.showMessage("Altyazı TR", f"{message}. Şimdilik çevrimdışı çeviri kullanılıyor.",
                              QSystemTrayIcon.Warning)

    def _toggle_pause(self, paused: bool) -> None:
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

    def edit_position(self) -> None:
        if not self.overlay.text:
            self.overlay.follow(self._game_rect())
            self.overlay.show_text(SAMPLE, False, SAMPLE_SPOT)
        self.overlay.set_edit_mode(True)

    def pick_area(self) -> None:
        picture = self._worker.picture() if self._worker else None
        if picture is None:
            QMessageBox.information(self.window, "Altyazı TR",
                                    "Önce Remote Play'de oyunu aç. Alan, oyunun son karesi "
                                    "üzerinde çizilir.")
            return
        self._picker = AreaPicker(picture, self.settings.profile["region"])
        self._picker.picked.connect(self.window.set_region)
        self._picker.show()
        self._picker.raise_()
        self._picker.activateWindow()

    def close(self) -> None:
        self._hotkeys.close()
        self.window.save_now()
        if self._builder is not None:
            self._builder.stop()
            self._builder.wait(5000)
        if self._worker:
            self._worker.stop()
        if self._local is not None:
            self._local.close()
        self._cache.close()


def main() -> int:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("Altyazı TR")
    app.setWindowIcon(make_icon())
    APP_DIR.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(APP_DIR / "app.lock"))
    if not lock.tryLock(100):
        QMessageBox.information(None, "Altyazı TR", "Program zaten çalışıyor (saatin yanında).")
        return 0
    altyazi = AltyaziApp(app, show_in_capture="--show-in-capture" in sys.argv)
    altyazi.start()
    code = app.exec()
    altyazi.close()
    return code


if __name__ == "__main__":
    sys.exit(main())
