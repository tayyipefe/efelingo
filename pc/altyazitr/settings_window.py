"""The window of the program is a notebook: every change is applied at once and saved shortly after."""
from PySide6.QtCore import QPointF, Qt, QTimer, Signal
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QButtonGroup, QLabel, QStackedWidget, QVBoxLayout, QWidget

from . import ink, paper_book, slips
from .cache import TranslationCache
from .learn_views import Speaker
from .learning import Learning
from .left_page import LeftPage
from .page_check import CheckPage
from .page_games import GamesPage
from .page_dub import DubPage
from .page_learn import LearnPage
from .page_notebook import NotebookPage
from .page_place import PlacePage
from .page_saves import SavesPage
from .page_subtitle import SubtitlePage
from .page_translation import TranslationPage
from .page_tv import TvPage
from .paper_book import Knob, Plan, Tab, Turn
from .feedback import FeedbackBook
from .records import Records
from .saves import Saves
from .settings import APP_NAME, Settings, version_label
from .talks import History, Notebook
from .window_finder import front_game_window
from .window_parts import Title

SIZE, SMALLEST = (1240, 780), (1170, 680)
GRIP = 9      # pixels of the cover that resize the notebook
LEARN = 5     # the Öğren page


class SettingsWindow(QWidget):
    look_changed = Signal()
    engine_changed = Signal()      # game, engine, names, tone or key changed
    pack_file_requested = Signal()
    place_requested = Signal()
    area_requested = Signal()
    move_requested = Signal()
    sample_requested = Signal()
    intro_requested = Signal()

    def __init__(self, settings: Settings, book: Notebook, history: History, saves: Saves,
                 records: Records | None = None, learning: Learning | None = None, speaker: Speaker | None = None,
                 memory: TranslationCache | None = None, feedback: FeedbackBook | None = None):
        super().__init__()
        self.settings, self.book, self.history = settings, book, history
        self.setWindowTitle(APP_NAME)
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowSystemMenuHint
                            | Qt.WindowMinimizeButtonHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.setStyleSheet(ink.STYLE)
        self._save_timer = QTimer(self, singleShot=True, interval=400)
        self._save_timer.timeout.connect(self.settings.save)
        self._engine_timer = QTimer(self, singleShot=True, interval=900)
        self._engine_timer.timeout.connect(self.engine_changed)
        self._paper = None
        self.left, self.right, self._pages = LeftPage(settings), QWidget(self), QStackedWidget()
        self.left.setParent(self)
        self.games, self.subtitle = GamesPage(settings), SubtitlePage(settings)
        self.place = PlacePage(settings)
        self.dub = DubPage(settings)
        self.notebook = NotebookPage(settings, book, history)
        self.learning = learning or Learning(None, lambda text: "")
        self.learn = LearnPage(settings, self.learning, speaker or Speaker())
        self.translation = TranslationPage(settings, memory)
        self.tv = TvPage(settings)
        self.saves = SavesPage(settings, saves)
        self.check = CheckPage(records or Records(), feedback, game=lambda: settings.profile["game"])
        self.tabs: list[Tab] = []
        self._build_pages()
        self._connect()
        self.setMinimumSize(*SMALLEST)
        self.resize(*SIZE)
        self.tabs[0].setChecked(True)

    def _build_pages(self) -> None:
        column = QVBoxLayout(self.right)
        column.setContentsMargins(0, 0, 0, 0)
        column.addWidget(self._pages)
        group = QButtonGroup(self)
        group.setExclusive(True)
        pages = (("Oyunlar", "Oyunlarım", "gamepad", self.games),
                 ("Altyazı", "Altyazı", "lines", self.subtitle),
                 ("Yer", "Altyazının yeri", "pin", self.place),
                 ("Dublaj", "Türkçe seslendirme", "speaker", self.dub),
                 ("Defter", "Kelime defterim", "pencil", self.notebook),
                 ("Öğren", "Oyundan İngilizce", "star", self.learn),
                 ("Çeviri", "Çeviri", "talk", self.translation),
                 ("TV", "Televizyonda oyna", "television", self.tv),
                 ("Kayıt", "Kayıtlarım", "disk", self.saves),
                 ("Kontrol", "Çeviri kontrolü", "glass", self.check))
        for number, (name, heading, doodle, page) in enumerate(pages):
            sheet = QWidget()
            lines = QVBoxLayout(sheet)
            lines.setContentsMargins(0, 0, 0, 0)
            lines.setSpacing(4)
            lines.addWidget(Title(heading, doodle))
            lines.addWidget(page, 1)
            self._pages.addWidget(sheet)
            tab = Tab(name, doodle, paper_book.TABS[number], self)
            tab.clicked.connect(lambda _=False, n=number: self.open_page(n))
            group.addButton(tab)
            self.tabs.append(tab)
        self.close_knob = Knob("close", "Kapat (program tepside çalışır)", self)
        self.close_knob.clicked.connect(self.close)
        self.away_knob = Knob("away", "Küçült", self)
        self.away_knob.clicked.connect(self.showMinimized)
        # small in the lower right corner, as on the phone, so builds can be told apart
        self.version = QLabel(version_label(), self)
        self.version.setStyleSheet(f"color: {ink.FAINT.name()}; font-size: 12px;")
        self.version.adjustSize()
        self.version.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.turn = Turn(self)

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
        self.dub.key_requested.connect(self.ask_key)
        self.dub.changed.connect(lambda _engine: self._save_timer.start())
        self.saves.replaced.connect(self._settings_replaced)
        self.saves.changed.connect(self._save_timer.start)
        self.tv.changed.connect(self._save_timer.start)
        self.saves.intro_requested.connect(self.intro_requested)
        self.learn.remind_changed.connect(self._save_timer.start)
        self.learn.meanings_changed.connect(self._save_timer.start)
        self.learn.key_requested.connect(self.ask_key)
        self.learn.game_requested.connect(self.back_to_game)

    # the paper ------------------------------------------------------------------
    @property
    def plan(self) -> Plan:
        return Plan.of(self.size())

    def resizeEvent(self, event):
        plan = self.plan
        self._paper = None
        self.left.setGeometry(plan.left)
        self.right.setGeometry(plan.right)
        for number, tab in enumerate(self.tabs):
            tab.place(plan, number)
        corner = plan.paper.topRight().toPoint()
        self.close_knob.move(corner.x() - 38, corner.y() + 8)
        self.away_knob.move(corner.x() - 72, corner.y() + 8)
        foot = plan.paper.bottomRight().toPoint()
        self.version.move(foot.x() - self.version.width() - 26, foot.y() - self.version.height() - 14)
        self.version.raise_()
        self.turn.hide()

    def paintEvent(self, event):
        if self._paper is None:
            self._paper = paper_book.draw_book(self.size(), self.devicePixelRatioF())
        QPainter(self).drawPixmap(0, 0, self._paper)

    def _edges(self, place: QPointF):
        cover, edges = self.plan.cover, Qt.Edges()
        for near, edge in ((abs(place.x() - cover.left()) < GRIP, Qt.LeftEdge),
                           (abs(place.x() - cover.right()) < GRIP, Qt.RightEdge),
                           (abs(place.y() - cover.top()) < GRIP, Qt.TopEdge),
                           (abs(place.y() - cover.bottom()) < GRIP, Qt.BottomEdge)):
            if near:
                edges |= edge
        return edges

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        edges = self._edges(event.position())
        if edges:
            self.resize_by_hand(edges)
        else:
            self.move_by_hand()

    def mouseMoveEvent(self, event):
        edges = self._edges(event.position())
        sides = {Qt.LeftEdge: Qt.SizeHorCursor, Qt.RightEdge: Qt.SizeHorCursor,
                 Qt.TopEdge: Qt.SizeVerCursor, Qt.BottomEdge: Qt.SizeVerCursor,
                 Qt.LeftEdge | Qt.TopEdge: Qt.SizeFDiagCursor,
                 Qt.RightEdge | Qt.BottomEdge: Qt.SizeFDiagCursor,
                 Qt.RightEdge | Qt.TopEdge: Qt.SizeBDiagCursor,
                 Qt.LeftEdge | Qt.BottomEdge: Qt.SizeBDiagCursor}
        self.setCursor(sides.get(edges, Qt.ArrowCursor))

    def move_by_hand(self) -> None:
        if self.windowHandle() is not None:
            self.windowHandle().startSystemMove()

    def resize_by_hand(self, edges) -> None:
        if self.windowHandle() is not None:
            self.windowHandle().startSystemResize(edges)

    def page(self) -> int:
        return self._pages.currentIndex()

    def open_page(self, number: int) -> None:
        if number == self.page():
            return
        if self.isVisible():
            page = self.plan.right_page
            self.turn.hide()
            self.turn.begin(self.grab(page), page)
        self.tabs[number].setChecked(True)
        self._pages.setCurrentIndex(number)
        if self._pages.currentWidget().isAncestorOf(self.notebook):
            self.notebook.reload()
        if self._pages.currentWidget().isAncestorOf(self.learn):
            self.learn.refresh()
        if self._pages.currentWidget().isAncestorOf(self.translation):
            self.translation.show_memory()
        self.check.reload()

    def back_to_game(self) -> None:
        """Öğren's Oyuna dön: this window steps aside, and PS Remote Play comes to the front when its game is open."""
        self.showMinimized()
        front_game_window(self.settings.data.get("window_title", "PS Remote Play"))

    def open_quiz(self) -> None:
        """The evening reminder was clicked: straight to the words."""
        self.open_page(LEARN)
        self.learn.open_quiz()

    # changes -----------------------------------------------------------------
    def reload(self) -> None:
        self.games.reload()
        self.notebook.reload()
        self.saves.reload()
        for page in (self.subtitle, self.place, self.dub, self.translation, self.tv):
            page.reload()
        self.left.preview.update()

    def _settings_replaced(self) -> None:
        self.reload()
        self._game_opened()

    def save_now(self) -> None:
        self._save_timer.stop()
        self.settings.save()

    def _changed(self, engine: bool) -> None:
        self.left.preview.update()
        self._save_timer.start()
        self.look_changed.emit()
        if engine:
            self._engine_timer.start()

    def _game_opened(self) -> None:
        for page in (self.subtitle, self.place, self.dub, self.translation, self.tv):
            page.reload()
        self.left.preview.update()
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
        text, accepted = slips.ask_text(
            self if self.isVisible() else None,
            "Gemini API anahtarını yapıştır. Anahtar sadece bu bilgisayarda saklanır. "
            "Boş bırakırsan çevrimdışı çeviri kullanılır.", secret=True)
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
        self.left.note.show_texts((state, game, f"Çeviren: {engine}", count))

    def status_text(self) -> str:
        return " | ".join(x for x in self.left.note.texts if x)

    def show_talk(self, english: str, turkish: str) -> None:
        self.left.live.show_talk(english, turkish)
