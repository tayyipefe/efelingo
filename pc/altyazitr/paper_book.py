"""The open notebook itself: cover, two pages, the wire between them, dividers, turning a page."""
import math
from dataclasses import dataclass

from PySide6.QtCore import QEasingCurve, QPointF, QRect, QRectF, QSize, Qt, QVariantAnimation
from PySide6.QtGui import (QColor, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen,
                           QPixmap)
from PySide6.QtWidgets import QPushButton, QWidget

from . import doodles, sketch
from .ink import moving
from .sketch import BLUE, COVER, GOLD, MARGIN_LINE, PAPER, PENCIL

EDGE = 20            # room around the notebook for its shadow
TAB = 100            # how far the dividers stick out
BOARD = 12           # the cover is larger than the paper
LEFT_SHARE = 0.385   # of the paper
WIRE = 30            # half the width of the strip with the wire
LOOP = 27            # pixels from one loop of the wire to the next
TURN_MS = 300
IN = 11              # a divider that is not open is this much shorter
TABS = ("#ffdf6b", "#ff9db5", "#9fe0a0", "#f5b0a1", "#8fcdf7", "#c5e384", "#ffbe85", "#cdb4f2", "#9adbd3",
        "#dfe3ea")


@dataclass(frozen=True)
class Plan:
    """Where the parts of the notebook are in a window of this size."""
    cover: QRectF
    paper: QRectF
    spine: float

    @classmethod
    def of(cls, size: QSize) -> "Plan":
        cover = QRectF(EDGE, EDGE, size.width() - 2 * EDGE - TAB, size.height() - 2 * EDGE)
        paper = cover.adjusted(BOARD, BOARD - 2, -BOARD, -BOARD + 2)
        return cls(cover, paper, round(paper.left() + paper.width() * LEFT_SHARE))

    @property
    def left(self) -> QRect:
        """Where things can be written on the left page."""
        return QRectF(self.paper.left() + 24, self.paper.top() + 16,
                      self.spine - WIRE - self.paper.left() - 34,
                      self.paper.height() - 32).toRect()

    @property
    def right(self) -> QRect:
        return QRectF(self.spine + WIRE + 26, self.paper.top() + 12,
                      self.paper.right() - self.spine - WIRE - 48,
                      self.paper.height() - 26).toRect()

    @property
    def right_page(self) -> QRect:
        return QRectF(self.spine, self.paper.top(), self.paper.right() - self.spine,
                      self.paper.height()).toRect()


def draw_cover(p: QPainter, rect: QRectF, named: bool = False) -> None:
    """The cardboard; with its name when the notebook is closed."""
    path = QPainterPath()
    path.addRoundedRect(rect, 13, 13)
    sketch.shadow(p, path, 13, 40)
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    shine = QLinearGradient(rect.topLeft(), rect.bottomRight())
    shine.setColorAt(0, COVER.lighter(128))
    shine.setColorAt(0.5, COVER)
    shine.setColorAt(1, COVER.darker(118))
    p.setPen(Qt.NoPen)
    p.setBrush(shine)
    p.drawPath(path)
    p.setClipPath(path)
    sketch.stroke(p, sketch.hatch(rect, 12, 9), QColor(255, 255, 255, 9), 2, False)
    p.restore()
    inner = rect.adjusted(4, 4, -4, -4)
    frame = QPainterPath()
    frame.addRoundedRect(inner, 10, 10)
    sketch.stroke(p, frame, QColor(255, 255, 255, 46), 1.2, False)
    if named:
        _cover_name(p, rect)


