"""The fields of the window, drawn by hand: circled answers, ticks, blanks and a ruler."""
import ctypes
import zlib

from PySide6.QtCore import (QEasingCurve, QPointF, QRect, QRectF, QSize, Qt, QVariantAnimation,
                            Signal)
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPolygonF
from PySide6.QtWidgets import (QAbstractItemView, QAbstractSpinBox, QButtonGroup, QCheckBox,
                               QColorDialog, QComboBox, QDoubleSpinBox, QFontComboBox, QHBoxLayout,
                               QListWidget, QPlainTextEdit, QPushButton, QSlider, QSpinBox,
                               QStyledItemDelegate, QStyle, QWidget)

from . import sketch
from .looks import parse_color
from .sketch import BLUE, FAINT, MARKER, PENCIL, RED

DRAWING_MS = 240     # the time one ring or tick needs
WIDEST = 360         # pixels of a gap
TEXT = 14            # pixels of ordinary handwriting
CUSTOM = "custom"
SPI_GETCLIENTAREAANIMATION = 0x1042

STYLE = f"""
QWidget {{ font-family: '{sketch.HAND}'; font-size: {TEXT}px; color: {PENCIL.name()};
           background: transparent; }}
QToolTip {{ background: #fffbe0; color: {PENCIL.name()}; border: 1px solid #c9bd85; padding: 4px; }}
QLineEdit {{ color: {BLUE.name()}; border: none; selection-background-color: {MARKER.name()};
             selection-color: {BLUE.name()}; }}
QPlainTextEdit {{ color: {BLUE.name()}; border: none; padding: 2px 4px;
                  selection-background-color: {MARKER.name()}; selection-color: {BLUE.name()}; }}
QScrollArea, QListWidget {{ border: none; outline: 0; }}
QScrollBar:vertical {{ width: 9px; margin: 2px 0; }}
QScrollBar::handle:vertical {{ background: #b9c3d8; border-radius: 4px; min-height: 34px; }}
QScrollBar::handle:vertical:hover {{ background: #8fa0c4; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QComboBox QAbstractItemView {{ background: #fffef6; color: {PENCIL.name()}; padding: 4px;
    border: 1px solid #9aa4bd; selection-background-color: {MARKER.name()};
    selection-color: {BLUE.name()}; outline: 0; }}
QMenu {{ background: #fffef6; border: 1px solid #9aa4bd; padding: 6px; }}
QMenu::item {{ padding: 5px 26px 5px 22px; }}
QMenu::item:selected {{ background: {MARKER.name()}; color: {BLUE.name()}; }}
QMenu::item:disabled {{ color: {FAINT.name()}; }}
QMenu::separator {{ height: 1px; background: #c9d2e2; margin: 5px 8px; }}
"""


def moving() -> bool:
    """Does the player want moving things? Windows has a switch for that."""
    on = ctypes.c_int(1)
    ctypes.windll.user32.SystemParametersInfoW(SPI_GETCLIENTAREAANIMATION, 0, ctypes.byref(on), 0)
    return bool(on.value)


def seed_of(text: str) -> int:
    return zlib.crc32(text.encode("utf-8")) % 10007


def _hold(widget: QWidget) -> None:
    widget.setCursor(Qt.PointingHandCursor)


class _Drawn:
    """Something the pen draws bit by bit as soon as it is switched on."""

    def _prepare(self) -> None:
        self.part = 1.0
        self._pen = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=DRAWING_MS)
        self._pen.setEasingCurve(QEasingCurve.InOutSine)
        self._pen.valueChanged.connect(self._drew)
        self.toggled.connect(self._toggled)

    def _toggled(self, on: bool) -> None:
        self._pen.stop()
        self.part = 1.0
        if on and self.isVisible() and moving():
            self.part = 0.0
            self._pen.start()
        self.update()

    def _drew(self, part) -> None:
        self.part = float(part)
        self.update()


