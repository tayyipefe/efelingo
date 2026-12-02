"""Whole-screen mode: every translated block is drawn where its English was."""
from dataclasses import dataclass

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QFont, QFontMetrics, QGuiApplication, QPainter
from PySide6.QtWidgets import QWidget

from .overlay import (OFFLINE_LABEL, WDA_EXCLUDEFROMCAPTURE, draw_box, make_colors, make_font,
                      wrap)
from .window_finder import Rect, user32

MARGIN = 4        # the box is larger than the English by this many pixels
MIN_PIXELS = 12
LETTER_SHARE = 0.95  # font size compared with the height of the English line
SHRINK_LIMIT = 0.7


@dataclass(frozen=True)
class Item:
    text: str
    box: tuple[float, float, float, float]   # x, y, w, h as picture ratios
    background: tuple[int, int, int]
    line_height: float                       # as a share of the picture height
    offline: bool


@dataclass(frozen=True)
class Placed:
    rect: QRect
    font: QFont
    lines: list[str]
    item: Item


def _text_size(lines: list[str], font: QFont) -> tuple[int, int]:
    metrics = QFontMetrics(font)
    return (max(metrics.horizontalAdvance(x) for x in lines) + 2 * MARGIN,
            metrics.lineSpacing() * len(lines))


class FullOverlay(QWidget):
    def __init__(self, profile: dict, hide_from_capture: bool = True):
        super().__init__()
        self._profile, self._hide_from_capture = profile, hide_from_capture
        self._picture: Rect | None = None
        self.items: list[Item] = []
        self._placed: list[Placed] = []
        self._hidden = False
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                            | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)

    def apply(self, profile: dict) -> None:
        self._profile = profile
        self._refresh()

    def follow(self, picture: Rect) -> None:
        if picture == self._picture:
            return
        self._picture = picture
        ratio = QGuiApplication.primaryScreen().devicePixelRatio()
        self.setGeometry(*(round(v / ratio) for v in
                           (picture.left, picture.top, picture.width, picture.height)))
        self._refresh()

    def show_items(self, items: list[Item]) -> None:
        if items == self.items:
            return
        self.items = items
        self._refresh()
        if items and not self.isVisible():
            self.show()

    def set_hidden(self, hidden: bool) -> None:
        self._hidden = hidden
        self.update()

    def showEvent(self, event):
        super().showEvent(event)
        if self._hide_from_capture:
            user32.SetWindowDisplayAffinity(int(self.winId()), WDA_EXCLUDEFROMCAPTURE)

    def _refresh(self) -> None:
        self._placed = self.place(self.items) if self._picture else []
        self.update()

    def place(self, items: list[Item]) -> list[Placed]:
        """Choose a font and a box for every item without overlapping its neighbours."""
        width, height = self.width(), self.height()
        english = [self._english(item, width, height) for item in items]
        placed: list[Placed] = []
        for number, item in enumerate(items):
            own = english[number]
            others = [r for i, r in enumerate(english) if i != number]
            others += [p.rect for p in placed]
            placed.append(self._fit(item, own, others, width, height))
        return placed

    @staticmethod
    def _english(item: Item, width: int, height: int) -> QRect:
        x, y, w, h = item.box
        rect = QRect(round(x * width) - MARGIN, round(y * height) - MARGIN,
                     round(w * width) + 2 * MARGIN, round(h * height) + 2 * MARGIN)
        return rect.intersected(QRect(0, 0, width, height))

    def _fit(self, item: Item, own: QRect, others: list[QRect], width: int,
             height: int) -> Placed:
        wanted = max(MIN_PIXELS, item.line_height * height * LETTER_SHARE)
        smallest = max(MIN_PIXELS, wanted * SHRINK_LIMIT)
        best = None
        size = wanted
        while size >= smallest - 0.5:
            font = make_font(self._profile, max(size, MIN_PIXELS))
            for lines in (wrap(item.text, font, max(own.width() - 2 * MARGIN, 40)),
                          [item.text]):
                rect = self._grow(own, *_text_size(lines, font), width, height)
                best = best or Placed(rect, font, lines, item)
                if not any(rect.intersects(o) for o in others):
                    return Placed(rect, font, lines, item)
            size -= 1
        return self._squeeze(item, own)

    @staticmethod
    def _grow(own: QRect, need_width: int, need_height: int, width: int, height: int) -> QRect:
        w, h = min(max(own.width(), need_width), width), min(max(own.height(), need_height), height)
        x = min(max(0, own.x()), width - w)
        y = min(max(0, own.y()), height - h)
        return QRect(x, y, w, h)

    def _squeeze(self, item: Item, own: QRect) -> Placed:
        """No free room: keep the English box and cut the text with an ellipsis."""
        size = max(MIN_PIXELS, min(own.height() * 0.6, 24))
        font = make_font(self._profile, size)
        metrics = QFontMetrics(font)
        lines = wrap(item.text, font, max(own.width() - 2 * MARGIN, 40))
        room = max(1, own.height() // metrics.lineSpacing())
        if len(lines) > room:
            rest = " ".join(lines[room - 1:])
            lines = lines[:room - 1] + [metrics.elidedText(rest, Qt.ElideRight,
                                                           max(own.width() - 2 * MARGIN, 40))]
        return Placed(own, font, lines, item)

    def paintEvent(self, event):
        if self._hidden:
            return
        painter = QPainter(self)
        # whole-screen boxes are always solid, like cover mode
        look = {**self._profile, "mode": "cover"}
        for placed in self._placed:
            draw_box(painter, placed.rect, placed.lines, placed.font,
                     make_colors(look, placed.item.background), look)
        if any(p.item.offline for p in self._placed):
            small = QFont("Segoe UI")
            small.setPixelSize(12)
            painter.setFont(small)
            painter.setPen(Qt.yellow)
            painter.drawText(self.rect().adjusted(0, 0, -10, -6),
                             Qt.AlignRight | Qt.AlignBottom, OFFLINE_LABEL)