def _cover_name(p: QPainter, rect: QRectF) -> None:
    label = QRectF(0, 0, rect.width() * 0.66, rect.height() * 0.3)
    label.moveCenter(QPointF(rect.center().x() + rect.width() * 0.02, rect.top()
                             + rect.height() * 0.36))
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    sketch.stroke(p, sketch.box(label, 3), GOLD, 2.4)
    sketch.stroke(p, sketch.box(label.adjusted(8, 8, -8, -8), 4), QColor(232, 191, 90, 130), 1.2)
    font = sketch.title(label.height() * 0.34)
    while QFontMetrics(font).horizontalAdvance("EFELINGO") > label.width() * 0.8:
        font.setPixelSize(font.pixelSize() - 1)
    p.setFont(font)
    p.setPen(GOLD)
    p.drawText(label.adjusted(0, 0, 0, -label.height() * 0.22), Qt.AlignCenter, "EFELINGO")
    p.setFont(sketch.hand(label.height() * 0.12))
    p.setPen(QColor("#f5e6bf"))
    p.drawText(label.adjusted(0, label.height() * 0.52, 0, 0), Qt.AlignCenter, "İngilizce Defteri")
    size = rect.height() * 0.2
    doodles.draw(p, "gamepad", QRectF(rect.center().x() - size / 2, rect.top()
                                      + rect.height() * 0.66, size, size), GOLD, 2.2)
    p.restore()


def draw_page(p: QPainter, rect: QRectF, tile: QPixmap, inner_left: bool) -> None:
    """One page with its squares; it gets darker towards the wire."""
    p.save()
    p.setClipRect(rect)
    p.drawTiledPixmap(rect, tile, QPointF(0, 0))
    fold = QLinearGradient(rect.left(), 0, rect.right(), 0)
    dark, none = QColor(40, 54, 90, 34), QColor(40, 54, 90, 0)
    reach = min(0.4, 60 / max(1.0, rect.width()))
    if inner_left:
        fold.setColorAt(0, dark)
        fold.setColorAt(reach, none)
    else:
        fold.setColorAt(1 - reach, none)
        fold.setColorAt(1, dark)
    p.fillRect(rect, fold)
    p.restore()


def _stack(p: QPainter, paper: QRectF) -> None:
    """The edges of the pages below."""
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    for step in (6, 4, 2):
        under = QPainterPath()
        under.addRoundedRect(paper.adjusted(-step, 0, step, step * 0.7), 3, 3)
        p.setPen(QPen(QColor(120, 130, 155, 150), 0.8))
        p.setBrush(QColor("#eef0ea"))
        p.drawPath(under)
    p.restore()


def draw_wire(p: QPainter, plan: Plan) -> None:
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    y = plan.paper.top() + 20
    while y < plan.paper.bottom() - 14:
        for x in (plan.spine - 15, plan.spine + 15):
            p.setPen(QPen(QColor(90, 96, 112, 170), 1))
            p.setBrush(QColor(38, 46, 84))
            p.drawEllipse(QPointF(x, y), 3.6, 3.2)
        for shift in (0.0, 6.0):
            loop = QPainterPath(QPointF(plan.spine - 15, y + shift * 0.2))
            loop.cubicTo(QPointF(plan.spine - 12, y - 13 + shift), QPointF(
                plan.spine + 12, y - 13 + shift), QPointF(plan.spine + 15, y + shift * 0.2))
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(52, 58, 76), 3.4, Qt.SolidLine, Qt.RoundCap))
            p.drawPath(loop)
            p.setPen(QPen(QColor(205, 211, 224), 1.7, Qt.SolidLine, Qt.RoundCap))
            p.drawPath(loop.translated(-0.3, -0.5))
        y += LOOP
    p.restore()


def draw_book(size: QSize, ratio: float = 1.0) -> QPixmap:
    """The whole notebook, open, without what is written in it."""
    plan = Plan.of(size)
    picture = QPixmap(size * ratio)
    picture.setDevicePixelRatio(ratio)
    picture.fill(Qt.transparent)
    p = QPainter(picture)
    p.setRenderHint(QPainter.Antialiasing)
    draw_cover(p, plan.cover)
    _stack(p, plan.paper)
    tile, paper = sketch.squares(), plan.paper
    draw_page(p, QRectF(paper.left(), paper.top(), plan.spine - paper.left(), paper.height()), tile,
              False)
    draw_page(p, QRectF(plan.spine, paper.top(), paper.right() - plan.spine, paper.height()), tile,
              True)
    x = plan.spine + WIRE + 10
    for shift in (0, 3.2):
        sketch.stroke(p, sketch.line(QPointF(x + shift, paper.top()), QPointF(
            x + shift, paper.bottom()), 5, 0.3), MARGIN_LINE, 1.1, False)
    draw_wire(p, plan)
    p.end()
    return picture