class Button(QPushButton):
    """A hand-drawn button; the main one is marked with the highlighter."""

    def __init__(self, text: str, main: bool = False):
        super().__init__(text)
        self._main = main
        _hold(self)

    def sizeHint(self) -> QSize:
        metrics = QFontMetrics(sketch.hand(TEXT))
        return QSize(metrics.horizontalAdvance(self.text()) + 34, 40)

    minimumSizeHint = sizeHint

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        seed, on = seed_of(self.text()), self.isEnabled()
        rect = QRectF(self.rect()).adjusted(4, 4, -5, -6)
        if self.isDown():
            rect.translate(1, 1.5)
        if self._main and on:
            sketch.mark(p, rect.adjusted(3, 4, -3, -4), MARKER, seed)
        if on and (self.underMouse() or self.hasFocus()):
            p.save()
            p.setClipRect(rect)
            sketch.stroke(p, sketch.hatch(rect, seed, 8), QColor(28, 60, 158, 46), 1.2, False)
            p.restore()
        ink = BLUE if on else QColor("#c3c6cd")
        sketch.stroke(p, sketch.box(rect, seed), ink, 1.5)
        p.setFont(sketch.hand(TEXT))
        p.setPen(BLUE if on else QColor("#b4b7bf"))
        p.drawText(rect, Qt.AlignCenter, self.text())


class Word(_Drawn, QPushButton):
    """One of several answers; the right one gets a red ring."""

    def __init__(self, text: str):
        super().__init__(text)
        self.setCheckable(True)
        _hold(self)
        self._prepare()

    def sizeHint(self) -> QSize:
        metrics = QFontMetrics(sketch.hand(TEXT))
        return QSize(metrics.horizontalAdvance(self.text()) + 38, 42)

    minimumSizeHint = sizeHint

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect, seed = QRectF(self.rect()), seed_of(self.text())
        chosen, on = self.isChecked(), self.isEnabled()
        p.setFont(sketch.hand(TEXT))
        p.setPen(FAINT if not on else BLUE if chosen else PENCIL)
        p.drawText(rect, Qt.AlignCenter, self.text())
        if chosen:
            ink = RED if on else QColor("#d9b1ae")
            sketch.stroke(p, sketch.ring(rect.adjusted(6, 6, -6, -6), seed, self.part), ink, 2.0)
        elif on and (self.underMouse() or self.hasFocus()):
            a = QPointF(rect.left() + 16, rect.bottom() - 9)
            sketch.stroke(p, sketch.line(a, QPointF(rect.right() - 16, a.y()), seed),
                          QColor(75, 77, 85, 150), 1.3, False)


class Choice(QWidget):
    """A few answers of which exactly one is circled."""
    changed = Signal(str)

    def __init__(self, options: list[tuple[str, str]]):
        super().__init__()
        self._buttons: dict[str, Word] = {}
        group, row = QButtonGroup(self), QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(2)
        for label, value in options:
            button = Word(label)
            button.clicked.connect(lambda _=False, v=value: self.changed.emit(v))
            group.addButton(button)
            row.addWidget(button)
            self._buttons[value] = button
        row.addStretch(1)
        group.setExclusive(True)
        self.set_value(options[0][1])

    def button(self, value: str) -> Word:
        return self._buttons[value]

    def value(self) -> str:
        return next((v for v, b in self._buttons.items() if b.isChecked()), "")

    def set_value(self, value: str) -> None:
        self._buttons.get(value, next(iter(self._buttons.values()))).setChecked(True)


class Check(_Drawn, QCheckBox):
    def __init__(self, text: str):
        super().__init__(text)
        _hold(self)
        self._prepare()

    def sizeHint(self) -> QSize:
        metrics = QFontMetrics(sketch.hand(TEXT))
        return QSize(metrics.horizontalAdvance(self.text()) + 44, 34)

    minimumSizeHint = sizeHint

    def hitButton(self, place) -> bool:
        return self.rect().contains(place)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        on, seed = self.isEnabled(), seed_of(self.text())
        box = QRectF(5, self.height() / 2 - 8, 16, 16)
        frame = PENCIL if on else QColor("#c3c6cd")
        sketch.stroke(p, sketch.box(box, seed, 0.7, 1.5), frame, 1.5)
        if self.isChecked():
            sketch.stroke(p, sketch.tick(box, self.part), RED if on else QColor("#d9b1ae"), 2.4)
        p.setFont(sketch.hand(TEXT))
        p.setPen((BLUE if self.isChecked() else PENCIL) if on else FAINT)
        words = QRectF(34, 0, self.width() - 34, self.height())
        p.drawText(words, Qt.AlignVCenter | Qt.AlignLeft, self.text())
        if on and (self.underMouse() or self.hasFocus()):
            wide = QFontMetrics(p.font()).horizontalAdvance(self.text())
            a = QPointF(34, self.height() - 6)
            sketch.stroke(p, sketch.line(a, QPointF(34 + wide, a.y()), seed),
                          QColor(75, 77, 85, 130), 1.2, False)


