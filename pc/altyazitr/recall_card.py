"""Ctrl+Alt+R: what was said last, in both languages, on a piece of paper over the game."""
from PySide6.QtCore import QPointF, QPropertyAnimation, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QFont, QFontMetrics, QGuiApplication, QPainter
from PySide6.QtWidgets import QWidget

from . import sketch
from .overlay import WDA_EXCLUDEFROMCAPTURE
from .rich_text import cut_lines, draw_rich, even_lines, line_width
from .talks import Talk
from .window_finder import Rect, user32

SHORTEST, LONGEST = 4.0, 16.0      # seconds
PER_LETTER = 0.055
COMES_MS = 140
TOP = 0.07                # of the game picture
WIDEST, NARROWEST = 0.56, 0.2
LETTERS = 0.026           # Turkish, as a share of the picture height
ENGLISH = 0.72            # of the size of the Turkish
ABOUT = 0.5
MOST_LINES = 5            # of one language
EDGE = 12                 # room for the shadow
PLAIN = {"outline": False, "shadow": False}


def reading_time(text: str) -> float:
    return min(LONGEST, max(SHORTEST, 1.5 + PER_LETTER * len(text)))


class RecallCard(QWidget):
    def __init__(self, hide_from_capture: bool = True):
        super().__init__()
        self._hide_from_capture = hide_from_capture
        self._picture: Rect | None = None
        self.talk: Talk | None = None
        self.words, self.about = "", ""
        self._back: Talk | None = None      # what is shown, so a new talk changes no order
        self._parts: list[tuple] = []       # (lines, font, colour, colour of a name, place)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                            | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self._gone = QTimer(self, singleShot=True)
        self._gone.timeout.connect(self.put_away)
        self._comes = QPropertyAnimation(self, b"windowOpacity", self)
        self._comes.setDuration(COMES_MS)

    def follow(self, picture: Rect) -> None:
        if picture != self._picture:
            self._picture = picture
            if self.isVisible():
                self._lay_out()

    # what is on it ------------------------------------------------------------------------
    def recall(self, talks: list[Talk]) -> None:
        """The last talk; while one is shown, the one before it."""
        if not talks:
            self.say("Henüz konuşma yok")
            return
        number = len(talks) - 1
        if self.isVisible() and self._back is not None:
            at = next((n for n, t in enumerate(talks) if t.key == self._back.key), None)
            number = number if at is None else max(0, at - 1)
        self.talk = self._back = talks[number]
        earlier = len(talks) - 1 - number
        self.about = "Son söz" if not earlier else f"{earlier} önceki"
        self.words = ""
        self._show(reading_time(self.talk.english + self.talk.turkish))

    def say(self, text: str) -> None:
        """A short note for the player."""
        self.talk, self._back, self.words, self.about = None, None, text, ""
        self._show(SHORTEST / 2)

    def put_away(self) -> None:
        self._gone.stop()
        self._back = None
        self.hide()

    def _show(self, seconds: float) -> None:
        self._lay_out()
        self._gone.start(round(seconds * 1000))
        if not self.isVisible():
            self.setWindowOpacity(0)
            self.show()
            self._comes.stop()
            self._comes.setStartValue(0.0)
            self._comes.setEndValue(1.0)
            self._comes.start()
        self.update()

    # how it looks ---------------------------------------------------------------------------
    def _screen(self) -> QRect:
        if self._picture is None:
            return QGuiApplication.primaryScreen().geometry()
        ratio = QGuiApplication.primaryScreen().devicePixelRatio()
        pic = self._picture
        return QRect(*(round(v / ratio) for v in (pic.left, pic.top, pic.width, pic.height)))

    def _lay_out(self) -> None:
        game = self._screen()
        size = max(15.0, LETTERS * game.height())
        rows = []
        if self.talk is None:
            rows.append((self.words, size, sketch.BLUE, 0.0))
        else:
            if self.about:
                rows.append((self.about, size * ABOUT, sketch.FAINT, 0.0))
            rows.append((self.talk.english, size * ENGLISH, sketch.PENCIL, 0.1 * size))
            rows.append((self.talk.turkish, size, sketch.BLUE, 0.3 * size))
        pad, room = 1.1 * size, WIDEST * game.width() - 2 * 1.1 * size - 2 * EDGE
        laid, y, wide = [], EDGE + 0.8 * size, NARROWEST * game.width() if self.talk else 0
        for text, pixels, ink, gap in rows:
            font = sketch.hand(pixels)
            lines = cut_lines(even_lines(text, font, room, 0, {}), MOST_LINES)
            metrics, y = QFontMetrics(font), y + gap
            tall = metrics.lineSpacing() * len(lines)
            wide = max(wide, *(line_width(x, font, {}) for x in lines))
            laid.append((lines, font, ink, y, tall))
            y += tall
        whole = round(wide + 2 * pad + 2 * EDGE)
        self._parts = [(lines, font, ink, QRect(round(EDGE + pad), round(at), round(wide) + 2, tall))
                       for lines, font, ink, at, tall in laid]
        self.setGeometry(game.x() + (game.width() - whole) // 2,
                         game.y() + round(TOP * game.height()) - EDGE, whole,
                         round(y + 0.8 * size + EDGE))
        self._size = size
        self.update()

    def showEvent(self, event):
        super().showEvent(event)
        if self._hide_from_capture:
            user32.SetWindowDisplayAffinity(int(self.winId()), WDA_EXCLUDEFROMCAPTURE)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        sheet = QRectF(self.rect()).adjusted(EDGE, EDGE, -EDGE, -EDGE)
        path = sketch.torn(sheet, 17, 2.4, "b")
        sketch.shadow(p, path, 7, 70)
        p.save()
        p.setClipPath(path)
        p.fillRect(self.rect(), sketch.PAPER)
        step = max(14.0, 0.8 * self._size)
        x, y = sheet.left() + step, sheet.top() + step
        while y < sheet.bottom():
            sketch.stroke(p, sketch.line(QPointF(sheet.left(), y), QPointF(sheet.right(), y),
                                         round(y), 0.2), sketch.GRID, 1, False)
            y += step
        while x < sheet.right():
            sketch.stroke(p, sketch.line(QPointF(x, sheet.top()), QPointF(x, sheet.bottom()),
                                         round(x), 0.2), sketch.GRID, 1, False)
            x += step
        p.restore()
        if self.talk is not None:
            sketch.tape(p, QPointF(self.width() / 2, EDGE + 1), 3.2 * self._size, -2)
        for lines, font, ink, rect in self._parts:
            draw_rich(p, rect, lines, QFont(font), ink, sketch.RED, PLAIN, "center", ())
        p.end()
