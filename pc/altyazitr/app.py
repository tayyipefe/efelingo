"""Altyazı TR for PC: tray icon, API key dialog and the subtitle loop."""
import sys
import threading

from PySide6.QtCore import QLockFile, QObject, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (QApplication, QInputDialog, QLineEdit, QMenu, QMessageBox,
                               QSystemTrayIcon)

from .cache import TranslationCache
from .log import get_logger
from .overlay import SubtitleOverlay
from .settings import APP_DIR, Settings
from .translation import ArgosTranslator, GeminiTranslator, TranslationService, build_prompt
from .window_finder import find_game_window
from .worker import SubtitleWorker

SAMPLE = "Gandalf: Tanrı aşkına! Thorin, ona haritayı göster!"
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
        profile = self.settings.profile
        self._cache = TranslationCache(APP_DIR / "cache.db")
        self._argos = ArgosTranslator()
        self.overlay = SubtitleOverlay(profile["font_size"], profile["opacity"],
                                       profile["gap"], not show_in_capture)
        self._worker: SubtitleWorker | None = None
        self._build_tray()
        self.problem.connect(self._show_problem)

    def start(self) -> None:
        threading.Thread(target=self._prepare_offline, daemon=True).start()
        if not self.settings.gemini_key:
            self.ask_key()
        self._start_worker()

    def _prepare_offline(self) -> None:
        try:
            self._argos.prepare()
            log.info("Çevrimdışı çeviri hazır")
        except Exception:
            log.exception("Çevrimdışı çeviri hazırlanamadı")

    def _build_tray(self) -> None:
        self.tray = QSystemTrayIcon(make_icon())
        menu = QMenu()
        self._status = QAction("Başlıyor", menu)
        self._status.setEnabled(False)
        self._pause = QAction("Çeviriyi duraklat", menu, checkable=True)
        self._pause.toggled.connect(self._toggle_pause)
        sample = QAction("Örnek altyazı göster", menu)
        sample.triggered.connect(self.show_sample)
        key = QAction("Gemini anahtarını gir...", menu)
        key.triggered.connect(self._change_key)
        leave = QAction("Çıkış", menu)
        leave.triggered.connect(self._app.quit)
        for action in (self._status, self._pause, sample, key):
            menu.addAction(action)
        menu.addSeparator()
        menu.addAction(leave)
        self._menu = menu
        self.tray.setContextMenu(menu)
        self.tray.setToolTip("Altyazı TR")
        self.tray.show()

    def ask_key(self) -> bool:
        text, accepted = QInputDialog.getText(
            None, "Altyazı TR", "Gemini API anahtarını yapıştır.\n"
            "Anahtar sadece bu bilgisayarda saklanır.\n"
            "Boş bırakırsan çevrimdışı çeviri kullanılır.", QLineEdit.Password)
        if accepted and text.strip():
            self.settings.data["gemini_key"] = text.strip()
            self.settings.save()
            return True
        return False

    def _change_key(self) -> None:
        if self.ask_key():
            self._start_worker()

    def _make_service(self) -> TranslationService:
        profile, online = self.settings.profile, None
        if self.settings.gemini_key:
            try:
                online = GeminiTranslator(
                    self.settings.gemini_key, self.settings.data["gemini_model"],
                    build_prompt(profile["game"], profile["names"], profile["tone"]))
            except Exception:
                log.exception("Gemini başlatılamadı")
        log.info("Çeviri motoru: %s", "Gemini" if online else "Argos (çevrimdışı)")
        return TranslationService(online, self._argos, self._cache, profile["game"],
                                  on_problem=self.problem.emit)

    def _start_worker(self) -> None:
        if self._worker:
            self._worker.stop()
        worker = SubtitleWorker(self._make_service(), self.settings.profile,
                                self.settings.data["window_title"])
        worker.translated.connect(
            lambda text, offline, x, y: self.overlay.show_text(text, offline, (x, y)))
        worker.cleared.connect(self.overlay.hide_text)
        worker.moved.connect(self.overlay.follow)
        worker.status.connect(self._set_status)
        self._worker = worker
        worker.start()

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

    def show_sample(self) -> None:
        window = find_game_window(self.settings.data["window_title"])
        if window is None:
            QMessageBox.information(None, "Altyazı TR", "PS Remote Play penceresi bulunamadı.")
            return
        self.overlay.follow(window.client)
        self.overlay.show_text(SAMPLE, False, (0.5, 0.8))
        QTimer.singleShot(4000, self.overlay.hide_text)

    def close(self) -> None:
        if self._worker:
            self._worker.stop()
        self._cache.close()


def main() -> int:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("Altyazı TR")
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
