"""Pens and paper: everything the player sees is drawn by hand with these few strokes.

Every stroke gets a seed, so the same thing always looks the same and nothing trembles.
"""
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontDatabase, QPainter, QPainterPath, QPen, QPixmap,
                           QPolygonF)

PAPER, GRID = QColor("#fbfcf8"), QColor("#d5e4f0")
MARGIN_LINE = QColor("#f0a3a0")
BLUE = QColor("#1c3c9e")          # ballpoint: what is written
PENCIL = QColor("#4b4d55")        # labels
FAINT = QColor("#8a8d96")         # notes, what cannot be used now
RED = QColor("#d7342b")           # the teacher's pen: what is chosen
MARKER = QColor("#ffe45c")        # highlighter
COVER, GOLD = QColor("#202c5c"), QColor("#e8bf5a")
HAND, TITLE = "Segoe Print", "Ink Free"
FALLBACK = "Comic Sans MS"


def _family(name: str) -> str:
    return name if name in QFontDatabase.families() else FALLBACK


def hand(pixels: float, bold: bool = False) -> QFont:
    font = QFont(_family(HAND))
    font.setPixelSize(max(1, round(pixels)))
    font.setBold(bold)
    return font


def title(pixels: float, bold: bool = True) -> QFont:
    font = QFont(_family(TITLE))
    font.setPixelSize(max(1, round(pixels)))
    font.setBold(bold)
    return font


# strokes -----------------------------------------------------------------------------
def line(a: QPointF, b: QPointF, seed: int = 0, wild: float = 1.0) -> QPainterPath:
    """A line drawn without a ruler."""
    rng = random.Random(seed)
    dx, dy = b.x() - a.x(), b.y() - a.y()
    length = math.hypot(dx, dy) or 1.0
    off = wild * min(1.5, length / 40 + 0.3)
    across = QPointF(-dy / length, dx / length)
    if length > 130:        # a long line wanders a little
        count = round(length / 65)
        return smooth([a + (b - a) * (i / count) + across * rng.uniform(-off, off) * 0.75
                       for i in range(count + 1)])

    def near(share: float, much: float) -> QPointF:
        return (QPointF(a.x() + dx * share, a.y() + dy * share)
                + across * rng.uniform(-much, much))
    path = QPainterPath(near(0, off * 0.6))
    path.cubicTo(near(0.33, off * 1.4), near(0.67, off * 1.4), near(1, off * 0.6))
    return path


def smooth(points: list[QPointF]) -> QPainterPath:
    """One soft curve through all the points."""
    path = QPainterPath(points[0])
    last = len(points) - 1
    for i in range(last):
        before, a, b = points[max(0, i - 1)], points[i], points[i + 1]
        after = points[min(last, i + 2)]
        path.cubicTo(a + (b - before) / 6, b - (after - a) / 6, b)
    return path


def box(rect: QRectF, seed: int = 0, wild: float = 1.0, over: float = 2.0) -> QPainterPath:
    """Four lines that run a little past their corners."""
    rng = random.Random(seed)
    path = QPainterPath()
    corners = [rect.topLeft(), rect.topRight(), rect.bottomRight(), rect.bottomLeft()]
    for i, a in enumerate(corners):
        b = corners[(i + 1) % 4]
        way = b - a
        length = math.hypot(way.x(), way.y()) or 1.0
        way = way / length
        path.addPath(line(a - way * rng.uniform(0, over), b + way * rng.uniform(0, over),
                          seed * 7 + i, wild))
    return path


