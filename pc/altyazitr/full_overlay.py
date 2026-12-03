"""Whole-screen mode: every translated block is drawn where its English was."""
import re
from dataclasses import dataclass, field

import numpy as np
from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QGuiApplication, QImage, QPainter
from PySide6.QtWidgets import QWidget

from . import sketch
from .beside import GAP, WIDEST, at_own_place, backdrop, stand
from .looks import best_text_color, parse_color
from .overlay import (OFFLINE_LABEL, WDA_EXCLUDEFROMCAPTURE, Colors, draw_box, draw_text,
                      make_colors, make_font, wrap)
from .paper_strip import draw_strip, paper_font
from .rich_text import cut_lines, draw_rich, even_lines, icon_shapes, line_width, plain_lines, rich_lines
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
BESIDE_LINES = 3     # more lines than this make the letters beside the English smaller
BESIDE_SMALLEST = 0.72
BESIDE_PAD = 0.45    # room left and right of the letters, in line heights
BESIDE_INK = (255, 244, 214)  # a little warmer than the white of most games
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
    beside: bool = False                                 # the English stays
    scene: object = field(default=None, compare=False)   # small blurred game around it, BGR
    scene_box: tuple | None = None
    talk: bool = False                                   # somebody speaks


@dataclass(frozen=True)
class Placed:
    rect: QRect
    font: QFont
    lines: list[str]
    item: Item
    align: str = "center"
    rich: list = field(default_factory=list)
    beside: bool = False


def _text_size(lines: list[str], font: QFont) -> tuple[int, int]:
    metrics = QFontMetrics(font)
    return (max(metrics.horizontalAdvance(x) for x in lines) + 2 * MARGIN,
            metrics.lineSpacing() * len(lines))


def _shared(a: QRect, b: QRect) -> float:
    both = a.intersected(b)
    if both.isEmpty():
        return 0.0
    return both.width() * both.height() / max(1, min(a.width() * a.height(), b.width() * b.height()))