class Ruler(QSlider):
    """A value is shown on a ruler, with the tip of a pencil."""
    PAD = 12

    def __init__(self, minimum: int, maximum: int):
        super().__init__(Qt.Horizontal, minimum=minimum, maximum=maximum)
        self.setMinimumWidth(180)
        _hold(self)

    def sizeHint(self) -> QSize:
        return QSize(260, 40)

    def _x(self) -> float:
        room = self.width() - 2 * self.PAD
        span = max(1, self.maximum() - self.minimum())
        return self.PAD + room * (self.value() - self.minimum()) / span

    def _go(self, x: float) -> None:
        share = (x - self.PAD) / max(1, self.width() - 2 * self.PAD)
        self.setValue(round(self.minimum() + min(1.0, max(0.0, share))
                            * (self.maximum() - self.minimum())))

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.setSliderDown(True)
            self._go(event.position().x())

    def mouseMoveEvent(self, event):
        if self.isSliderDown():
            self._go(event.position().x())

    def mouseReleaseEvent(self, event):
        self.setSliderDown(False)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        on, left, right, low = self.isEnabled(), self.PAD, self.width() - self.PAD, 30.0
        frame = QColor("#9b9ea8") if on else QColor("#cfd1d6")
        sketch.stroke(p, sketch.line(QPointF(left, low), QPointF(right, low), 5), frame, 1.4)
        for i in range(21):
            x = left + (right - left) * i / 20
            tall = 9 if i % 10 == 0 else 7 if i % 5 == 0 else 4
            sketch.stroke(p, sketch.line(QPointF(x, low), QPointF(x, low - tall), i, 0.5), frame,
                          1.1, False)
        x = self._x()
        if on:
            sketch.stroke(p, sketch.line(QPointF(left, low + 0.5), QPointF(x, low + 0.5), 9), BLUE, 2.6)
        self._pencil(p, x, low, on)

    def _pencil(self, p: QPainter, x: float, low: float, on: bool) -> None:
        lead, wood, body = QPointF(x, low - 1), 8.0, 20.0
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#f1d9ac") if on else QColor("#e4e4e2"))
        p.drawPolygon(QPolygonF([lead, lead + QPointF(-5, -wood), lead + QPointF(5, -wood)]))
        p.setBrush(QColor("#f2b830") if on else QColor("#d6d6d4"))
        p.drawRect(QRectF(x - 5, low - 1 - wood - body + 8, 10, body - 8))
        p.setBrush(QColor("#e98a86") if on else QColor("#cfcfcf"))
        p.drawRect(QRectF(x - 5, low - 1 - wood - body + 4, 10, 4))
        edge = PENCIL if on else QColor("#bcbec5")
        outline = sketch.smooth([lead, lead + QPointF(-5, -wood),
                                 lead + QPointF(-5, -wood - body + 8)])
        outline.addPath(sketch.smooth([lead, lead + QPointF(5, -wood),
                                       lead + QPointF(5, -wood - body + 8)]))
        sketch.stroke(p, outline, edge, 1.1, False)


def _blank(p: QPainter, widget: QWidget, seed: int) -> None:
    """The line of a gap that is filled in with a pen."""
    low = widget.height() - 7.0
    on, near = widget.isEnabled(), widget.underMouse() or widget.hasFocus()
    sketch.stroke(p, sketch.line(QPointF(3, low), QPointF(widget.width() - 3, low), seed),
                  BLUE if on and near else PENCIL if on else QColor("#cfd1d6"), 1.4, near)


class _Gap:
    """A list of answers behind a gap."""

    def _gap(self, font=None) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        _blank(p, self, 11)
        on, right, middle = self.isEnabled(), self.width() - 14.0, self.height() / 2 - 2
        arrow = sketch.smooth([QPointF(right - 6, middle - 3), QPointF(right, middle + 3),
                               QPointF(right + 6, middle - 3)])
        sketch.stroke(p, arrow, RED if on else QColor("#cfd1d6"), 1.8, False)
        left = 6 + self._spot(p)
        p.setFont(font or sketch.hand(TEXT))
        p.setPen(BLUE if on else FAINT)
        room = self.width() - left - 30
        text = QFontMetrics(p.font()).elidedText(self.currentText(), Qt.ElideRight, room)
        p.drawText(QRectF(left, 0, room, self.height() - 8), Qt.AlignVCenter | Qt.AlignLeft, text)

    def _spot(self, p: QPainter) -> int:
        return 0


