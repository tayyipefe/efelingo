"""The left page of the notebook: its name, a drawn television, the newest talk, a sticky note."""
from datetime import date

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QTextLayout, QTextOption
from PySide6.QtWidgets import QVBoxLayout, QWidget

from . import doodles, sketch
from .ink import moving
from .settings import Settings
from .sketch import BLUE, MARKER, PENCIL, RED
from .window_parts import NOTE, Preview

MONTHS = ("Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim",
          "Kasım", "Aralık")
LETTER_MS, LONGEST_MS = 22, 1400     # writing one letter, and everything
EMPTY = "Oyunda biri konuşunca sözü buraya yazılır."
STICKY = QColor("#ffec8a")


def today(day: date | None = None) -> str:
    day = day or date.today()
    return f"{day.day} {MONTHS[day.month - 1]} {day.year}"


class Heading(QWidget):
    """The name of the notebook."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(98)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setFont(sketch.hand(12))
        p.setPen(NOTE)
        p.drawText(QRectF(0, 0, self.width() - 2, 22), Qt.AlignRight | Qt.AlignVCenter, today())
        font = sketch.title(50)
        wide = QFontMetrics(font).horizontalAdvance("Efelingo")
        sketch.mark(p, QRectF(4, 50, wide + 6, 15), MARKER, 4, 210)
        p.setFont(font)
        p.setPen(BLUE)
        p.drawText(QPointF(6, 60), "Efelingo")
        p.setFont(sketch.hand(13))
        p.setPen(NOTE)
        p.drawText(QPointF(8, 88), "Efe'nin İngilizce defteri")
        doodles.draw(p, "robot", QRectF(wide + 24, 24, 44, 50), PENCIL, 1.5)


class LiveTalk(QWidget):
    """What was said last, written down while the player can watch."""

    def __init__(self):
        super().__init__()
        self.english = self.turkish = ""
        self.written = 1.0
        self.setMinimumHeight(150)
        self._hand = QVariantAnimation(self, startValue=0.0, endValue=1.0)
        self._hand.valueChanged.connect(self._write)

    def show_talk(self, english: str, turkish: str) -> None:
        if (english, turkish) == (self.english, self.turkish):
            return
        self.english, self.turkish = english, turkish
        self._hand.stop()
        self.written = 1.0
        if self.isVisible() and moving():
            self.written = 0.0
            self._hand.setDuration(min(LONGEST_MS, LETTER_MS * len(english + turkish)))
            self._hand.start()
        self.update()

    def _write(self, part) -> None:
        self.written = float(part)
        self.update()

    @staticmethod
    def _lines(text: str, font, wide: float) -> list[str]:
        layout = QTextLayout(text, font)
        layout.setTextOption(QTextOption(Qt.AlignLeft))
        lines = []
        layout.beginLayout()
        while (line := layout.createLine()).isValid():
            line.setLineWidth(wide)
            lines.append(text[line.textStart():line.textStart() + line.textLength()].rstrip())
        layout.endLayout()
        return lines

    def _fitted(self, wide: float, tall: float):
        """The largest letters both texts fit in; the rest of a very long one is left out."""
        for size in (18, 16, 14, 13):
            font = sketch.hand(size)
            first, second = self._lines(self.english, font, wide), self._lines(self.turkish, font, wide)
            step = QFontMetrics(font).lineSpacing()
            if (len(first) + len(second)) * step + 16 <= tall:
                return font, first, second, step
        room = max(2, int((tall - 16) // step))
        return font, first[:room // 2], second[:room - room // 2], step

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setFont(sketch.hand(14, True))
        p.setPen(RED)
        p.drawText(QPointF(2, 20), "Son konuşma")
        wide = QFontMetrics(p.font()).horizontalAdvance("Son konuşma")
        sketch.stroke(p, sketch.line(QPointF(2, 26), QPointF(wide + 6, 26), 3), RED, 1.2, False)
        if not self.english:
            p.setFont(sketch.hand(14))
            p.setPen(NOTE)
            p.drawText(QRectF(2, 40, self.width() - 4, 80), Qt.TextWordWrap, EMPTY)
            return
        font, first, second, step = self._fitted(self.width() - 12, self.height() - 40)
        left = round(self.written * sum(len(x) for x in first + second))
        y, tip = 34.0, None
        p.setFont(font)
        for lines, color in ((first, BLUE), (second, PENCIL)):
            for number, text in enumerate(lines):
                shown = text[:max(0, left)]
                left -= len(text)
                if not shown:
                    break
                length = QFontMetrics(font).horizontalAdvance(shown)
                if color is PENCIL:
                    sketch.mark(p, QRectF(0, y + step * 0.42, length + 4, step * 0.46), MARKER,
                                number, 150)
                p.setPen(color)
                p.drawText(QPointF(2, y + QFontMetrics(font).ascent()), shown)
                tip = QPointF(4 + length, y + step * 0.8)
                y += step
            y += 10
        if self.written < 1 and tip is not None:
            doodles.draw(p, "pencil", QRectF(tip.x() - 6, tip.y() - 26, 30, 30), PENCIL, 1.5)


class StickyNote(QWidget):
    """How the program is doing, on a yellow note."""

    def __init__(self):
        super().__init__()
        self.texts = ["", "", "", ""]
        self.setFixedHeight(128)

    def sizeHint(self) -> QSize:
        return QSize(280, 128)

    def show_texts(self, texts) -> None:
        if list(texts) != self.texts:
            self.texts = list(texts)
            self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        note = QRectF(10, 12, min(290, self.width() - 24), 104)
        p.translate(note.center())
        p.rotate(-1.4)
        p.translate(-note.center())
        sketch.sticky(p, note, STICKY)
        sketch.tape(p, QPointF(note.center().x(), note.top() + 1), 70, -3)
        state, game, engine, count = self.texts
        working = state.startswith("Çalış")
        spot = QRectF(note.left() + 16, note.top() + 20, 11, 11)
        sketch.stroke(p, sketch.ring(spot, 2), QColor("#2f9e44") if working else RED, 4.0, False)
        y = note.top() + 14
        for text, bold in ((state, True), (game, False), (engine, False), (count, False)):
            if not text:
                continue
            p.setFont(sketch.hand(13, bold))
            p.setPen(QColor("#4a4320"))
            left = note.left() + (36 if bold else 18)
            room = note.right() - left - 10
            p.drawText(QRectF(left, y, room, 22), Qt.AlignVCenter | Qt.AlignLeft,
                       QFontMetrics(p.font()).elidedText(text, Qt.ElideRight, round(room)))
            y += 21


class LeftPage(QWidget):
    def __init__(self, settings: Settings):
        super().__init__()
        self.preview, self.live, self.note = Preview(settings), LiveTalk(), StickyNote()
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(8)
        column.addWidget(Heading())
        column.addWidget(self.preview)
        column.addWidget(self.live, 1)
        column.addWidget(self.note)

    def resizeEvent(self, event):
        rest = self.height() - 98 - 128 - self.live.minimumHeight() - 4 * 8
        self.preview.setFixedHeight(min(226, max(150, rest)))