class ItemPainter:
    """Finds a place for every text and paints it; needs a `width`, a `height` and a `_profile`."""

    def place(self, items: list[Item]) -> list[Placed]:
        """Choose a font and a box for every item without overlapping its neighbours."""
        width, height = self.width(), self.height()
        english = [self._english(item, width, height) for item in items]
        placed: list[Placed] = []
        for number, item in enumerate(items):
            own = english[number]
            if item.beside:
                beside = self._fit_beside(item, number, english, placed, width, height)
                if beside is not None:
                    placed.append(beside)
                    continue
            if self._is_soft(item):
                placed.append(self._fit_soft(item, width, height))
                continue
            others = [r for i, r in enumerate(english) if i != number]
            others += [p.rect for p in placed]
            placed.append(self._fit(item, own, others, width, height))
        placed = self._newest(placed)
        self._sides = [(self._english(p.item, width, height), self._side_of(p, width, height))
                       for p in placed if p.beside]
        return placed

    def _side_of(self, placed: Placed, width: int, height: int) -> str:
        own = self._english(placed.item, width, height)
        return "up" if placed.rect.top() < own.top() else "down"

    def _fit_beside(self, item: Item, number: int, english: list[QRect], placed: list[Placed],
                    width: int, height: int) -> Placed | None:
        """Turkish next to the English; None when a menu has no room for it."""
        line = max(1.0, item.line_height * height)
        own = english[number]
        font, rich = self._letters_beside(item, own, line, width, height)
        metrics = QFontMetrics(font)
        wide = round(max(line_width(x, font, icon_shapes(item.icons)) for x in rich)
                     + 2 * BESIDE_PAD * line)
        size = min(width, wide), metrics.lineSpacing() * len(rich)

        def result(rect: QRect) -> Placed:
            return Placed(rect, font, plain_lines(rich), item, "center", rich, True)

        if self._profile["place"] == "own":
            return result(at_own_place(self._profile["own_place"], size, width, height))
        # texts at the same place follow each other, so they do not push each other away
        taken = [r for i, r in enumerate(english)
                 if i != number and _shared(r, own) <= MAX_SHARED]
        taken += [p.rect for p in placed
                  if _shared(self._english(p.item, width, height), own) <= MAX_SHARED]
        first = next((side for rect, side in self._sides if _shared(rect, own) > MAX_SHARED),
                     self._profile["place"])
        choices = []
        for side in (first, "down" if first == "up" else "up"):
            rect = stand(own, size, side, max(1, round(GAP * line) - MARGIN), item.align, width)
            on_picture = rect.top() >= 0 and rect.bottom() < height
            covered = sum(_shared(rect, o) for o in taken)
            if on_picture and not covered:
                return result(rect)
            choices.append((covered + (0 if on_picture else 10), rect))
        if item.patch is not None:
            return None
        rect = min(choices, key=lambda c: c[0])[1]
        rect.moveTop(min(max(0, rect.top()), max(0, height - rect.height())))
        return result(rect)

    def _letters_beside(self, item: Item, own: QRect, line: float, width: int, height: int):
        text, wide = re.sub(r"(?<=\w)-(?=\w)", "‑", item.text), icon_shapes(item.icons)
        room = max(own.width(), round(WIDEST * width)) - 2 * BESIDE_PAD * line
        size = wanted = max(MIN_PIXELS, min(line * SOFT_LETTERS, LARGEST * height)
                            * self._profile["scale"])
        while True:
            font = self._font(size)
            rich = even_lines(text, font, room, len(item.icons), wide)
            if len(rich) <= BESIDE_LINES or size - 1 < max(MIN_PIXELS, wanted * BESIDE_SMALLEST):
                return font, cut_lines(rich, BESIDE_LINES + 1)
            size -= 1

    def _newest(self, placed: list[Placed]) -> list[Placed]:
        """Two texts over each other cannot be read, so only the newer one stays."""
        kept: list[Placed] = []
        for one in sorted(placed, key=lambda p: -p.item.age):
            if not self._is_layer(one) or not any(
                    self._is_layer(o) and _shared(one.rect, o.rect) > MAX_SHARED for o in kept):
                kept.append(one)
        return [p for p in placed if any(p is k for k in kept)]

    @property
    def _on_paper(self) -> bool:
        return self._profile["style"] == "paper"

    def _font(self, pixels: float) -> QFont:
        return paper_font(self._profile, pixels) if self._on_paper else make_font(self._profile, pixels)

    def _is_layer(self, placed: Placed) -> bool:
        return placed.beside or self._is_soft(placed.item)

    def _is_soft(self, item: Item) -> bool:
        return self._profile["style"] == "soft" and item.patch is not None

    def _fit_soft(self, item: Item, width: int, height: int) -> Placed:
        """Letters of a steady size in the place of the English; smaller only when they must."""
        x, y, w, h = (round(v * s) for v, s in zip(item.box, (width, height, width, height)))
        line = max(1.0, item.line_height * height)
        text = re.sub(r"(?<=\w)-(?=\w)", "‑", item.text)  # no line break inside a word
        wide = icon_shapes(item.icons)
        size = min(line * SOFT_LETTERS, LARGEST * height) * self._profile["scale"]
        smallest = max(MIN_PIXELS, min(size, line) * SOFT_SMALLEST)
        while True:
            font = self._font(max(MIN_PIXELS, size))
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
            font = self._font(max(size, MIN_PIXELS))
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
        font = self._font(size)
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

    def _paint_backdrop(self, painter: QPainter, placed: Placed) -> None:
        item, line = placed.item, max(1.0, placed.item.line_height * self.height())
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        if self._on_paper:
            draw_strip(painter, placed.rect)
            return
        if self._profile["style"] == "box":
            painter.setBrush(self._box_colors(item).fill)
            painter.drawRoundedRect(QRectF(placed.rect), 8, 8)
            return
        piece = None
        if item.scene is not None:
            x, y, w, h = item.scene_box
            where = QRect(round(x * self.width()), round(y * self.height()),
                          round(w * self.width()), round(h * self.height()))
            piece = backdrop(item.scene, where, placed.rect, line)
        if piece is None:
            painter.setBrush(QColor(0, 0, 0, 120))
            painter.drawRoundedRect(QRectF(placed.rect), 8, 8)
            return
        pixels, place = piece
        tall, wide = pixels.shape[:2]
        painter.drawImage(QRectF(place), QImage(pixels.data, wide, tall, wide * 4,
                                                QImage.Format_ARGB32))

    def _box_colors(self, item: Item) -> Colors:
        return make_colors({**self._profile, "mode": "above"}, item.background)

    def _beside_ink(self, item: Item) -> QColor:
        if self._on_paper:
            return sketch.BLUE
        if self._profile["style"] == "box":
            return self._box_colors(item).text
        chosen = self._profile["text_color"]
        return QColor(*(BESIDE_INK if chosen == "auto" else parse_color(chosen)))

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
        if self._on_paper:
            return sketch.RED
        chosen = self._profile["name_color"]
        if chosen == "text":
            return ink
        color = QColor(*parse_color(chosen))
        return color if ink.lightness() > 127 else color.darker(240)

    def paint(self, painter: QPainter) -> None:
        # whole-screen boxes are always solid, like cover mode
        look = {**self._profile, "mode": "cover"}
        pen = {**self._profile, "outline": False, "shadow": False} if self._on_paper else self._profile
        for placed in self._placed:
            if placed.beside:
                self._paint_backdrop(painter, placed)
            elif self._is_soft(placed.item):
                self._paint_patch(painter, placed.item)
        for placed in self._placed:
            if placed.beside:
                ink = self._beside_ink(placed.item)
                draw_rich(painter, placed.rect, placed.rich, placed.font, ink,
                          self._name_color(ink), pen, placed.align, placed.item.icons)
                continue
            if self._on_paper:
                draw_strip(painter, placed.rect)
                draw_text(painter, placed.rect, placed.lines, placed.font,
                          Colors(QColor(0, 0, 0, 0), sketch.BLUE), pen)
                continue
            if self._is_soft(placed.item):
                ink = self._soft_colors(placed.item).text
                draw_rich(painter, placed.rect, placed.rich, placed.font, ink,
                          self._name_color(ink), self._profile, placed.align, placed.item.icons)
                continue
            draw_box(painter, placed.rect, placed.lines, placed.font,
                     make_colors(look, placed.item.background), look)


class FullOverlay(ItemPainter, QWidget):
    def __init__(self, profile: dict, hide_from_capture: bool = True):
        super().__init__()
        self._profile, self._hide_from_capture = profile, hide_from_capture
        self._picture: Rect | None = None
        self.items: list[Item] = []
        self._placed: list[Placed] = []
        self._hidden = False
        self._sides: list[tuple[QRect, str]] = []  # where texts beside their English stand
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

    def paintEvent(self, event):
        if self._hidden:
            return
        painter = QPainter(self)
        self.paint(painter)
        if any(p.item.offline for p in self._placed):
            small = QFont("Segoe UI")
            small.setPixelSize(12)
            painter.setFont(small)
            painter.setPen(Qt.yellow)
            painter.drawText(self.rect().adjusted(0, 0, -10, -6),
                             Qt.AlignRight | Qt.AlignBottom, OFFLINE_LABEL)