class Blank(_Gap, QComboBox):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(38)
        self.setMaximumWidth(WIDEST)
        _hold(self)

    def paintEvent(self, event):
        self._gap()


class FontBlank(_Gap, QFontComboBox):
    def __init__(self):
        super().__init__()
        self.setEditable(False)
        self.setMinimumHeight(38)
        self.setMaximumWidth(WIDEST)
        _hold(self)

    def paintEvent(self, event):
        font = self.currentFont()
        font.setPixelSize(TEXT + 2)
        self._gap(font)


class ColorBox(Blank):
    """Ready colours and one the player picks, each with a spot of crayon."""
    picked = Signal(str)

    def __init__(self, options: list[tuple[str, str]]):
        super().__init__()
        for label, value in [*options, ("Özel renk...", CUSTOM)]:
            self.addItem(label, value)
        self.currentIndexChanged.connect(self._choose)
        self._quiet = False

    def show_value(self, value: str) -> None:
        self._quiet = True
        index = self.findData(value)
        self.setCurrentIndex(index if index >= 0 else self.findData(CUSTOM))
        self._quiet = False
        self._shown = value
        self.update()

    def _choose(self) -> None:
        if self._quiet:
            return
        value = self.currentData()
        if value == CUSTOM:
            color = QColorDialog.getColor(QColor(30, 30, 30), self, "Renk seç")
            value = color.name() if color.isValid() else ""
        self._shown = value
        self.picked.emit(value)

    def _spot(self, p: QPainter) -> int:
        value = getattr(self, "_shown", "")
        if not value or value in ("auto", "text", CUSTOM):
            return 0
        spot = QRectF(7, self.height() / 2 - 12, 22, 16)
        p.save()
        p.setClipRect(spot)
        sketch.stroke(p, sketch.hatch(spot, 3, 3.2), QColor(*parse_color(value)), 3.2)
        p.restore()
        sketch.stroke(p, sketch.box(spot, 8, 0.7, 1), PENCIL, 1.2, False)
        return 32


class _Figure:
    def _set_up(self) -> None:
        self.setButtonSymbols(QAbstractSpinBox.NoButtons)
        self.setFrame(False)
        self.setFixedWidth(120)
        self.setMinimumHeight(38)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        _blank(p, self, 17)


class Number(_Figure, QSpinBox):
    def __init__(self, **values):
        super().__init__(**values)
        self._set_up()


class Decimal(_Figure, QDoubleSpinBox):
    def __init__(self, **values):
        super().__init__(**values)
        self._set_up()


class Lines(QPlainTextEdit):
    """Ruled paper to write on."""

    def __init__(self, **values):
        super().__init__(**values)
        self.viewport().setAutoFillBackground(False)
        self.document().setDocumentMargin(9)

    def paintEvent(self, event):
        p = QPainter(self.viewport())
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.viewport().rect())
        step = QFontMetrics(self.font()).lineSpacing()
        y, number = rect.top() + step + 9, 0
        while y < rect.bottom() - 4:
            sketch.stroke(p, sketch.line(QPointF(8, y), QPointF(rect.right() - 8, y), number, 0.4),
                          QColor(150, 176, 210, 130), 1, False)
            y, number = y + step, number + 1
        edge = BLUE if self.hasFocus() else PENCIL
        sketch.stroke(p, sketch.box(rect.adjusted(3, 3, -4, -4), 23), edge, 1.4)
        p.end()
        super().paintEvent(event)