def _soft(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def closed_cover(size: QSize) -> QPixmap:
    """The front of the notebook this window opens from."""
    plan = Plan.of(size)
    rect = QRectF(0, 0, plan.cover.right() - plan.spine, plan.cover.height())
    picture = QPixmap(rect.size().toSize())
    picture.fill(Qt.transparent)
    p = QPainter(picture)
    draw_cover(p, rect, named=True)
    p.end()
    return picture


def lid_place(goal: QRectF, middle: QPointF) -> QRectF:
    """Where the closed notebook lies before it opens to `goal`."""
    plan = Plan.of(goal.size().toSize())
    place = QRectF(0, 0, plan.cover.right() - plan.spine, plan.cover.height())
    place.moveCenter(middle)
    return place


def draw_opening(p: QPainter, goal: QRectF, shot: QPixmap, lid: QPixmap, part: float,
                 middle: QPointF, risen: bool = False) -> None:
    """A closed notebook comes up and opens; in the end it is the window `shot` at `goal`.

    One that has `risen` already lies there closed and only opens.
    """
    plan = Plan.of(goal.size().toSize())
    rise, turn = _soft(part / 0.5), _soft((part - 0.44) / 0.56)
    if risen:
        rise, turn = 1.0, _soft(part)
    spine, wide = plan.spine, plan.cover.right() - plan.spine
    closed = middle - QPointF(spine + wide / 2, plan.cover.center().y())
    size = 0.3 + 0.7 * rise
    ratio = shot.width() / max(1.0, goal.width())
    p.save()
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    p.setOpacity(1.0 if risen else _soft(part / 0.16))
    p.translate(middle)
    p.rotate(-8 * (1 - rise))
    p.scale(size, size)
    p.translate(-middle)
    p.translate(closed * (1 - turn) + goal.topLeft() * turn)
    right = QRectF(spine, 0, goal.width() - spine, goal.height())
    if risen:
        p.setOpacity(_soft(part / 0.2))      # the dividers come out from below the cover
    p.drawPixmap(right, shot, QRectF(spine * ratio, 0, right.width() * ratio, shot.height()))
    if risen:
        p.setOpacity(1)
    open_by = math.cos(math.pi * turn)
    if open_by > 0:
        target = QRectF(spine, plan.cover.top() - 8 * (1 - open_by), wide * open_by,
                        plan.cover.height() + 16 * (1 - open_by))
        p.drawPixmap(target, lid, QRectF(lid.rect()))
        dark = QColor(8, 12, 30, round(120 * (1 - open_by)))
    else:
        far = -open_by
        target = QRectF(spine - spine * far, -8 * (1 - far), spine * far,
                        goal.height() + 16 * (1 - far))
        p.drawPixmap(target, shot, QRectF(0, 0, spine * ratio, shot.height()))
        target = target.adjusted(target.width() * EDGE / spine, EDGE, 0, -EDGE)
        dark = QColor(8, 12, 30, round(120 * (1 - far)))
    if dark.alpha() > 0:
        p.fillRect(target, dark)
    p.restore()


class Tab(QPushButton):
    """A coloured divider that sticks out of the notebook."""

    def __init__(self, text: str, doodle: str, color: str, parent: QWidget):
        super().__init__(text, parent)
        self._doodle, self._color = doodle, QColor(color)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)

    def place(self, plan: Plan, number: int) -> None:
        start = plan.paper.right() - 4
        tall = min(52.0, (plan.paper.height() - 130) / max(1, len(TABS)))
        self.setGeometry(QRectF(start, plan.paper.top() + 70 + number * (tall + 6),
                                plan.cover.right() + TAB - start, tall).toRect())

    def text_room(self) -> int:
        return self.width() - 5 - IN - 38

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        on, near = self.isChecked(), self.underMouse() or self.hasFocus()
        out = 0 if on else IN // 2 if near else IN
        rect = QRectF(0, 2, self.width() - 5 - out, self.height() - 6)
        path = QPainterPath(rect.topLeft())
        path.lineTo(rect.right() - 12, rect.top())
        path.quadTo(rect.right(), rect.top(), rect.right(), rect.top() + 12)
        path.lineTo(rect.right(), rect.bottom() - 12)
        path.quadTo(rect.right(), rect.bottom(), rect.right() - 12, rect.bottom())
        path.lineTo(rect.bottomLeft())
        sketch.shadow(p, path, 3, 26)
        p.setPen(Qt.NoPen)
        p.setBrush(self._color if on else self._color.darker(106))
        p.drawPath(path)
        sketch.stroke(p, path, QColor(60, 62, 72, 150 if on else 90), 1.2, False)
        doodles.draw(p, self._doodle, QRectF(10, rect.center().y() - 10, 20, 20),
                     BLUE if on else PENCIL, 1.4)
        p.setFont(sketch.hand(13, on))
        p.setPen(BLUE if on else PENCIL)
        p.drawText(QRectF(35, rect.top(), rect.width() - 35, rect.height()),
                   Qt.AlignVCenter | Qt.AlignLeft, self.text())