def ring(rect: QRectF, seed: int = 0, part: float = 1.0) -> QPainterPath:
    """The circle around a right answer; `part` of it is drawn already."""
    rng = random.Random(seed)
    center, rx, ry = rect.center(), rect.width() / 2, rect.height() / 2
    start, turn = rng.uniform(3.6, 4.0), 2 * math.pi * 1.1
    lean, points, steps = rng.uniform(-0.05, 0.05), [], 30
    for i in range(max(2, round(steps * part)) + 1):
        share = i / steps
        angle = start + turn * share
        swell = 1 + 0.05 * math.sin(angle * 2 + seed) + 0.07 * (share - 0.5)
        x, y = math.cos(angle) * rx * swell, math.sin(angle) * ry * swell
        points.append(center + QPointF(x - y * lean * 2, y + x * lean))
    return smooth(points)


def tick(rect: QRectF, part: float = 1.0) -> QPainterPath:
    """A tick that leaves its box, like the teacher's."""
    w, h = rect.width(), rect.height()
    spots = [(0.08, 0.5), (0.24, 0.66), (0.4, 0.88), (0.62, 0.42), (0.88, 0.02), (1.14, -0.3)]
    count = max(2, round(len(spots) * part))
    return smooth([QPointF(rect.x() + x * w, rect.y() + y * h) for x, y in spots[:count]])


def wave(a: QPointF, wide: float, seed: int = 0, high: float = 2.4) -> QPainterPath:
    """The line under a title."""
    rng = random.Random(seed)
    count = max(3, round(wide / 26))
    return smooth([QPointF(a.x() + wide * i / count, a.y() + rng.uniform(-high, high) / 2
                           + (high / 2 if i % 2 else -high / 2)) for i in range(count + 1)])


def hatch(rect: QRectF, seed: int = 0, gap: float = 7.0, slant: float = 0.6) -> QPainterPath:
    """Pencil shading from one corner to the other."""
    rng = random.Random(seed)
    path, x = QPainterPath(), rect.left() - rect.height() * slant
    while x < rect.right():
        low = QPointF(x + rng.uniform(-1, 1), rect.bottom() + rng.uniform(-2, 1))
        high = QPointF(x + rect.height() * slant + rng.uniform(-1, 1),
                       rect.top() + rng.uniform(-1, 2))
        path.addPath(line(low, high, rng.randrange(10 ** 6), 0.8))
        x += gap * rng.uniform(0.8, 1.2)
    return path


def torn(rect: QRectF, seed: int = 0, rough: float = 2.2, sides: str = "tb") -> QPainterPath:
    """A piece of paper torn off by hand at the sides named: t, b, l, r."""
    rng = random.Random(seed)

    def edge(a: QPointF, b: QPointF, tear: bool, across: QPointF) -> list[QPointF]:
        if not tear:
            return [a]
        length = math.hypot(b.x() - a.x(), b.y() - a.y())
        count = max(2, round(length / 7))
        return [a + (b - a) * (i / count) + across * rng.uniform(-rough, rough)
                for i in range(count)]
    up, side = QPointF(0, 1), QPointF(1, 0)
    points = (edge(rect.topLeft(), rect.topRight(), "t" in sides, up)
              + edge(rect.topRight(), rect.bottomRight(), "r" in sides, side)
              + edge(rect.bottomRight(), rect.bottomLeft(), "b" in sides, up)
              + edge(rect.bottomLeft(), rect.topLeft(), "l" in sides, side))
    path = QPainterPath()
    path.addPolygon(QPolygonF(points))
    path.closeSubpath()
    return path


