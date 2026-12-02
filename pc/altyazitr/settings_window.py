"""The window of the program: every change is applied at once and saved shortly after."""
from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget,
                               QStackedWidget, QVBoxLayout, QWidget)

from .page_games import GamesPage
from .page_notebook import NotebookPage
from .page_place import PlacePage
from .page_saves import SavesPage
from .page_subtitle import SubtitlePage
from .page_translation import TranslationPage
from .saves import Saves
from .settings import APP_NAME, Settings
from .talks import History, Notebook
from .window_parts import STYLE


class SettingsWindow(QWidget):
    look_changed = Signal()
    engine_changed = Signal()      # game, engine, names, tone or key changed
    pack_file_requested = Signal()
    place_requested = Signal()
    area_requested = Signal()
    move_requested = Signal()
    sample_requested = Signal()
    intro_requested = Signal()

    def __init__(self, settings: Settings, book: Notebook, history: History, saves: Saves):
        super().__init__()
        self.settings, self.book, self.history = settings, book, history
        self.setWindowTitle(APP_NAME)
        self.setStyleSheet(STYLE)
        self.resize(940, 680)
        self._save_timer = QTimer(self, singleShot=True, interval=400)
        self._save_timer.timeout.connect(self.settings.save)
        self._engine_timer = QTimer(self, singleShot=True, interval=900)
        self._engine_timer.timeout.connect(self.engine_changed)
        self.games, self.subtitle = GamesPage(settings), SubtitlePage(settings)
        self.place = PlacePage(settings)
        self.notebook = NotebookPage(settings, book, history)
        self.translation = TranslationPage(settings)
        self.saves = SavesPage(settings, saves)
        self._menu, self._pages = QListWidget(), QStackedWidget()
        self._menu.setObjectName("menu")
        self._menu.setFixedWidth(170)
        for title, page in (("Oyunlar", self.games), ("Altyazı", self.subtitle),
                            ("Yer", self.place), ("Defter", self.notebook),
                            ("Çeviri", self.translation), ("Kayıt", self.saves)):
            self._menu.addItem(title)
            self._pages.addWidget(page)
        self._menu.currentRowChanged.connect(self._open_page)
        self._menu.setCurrentRow(0)
        self._connect()
        self._build_layout()

    def _connect(self) -> None:
        for page in (self.subtitle, self.place, self.translation):
            page.changed.connect(self._changed)
        self.games.opened.connect(self._game_opened)
        self.games.file_requested.connect(self.pack_file_requested)
        self.place.place_requested.connect(self.place_requested)
        self.place.area_requested.connect(self.area_requested)
        self.place.move_requested.connect(self.move_requested)
        self.place.sample_requested.connect(self.sample_requested)
        self.translation.key_requested.connect(self.ask_key)
        self.saves.replaced.connect(self._settings_replaced)
        self.saves.changed.connect(self._save_timer.start)
        self.saves.intro_requested.connect(self.intro_requested)

    def _build_layout(self) -> None:
        bar, row = QFrame(), QHBoxLayout()
        bar.setObjectName("status")
        bar.setLayout(row)
        self._status = [QLabel() for _ in range(4)]
        for label in self._status:
            row.addWidget(label)
            row.addSpacing(18)
        row.addStretch(1)
        middle = QHBoxLayout()
        middle.setSpacing(0)
        middle.addWidget(self._menu)
        middle.addWidget(self._pages, 1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addLayout(middle, 1)
        layout.addWidget(bar)

    def _open_page(self, number: int) -> None:
        self._pages.setCurrentIndex(number)
        if self._pages.currentWidget() is self.notebook:
            self.notebook.reload()

    # changes -----------------------------------------------------------------
    def reload(self) -> None:
        self.games.reload()
        self.notebook.reload()
        self.saves.reload()
        for page in (self.subtitle, self.place, self.translation):
            page.reload()

    def _settings_replaced(self) -> None:
        self.reload()
        self._game_opened()

    def save_now(self) -> None:
        self._save_timer.stop()
        self.settings.save()

    def _changed(self, engine: bool) -> None:
        self.subtitle.preview.update()
        self.place.preview.update()
        self._save_timer.start()
        self.look_changed.emit()
        if engine:
            self._engine_timer.start()

    def _game_opened(self) -> None:
        for page in (self.subtitle, self.place, self.translation):
            page.reload()
        self._save_timer.start()
        self._engine_timer.stop()
        self.look_changed.emit()
        self.engine_changed.emit()

    def set_region(self, region: list[float]) -> None:
        self.place.set_region(region)

    def set_offset(self, x: float, y: float) -> None:
        self.place.set_offset(x, y)

    def set_own_place(self, x: float, y: float) -> None:
        self.place.set_own_place(x, y)

    def ask_key(self) -> None:
        text, accepted = QInputDialog.getText(
            self if self.isVisible() else None, APP_NAME,
            "Gemini API anahtarını yapıştır.\nAnahtar sadece bu bilgisayarda saklanır.\n"
            "Boş bırakırsan çevrimdışı çeviri kullanılır.", QLineEdit.Password)
        if accepted and text.strip():
            self.settings.data["gemini_key"] = text.strip()
            self.save_now()
            self.reload()
            self.engine_changed.emit()

    # packs and status ----------------------------------------------------------
    def show_packs(self, packs: dict[str, str]) -> None:
        self.games.show_packs(packs)

    def show_pack_progress(self, done: int, total: int) -> None:
        self.games.state.setText(
            f"Hazırlanıyor: {done} / {total} yazı. Oynamaya devam edebilirsin.")

    def show_pack_end(self, new: int, message: str) -> None:
        text = f"{new} yeni yazı eklendi."
        self.games.state.setText(f"{text} {message}." if message else text)

    def show_file_note(self, message: str) -> None:
        self.games.state.setText(message)

    def show_status(self, game: str, engine: str, left: int | None, state: str) -> None:
        """left is None when Gemini is not used at all."""
        count = ("" if left is None else "Gemini: bugünkü hak bitti" if left == 0
                 else f"Gemini: bugün yaklaşık {left} soru kaldı")
        for label, text in zip(self._status, (state, game, f"Çeviren: {engine}", count)):
            label.setText(text)

    def status_text(self) -> str:
        return " | ".join(x.text() for x in self._status if x.text())