class Turn(QWidget):
    """Shows the old page while it is turned over to the left."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._old, self._part = None, 1.0
        self._way = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=TURN_MS)
        self._way.setEasingCurve(QEasingCurve.InOutCubic)
        self._way.valueChanged.connect(self._moved)
        self._way.finished.connect(self.hide)
        self.hide()

    @property
    def running(self) -> bool:
        return self._way.state() == QVariantAnimation.Running

    def begin(self, old: QPixmap, page: QRect) -> None:
        self._way.stop()
        if not moving():
            return
        self._old = old
        self.setGeometry(page)
        self._part = 0.0
        self.show()
        self.raise_()
        self._way.start()

    def _moved(self, part) -> None:
        self._part = float(part)
        self.update()

    def paintEvent(self, event):
        if self._old is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setRenderHint(QPainter.Antialiasing)
        wide = self.width() * max(0.0, math.cos(self._part * math.pi / 2))
        lift = math.sin(self._part * math.pi) * 10
        cast = QLinearGradient(wide, 0, wide + 70, 0)
        cast.setColorAt(0, QColor(20, 28, 60, round(90 * (1 - self._part))))
        cast.setColorAt(1, QColor(20, 28, 60, 0))
        p.fillRect(QRectF(wide, 0, 70, self.height()), cast)
        target = QRectF(0, -lift / 2, wide, self.height() + lift)
        p.drawPixmap(target, self._old, QRectF(self._old.rect()))
        shade = QLinearGradient(0, 0, max(1.0, wide), 0)
        shade.setColorAt(0, QColor(20, 28, 60, round(60 * self._part)))
        shade.setColorAt(0.7, QColor(255, 255, 255, round(70 * self._part)))
        shade.setColorAt(1, QColor(20, 28, 60, round(110 * self._part)))
        p.fillRect(target, shade)


class Knob(QPushButton):
    """Small hand-drawn buttons of the window: put away and close."""

    def __init__(self, kind: str, hint: str, parent: QWidget):
        super().__init__(parent)
        self._kind = kind
        self.setFixedSize(30, 30)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(hint)
        self.setAccessibleName(hint)

    def paintEvent(self, event):
        p = QPainter(self)
        near = self.underMouse() or self.hasFocus()
        color = (sketch.RED if self._kind == "close" else BLUE) if near else PENCIL
        rect = QRectF(9, 9, 12, 12)
        if self._kind == "close":
            sketch.stroke(p, sketch.line(rect.topLeft(), rect.bottomRight(), 3), color, 2.0)
            sketch.stroke(p, sketch.line(rect.topRight(), rect.bottomLeft(), 4), color, 2.0)
        else:
            sketch.stroke(p, sketch.line(rect.bottomLeft(), rect.bottomRight(), 5), color, 2.0)
        if near:
            sketch.stroke(p, sketch.ring(QRectF(3, 3, 24, 24), 7), color, 1.3, False)