# painting ------------------------------------------------------------------------------
def stroke(p: QPainter, path: QPainterPath, color: QColor, width: float = 1.6,
           twice: bool = True) -> None:
    """A pen goes over its line once and, with a lighter hand, once more."""
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(color, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPath(path)
    if twice:
        light = QColor(color)
        light.setAlpha(color.alpha() * 2 // 5)
        p.setPen(QPen(light, width * 0.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.translate(0.9, 0.7)
        p.drawPath(path)
    p.restore()


def mark(p: QPainter, rect: QRectF, color: QColor = MARKER, seed: int = 0,
         strength: int = 190) -> None:
    """One swipe of the highlighter; what is written under it stays readable."""
    rng = random.Random(seed)
    low = rect.height() * 0.12
    points = [rect.topLeft() + QPointF(rng.uniform(-4, 0), rng.uniform(0, low)),
              rect.topLeft() + QPointF(rect.width() * 0.5, rng.uniform(-low, low) / 2),
              rect.topRight() + QPointF(rng.uniform(0, 5), rng.uniform(-low, low)),
              rect.bottomRight() + QPointF(rng.uniform(-3, 4), rng.uniform(-low, 0)),
              rect.bottomLeft() + QPointF(rect.width() * 0.5, rng.uniform(-low, low) / 2),
              rect.bottomLeft() + QPointF(rng.uniform(-4, 2), rng.uniform(-low, low) / 2)]
    path = QPainterPath()
    path.addPolygon(QPolygonF(points))
    path.closeSubpath()
    ink = QColor(color)
    ink.setAlpha(strength)
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setCompositionMode(QPainter.CompositionMode_Multiply)
    p.setPen(Qt.NoPen)
    p.setBrush(ink)
    p.drawPath(path)
    p.restore()


def shadow(p: QPainter, path: QPainterPath, deep: float = 5.0, strength: int = 26) -> None:
    """A soft shadow below a piece of paper."""
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(Qt.NoBrush)
    steps = 5
    for i in range(steps, 0, -1):
        wide = deep * 2 * i / steps
        p.setPen(QPen(QColor(10, 16, 40, round(strength / steps * 2)), wide, Qt.SolidLine,
                      Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(path.translated(0, deep * 0.35))
    p.restore()


def squares(size: int = 22, paper: QColor = PAPER, grid: QColor = GRID) -> QPixmap:
    """One tile of squared paper, big enough that its spots do not repeat visibly."""
    count = 12
    tile = QPixmap(size * count, size * count)
    tile.fill(paper)
    p = QPainter(tile)
    rng = random.Random(4)
    for i in range(count):
        pen = QColor(grid)
        pen.setAlpha(rng.randrange(150, 215))
        p.setPen(QPen(pen, 1))
        p.drawLine(0, i * size, tile.width(), i * size)
        p.drawLine(i * size, 0, i * size, tile.height())
    p.setPen(Qt.NoPen)
    for _ in range(260):                       # fibres
        tone = rng.choice((QColor(120, 110, 90, 10), QColor(255, 255, 255, 70)))
        p.setBrush(tone)
        p.drawEllipse(QPointF(rng.uniform(0, tile.width()), rng.uniform(0, tile.height())),
                      rng.uniform(0.6, 2.2), rng.uniform(0.4, 1.2))
    p.end()
    return tile


def sticky(p: QPainter, rect: QRectF, color: QColor, seed: int = 0) -> QPainterPath:
    """A sticky note whose lower corner bends up a little."""
    path = QPainterPath(rect.topLeft())
    path.lineTo(rect.topRight())
    path.lineTo(rect.bottomRight() - QPointF(0, 3))
    path.quadTo(rect.center().x(), rect.bottom() + 3, rect.left(), rect.bottom() - 1)
    path.closeSubpath()
    shadow(p, path, 7, 34)
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    p.drawPath(path)
    p.setBrush(QColor(0, 0, 0, 12))
    p.drawRect(QRectF(rect.left(), rect.top(), rect.width(), min(22.0, rect.height() / 4)))
    p.restore()
    return path


def tape(p: QPainter, middle: QPointF, wide: float = 74, turn: float = -4) -> None:
    """A strip of see-through tape."""
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.translate(middle)
    p.rotate(turn)
    strip = torn(QRectF(-wide / 2, -11, wide, 22), 5, 1.6, "lr")
    p.setPen(QPen(QColor(150, 140, 100, 60), 1))
    p.setBrush(QColor(244, 232, 180, 150))
    p.drawPath(strip)
    p.restore()


def typed(font: QFont, text: str, at: QPointF) -> QPainterPath:
    path = QPainterPath()
    path.addText(at, font, text)
    return path
