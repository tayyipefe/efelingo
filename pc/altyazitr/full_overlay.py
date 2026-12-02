"""Whole-screen mode: every translated block is drawn where its English was."""
import re
from dataclasses import dataclass, field

import numpy as np
from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QGuiApplication, QImage, QPainter
from PySide6.QtWidgets import QWidget

from .looks import best_text_color, parse_color
from .overlay import (OFFLINE_LABEL, WDA_EXCLUDEFROMCAPTURE, Colors, draw_box, make_colors,
                      make_font, wrap)
from .rich_text import cut_lines, draw_rich, icon_shapes, line_width, plain_lines, rich_lines
from .window_finder import Rect, user32

MARGIN = 4        # the box is larger than the English by this many pixels
MIN_PIXELS = 12
LETTER_SHARE = 0.95  # font size compared with the height of the English line
SHRINK_LIMIT = 0.7
SOFT_LETTERS = 1.2  # soft style: letter size compared with the English line
SOFT_SMALLEST = 0.82
LARGEST = 0.06       # no letters larger than this share of the picture height
SOFT_TALL = 2.4      # text may be this many lines taller than the English, then it is cut
MAX_SHARED = 0.2     # two texts may share this much of the smaller one
SOFT_WIDE = 500      # pixels a label may grow to
SOFT_EXTRA = 1.0     # room above and below the English, in line heights, both together


@dataclass(frozen=True)
class Item:
    text: str
    box: tuple[float, float, float, float]   # x, y, w, h as picture ratios
    background: tuple[int, int, int]
    line_height: float                       # as a share of the picture height
    offline: bool
    align: str = "center"
    patch: object = field(default=None, compare=False)  # the game without the English, BGRA
    patch_box: tuple | None = None
    patch_number: int = 0                                # changes with every new patch
    icons: tuple = field(default=(), compare=False)      # button pictures, BGRA
    age: float = 0.0                                     # when the answer came


@dataclass(frozen=True)
class Placed:
    rect: QRect
    font: QFont
    lines: list[str]
    item: Item
    align: str = "center"
    rich: list = field(default_factory=list)


def _text_size(lines: list[str], font: QFont) -> tuple[int, int]:
    metrics = QFontMetrics(font)
    return (max(metrics.horizontalAdvance(x) for x in lines) + 2 * MARGIN,
            metrics.lineSpacing() * len(lines))


def _shared(a: QRect, b: QRect) -> float:
    both = a.intersected(b)
    if both.isEmpty():
        return 0.0
    return both.width() * both.height() / max(1, min(a.width() * a.height(), b.width() * b.height()))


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
            if self._is_soft(item):
                placed.append(self._fit_soft(item, width, height))
                continue
            others = [r for i, r in enumerate(english) if i != number]
            others += [p.rect for p in placed]
            placed.append(self._fit(item, own, others, width, height))
        return self._newest(placed)

    def _newest(self, placed: list[Placed]) -> list[Placed]:
        """Two texts over each other cannot be read, so only the newer one stays."""
        kept: list[Placed] = []
        for one in sorted(placed, key=lambda p: -p.item.age):
            if not self._is_soft(one.item) or not any(
                    self._is_soft(o.item) and _shared(one.rect, o.rect) > MAX_SHARED for o in kept):
                kept.append(one)
        return [p for p in placed if any(p is k for k in kept)]

    def _is_soft(self, item: Item) -> bool:
        return self._profile["style"] == "soft" and item.patch is not None

    def _fit_soft(self, item: Item, width: int, height: int) -> Placed:
        """Letters of a steady size in the place of the English; smaller only when they must."""
        x, y, w, h = (round(v * s) for v, s in zip(item.box, (width, height, width, height)))
        line = max(1.0, item.line_height * height)
        text = re.sub(r"(?<=\w)-(?=\w)", "‑", item.text)  # no line break inside a word
        wide = icon_shapes(item.icons)
        size = min(line * SOFT_LETTERS, LARGEST * height)
        smallest = max(MIN_PIXELS, min(size, line) * SOFT_SMALLEST)
        while True:
            font = make_font(self._profile, max(MIN_PIXELS, size))
            metrics = QFontMetrics(font)
            whole = rich_lines(text, font, 10 ** 6, len(item.icons), wide)
            room = max(w, 40) if w >= 6 * line else min(width, max(
                w, min(SOFT_WIDE, round(line_width(whole[0], font, wide)) + 4)))
            rich = rich_lines(text, font, room, len(item.icons), wide)
            need = metrics.lineSpacing() * len(rich)
            if need <= h + SOFT_EXTRA * line or size - 1 < smallest:
                break
            size -= 1
        most = max(1, int((h + SOFT_TALL * line) // metrics.lineSpacing()))
        rich = cut_lines(rich, most)
        need = metrics.lineSpacing() * len(rich)
        tall = max(h, need)
        left = x if item.align == "left" else x + (w - room) // 2
        left = min(max(0, left), max(0, width - room))
        top = min(max(0, y + (h - tall) // 2), max(0, height - tall))
        return Placed(QRect(left, top, room, tall), font, plain_lines(rich), item, item.align, rich)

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

    def _paint_patch(self, painter: QPainter, item: Item) -> None:
        tall, wide = item.patch.shape[:2]
        image = QImage(item.patch.data, wide, tall, wide * 4, QImage.Format_ARGB32)
        x, y, w, h = item.patch_box
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.drawImage(QRectF(x * self.width(), y * self.height(), w * self.width(),
                                 h * self.height()), image)

    def _soft_colors(self, item: Item) -> Colors:
        chosen = self._profile["text_color"]
        if chosen != "auto":
            rgb = parse_color(chosen)
        else:
            blue, green, red = (int(v) for v in np.median(
                item.patch[::4, ::4, :3].reshape(-1, 3), axis=0))
            rgb = best_text_color((red, green, blue))
        return Colors(QColor(0, 0, 0, 0), QColor(*rgb))

    def _name_color(self, ink: QColor) -> QColor:
        chosen = self._profile["name_color"]
        if chosen == "text":
            return ink
        color = QColor(*parse_color(chosen))
        return color if ink.lightness() > 127 else color.darker(240)

    def paintEvent(self, event):
        if self._hidden:
            return
        painter = QPainter(self)
        # whole-screen boxes are always solid, like cover mode
        look = {**self._profile, "mode": "cover"}
        for placed in self._placed:
            if self._is_soft(placed.item):
                self._paint_patch(painter, placed.item)
        for placed in self._placed:
            if self._is_soft(placed.item):
                ink = self._soft_colors(placed.item).text
                draw_rich(painter, placed.rect, placed.rich, placed.font, ink,
                          self._name_color(ink), self._profile, placed.align, placed.item.icons)
                continue
            draw_box(painter, placed.rect, placed.lines, placed.font,
                     make_colors(look, placed.item.background), look)
        if any(p.item.offline for p in self._placed):
            small = QFont("Segoe UI")
            small.setPixelSize(12)
            painter.setFont(small)
            painter.setPen(Qt.yellow)
            painter.drawText(self.rect().adjusted(0, 0, -10, -6),
                             Qt.AlignRight | Qt.AlignBottom, OFFLINE_LABEL)