class _RowPen(QStyledItemDelegate):
    """Writes the rows of a list: the upper line with the pen, the lower one with the pencil."""

    def __init__(self, kind: str, parent):
        super().__init__(parent)
        self._kind = kind
        self._big = sketch.hand(16 if kind == "game" else TEXT + 1)
        self._two = kind in ("pair", "check")        # two columns
        self._small = sketch.hand(TEXT + 1 if self._two else 13)
        self._tiny = sketch.hand(12)

    def _parts(self, index) -> tuple[str, str, str]:
        first, _, second = str(index.data() or "").partition("\n")
        second, _, third = second.partition("\n") if self._kind == "check" else (second, "", "")
        return first, second, third

    def _places(self, rect: QRect) -> tuple[QRect, QRect]:
        """Where the two texts stand; words and their Turkish stand side by side."""
        left, wide = rect.left() + 16, rect.width() - 28
        if self._two:
            half = wide // 2
            return (QRect(left, rect.top() + 7, half - 14, rect.height()),
                    QRect(left + half + 12, rect.top() + 7, wide - half - 12, rect.height()))
        left, wide = left + 34, wide - 34
        tall = QFontMetrics(self._big).lineSpacing()
        return (QRect(left, rect.top() + 7, wide, tall),
                QRect(left, rect.top() + 7 + tall, wide, rect.height()))

    def sizeHint(self, option, index) -> QSize:
        view = option.widget
        wide = view.viewport().width() if view is not None else 300
        upper, lower = self._places(QRect(0, 0, wide, 1000))
        first, second, third = self._parts(index)
        flags = int(Qt.TextWordWrap)
        a = QFontMetrics(self._big).boundingRect(upper, flags, first).height()
        b = QFontMetrics(self._small).boundingRect(lower, flags, second).height()
        return QSize(wide, (max(a, b) if self._two else a + b) + 16 + self._below(wide, third))

    def _below(self, wide: int, text: str) -> int:
        """Height of the note under both columns."""
        if not text:
            return 0
        return QFontMetrics(self._tiny).boundingRect(QRect(0, 0, wide - 28, 1000),
                                                     int(Qt.TextWordWrap), text).height() + 2

    def paint(self, p: QPainter, option, index) -> None:
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        rect = option.rect
        first, second, third = self._parts(index)
        seed, below = seed_of(first), self._below(rect.width(), third)
        if option.state & QStyle.State_Selected:
            sketch.mark(p, QRectF(rect).adjusted(8, 5, -8, -5), MARKER, seed, 165)
        elif option.state & QStyle.State_MouseOver:
            sketch.mark(p, QRectF(rect).adjusted(8, 5, -8, -5), MARKER, seed, 60)
        low = rect.bottom() - 0.5
        sketch.stroke(p, sketch.line(QPointF(rect.left() + 8, low), QPointF(rect.right() - 8, low),
                                     seed, 0.5), QColor(150, 176, 210, 170), 1, False)
        upper, lower = self._places(rect)
        if self._two:
            x, end = lower.left() - 11.0, rect.bottom() - below
            sketch.stroke(p, sketch.line(QPointF(x, rect.top()), QPointF(x, end), seed, 0.5),
                          QColor(215, 52, 43, 120), 1.2, False)
        else:
            self._bullet(p, QRectF(rect.left() + 14, rect.center().y() - 11, 22, 22), seed,
                         "açık" in second.split(" · "))
        p.setFont(self._big)
        p.setPen(BLUE)
        p.drawText(upper, Qt.TextWordWrap, first)
        p.setFont(self._small)
        p.setPen(PENCIL)
        p.drawText(lower, Qt.TextWordWrap, second)
        if third:
            p.setFont(self._tiny)
            p.setPen(RED if index.data(Qt.UserRole + 1) else PENCIL)
            p.drawText(QRect(rect.left() + 16, rect.bottom() - below - 4, rect.width() - 28, below),
                       Qt.TextWordWrap, third)
        p.restore()

    def _bullet(self, p: QPainter, rect: QRectF, seed: int, chosen: bool) -> None:
        if self._kind == "game":
            sketch.stroke(p, sketch.ring(rect.adjusted(2, 2, -2, -2), seed), PENCIL, 1.3)
            if chosen:
                sketch.stroke(p, sketch.tick(rect.adjusted(2, 4, 0, -2)), RED, 2.6)
            return
        sketch.stroke(p, sketch.box(rect.adjusted(3, 2, -3, -2), seed, 0.6, 1.5), PENCIL, 1.3)
        for y in (0.38, 0.6):
            a = QPointF(rect.left() + 7, rect.top() + rect.height() * y)
            sketch.stroke(p, sketch.line(a, a + QPointF(8, 0), seed, 0.5), FAINT, 1.1, False)


class Rows(QListWidget):
    """A list on ruled paper.

    Kinds: game, pair (two languages side by side), check (the same with a note below), save.
    """

    def __init__(self, kind: str):
        super().__init__()
        self.setItemDelegate(_RowPen(kind, self))
        self.setMouseTracking(True)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.viewport().setAutoFillBackground(False)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.scheduleDelayedItemsLayout()

    def paintEvent(self, event):
        p = QPainter(self.viewport())
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.viewport().rect()).adjusted(2, 2, -3, -3)
        sketch.stroke(p, sketch.box(rect, 31), PENCIL, 1.4)
        p.end()
        super().paintEvent(event)
