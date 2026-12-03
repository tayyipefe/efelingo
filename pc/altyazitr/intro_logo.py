"""The letters of the name as shapes, and the pictures they turn into.

Units: the line the letters stand on is 0, up is negative, a small letter is 520 high.
"""
import math

from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QFont, QPainterPath, QPolygonF, QTransform

THICK, SMALL, TALL, CAP = 130, 520, 760, 730
GAP = 52
SAMPLES = 36                     # points on every piece of a shape that changes
WIDTH = {"E": 420, "f": 330, "e": 545, "l": THICK, "i": THICK, "n": 460, "g": 535, "o": 550}
PAD_WIDTH, PAD_ROOM = 800, 60
COVER = QRectF(-105, -850, 625, 960)
COVER_ROOM = 150                 # more between the notebook and the next letter
PENCIL_TOP, PENCIL_NECK, PENCIL_TIP = -1010, -150, 40
HOLE = QPointF(275, -260)        # middle of the o
HOLE_RADIUS = 148
TAIL = (QPointF(345, -5), QPointF(590, 105), QPointF(492, -95))    # pulled out of the o
RINGS = 5


def _rect(x: float, y: float, w: float, h: float) -> QPainterPath:
    path = QPainterPath()
    path.addRect(QRectF(x, y, w, h))
    return path


def _disc(middle: QPointF, radius: float) -> QPainterPath:
    path = QPainterPath()
    path.addEllipse(middle, radius, radius)
    return path


def _letter_e() -> QPainterPath:
    middle = QPointF(272, -260)
    disc = _disc(middle, 275)
    ring = disc.subtracted(_disc(middle, HOLE_RADIUS))
    ring = ring.subtracted(_rect(272, -212, 320, 100))
    return ring.united(disc.intersected(_rect(80, -312, 480, 102)))


def _letter_f() -> QPainterPath:
    middle = QPointF(320, -535)
    hook = _disc(middle, 225).subtracted(_disc(middle, 95)).intersected(
        _rect(95, -TALL, 225, 225))
    return hook.united(_rect(95, -535, THICK, 535)).united(
        _rect(320, -TALL, 12, THICK)).united(_rect(0, -SMALL, 320, 112))


def _letter_g() -> QPainterPath:
    ring = _disc(QPointF(263, -260), 272).subtracted(_disc(QPointF(263, -260), 145))
    middle = QPointF(270, 10)
    away = QPainterPath(middle)      # where the hook has ended already
    for angle in (148, 170, 190):
        away.lineTo(middle + QPointF(math.cos(math.radians(angle)),
                                     math.sin(math.radians(angle))) * 400)
    away.closeSubpath()
    hook = _disc(middle, 265).subtracted(_disc(middle, 135)).intersected(
        _rect(0, 10, 600, 300)).subtracted(away)
    return ring.united(_rect(405, -SMALL, THICK, SMALL + 11)).united(hook)


def _letter_n() -> QPainterPath:
    path = QPainterPath()
    path.addPolygon(QPolygonF(pad(0, 0, 0)))
    path.closeSubpath()
    return path


def letters() -> dict[str, QPainterPath]:
    cap = _rect(0, -CAP, 135, CAP)
    for top, wide in ((-CAP, 410), (-425, 375), (-120, 420)):
        cap = cap.united(_rect(0, top, wide, 120))
    return {"E": cap.simplified(), "f": _letter_f(), "e": _letter_e(),
            "l": _rect(0, -TALL, THICK, TALL),
            "i": _rect(0, -SMALL, THICK, SMALL).united(_disc(QPointF(65, -680), 86)),
            "n": _letter_n(), "g": _letter_g(),
            "o": _disc(HOLE, 275).subtracted(_disc(HOLE, HOLE_RADIUS))}


# n and the gamepad ------------------------------------------------------------------
def _piece(start: tuple, *rest: tuple) -> list[QPointF]:
    """Points on a line (2 numbers) or a curve (6 numbers) after the other."""
    path = QPainterPath(QPointF(*start))
    for step in rest:
        path.lineTo(*step) if len(step) == 2 else path.cubicTo(*step)
    return [path.pointAtPercent(n / SAMPLES) for n in range(SAMPLES)]


# both start at the foot of the left leg and go round the same way
_N = (_piece((0, 0), (0, -520)),
      _piece((0, -520), (125, -520), (125, -452), (165, -505, 215, -532, 270, -532),
             (385, -532, 460, -455, 460, -320)),
      _piece((460, -320), (460, 0)), _piece((460, 0), (330, 0)),
      _piece((330, 0), (330, -295)),
      _piece((330, -295), (330, -370, 295, -412, 232, -412), (170, -412, 130, -370, 130, -290)),
      _piece((130, -290), (130, 0)), _piece((130, 0), (0, 0)))
_PAD = (_piece((40, -10), (-25, -120, 5, -330, 60, -450)),
        _piece((60, -450), (75, -500, 110, -525, 165, -525), (235, -525),
               (265, -525, 270, -500, 300, -500), (500, -500),
               (530, -500, 535, -525, 565, -525), (635, -525), (690, -525, 725, -500, 740, -450)),
        _piece((740, -450), (795, -330, 825, -120, 760, -10)),
        _piece((760, -10), (735, 62, 640, 62, 612, -5)),
        _piece((612, -5), (588, -70, 570, -158, 520, -165)),
        _piece((520, -165), (280, -165)),
        _piece((280, -165), (230, -158, 212, -70, 188, -5)),
        _piece((188, -5), (160, 62, 65, 62, 40, -10)))
# how much a piece belongs to the left leg and to the right one, at its start and at its end
_LEFT = ((1, 0.5), (0.5, 0), (0, 0), (0, 0), (0, 0), (0, 0.5), (0.5, 1), (1, 1))
_RIGHT = ((0, 0), (0, 0.5), (0.5, 1), (1, 1), (1, 0.5), (0.5, 0), (0, 0), (0, 0))


def pad(left: float, right: float, top: float) -> list[QPointF]:
    """The n while its legs and its back are pulled into a gamepad."""
    out = []
    for n, (one, other) in enumerate(zip(_N, _PAD)):
        for k in range(SAMPLES):
            u = k / SAMPLES
            of_left = _LEFT[n][0] + (_LEFT[n][1] - _LEFT[n][0]) * u
            of_right = _RIGHT[n][0] + (_RIGHT[n][1] - _RIGHT[n][0]) * u
            share = of_left * left + of_right * right + (1 - of_left - of_right) * top
            out.append(one[k] + (other[k] - one[k]) * share)
    return out


def corners(points: list[QPointF]) -> list[QPointF]:
    return points[::SAMPLES]


CROSS, BUTTONS = QPointF(206, -345), QPointF(594, -345)


def cross(size: float) -> QPainterPath:
    long, thick = 74 * size, 50 * size
    return _rect(CROSS.x() - long, CROSS.y() - thick / 2, 2 * long, thick).united(
        _rect(CROSS.x() - thick / 2, CROSS.y() - long, thick, 2 * long))


def button(number: int, size: float) -> QPainterPath:
    x, y = ((0, -1), (1, 0), (0, 1), (-1, 0))[number]
    return _disc(BUTTONS + QPointF(72 * x, 72 * y), 33 * size)


# o and the speech bubble ----------------------------------------------------------------
def tail() -> QPainterPath:
    path = QPainterPath(TAIL[0])
    path.cubicTo(QPointF(430, 35), QPointF(510, 85), TAIL[1])
    path.cubicTo(QPointF(545, 45), QPointF(520, -20), TAIL[2])
    path.lineTo(HOLE + QPointF(90, 180))
    path.closeSubpath()
    return path


def tail_line() -> QPainterPath:
    path = QPainterPath(TAIL[0])
    path.cubicTo(QPointF(430, 35), QPointF(510, 85), TAIL[1])
    path.cubicTo(QPointF(545, 45), QPointF(520, -20), TAIL[2])
    return path


def word_in_bubble(text: str) -> QPainterPath:
    """Fits into the hole of the o, its middle at 0."""
    font = QFont("Segoe UI", weight=QFont.Black)
    font.setPixelSize(100)
    path = QPainterPath()
    path.addText(0, 0, font, text)
    box = path.boundingRect()
    size = min(228 / box.width(), 120 / box.height())
    return QTransform().scale(size, size).translate(-box.center().x(), -box.center().y()).map(path)


# l and the pencil -------------------------------------------------------------------------
def pencil(grow: float, tip: float) -> tuple[QPainterPath, QPainterPath]:
    """What is black and what is white of it; the point is at (65, PENCIL_TIP)."""
    top = -TALL + (PENCIL_TOP + TALL) * grow
    neck, point = PENCIL_NECK * tip, PENCIL_TIP * tip
    half = THICK / 2
    body = QPainterPath(QPointF(0, top))
    body.lineTo(THICK, top)
    body.lineTo(THICK, neck)
    body.lineTo(half + half * (1 - tip), point)
    body.lineTo(half - half * (1 - tip), point)
    body.lineTo(0, neck)
    body.closeSubpath()
    white = QPainterPath()
    if tip > 0:
        share = 0.6       # of the point that is wood
        low = neck + (point - neck) * share
        inner = 0.5 * THICK * (1 - share)
        wood = QPainterPath(QPointF(20, neck + 6))
        wood.lineTo(THICK - 20, neck + 6)
        wood.lineTo(half + inner - 7, low)
        wood.lineTo(half - inner + 7, low)
        wood.closeSubpath()
        white = QTransform().translate(half, neck).scale(tip, tip).translate(-half, -neck).map(wood)
        white.addRect(QRectF(0, top + 120, THICK, 22 * tip))
        white.addRect(QRectF(0, top + 168, THICK, 22 * tip))
    return body, white


# E and the notebook -------------------------------------------------------------------------
def cover() -> QPainterPath:
    path = QPainterPath()
    path.addRoundedRect(COVER, 70, 70)
    return path


def ring(number: int) -> QRectF:
    step = COVER.height() / (RINGS + 1)
    y = COVER.top() + step * (number + 1)
    return QRectF(COVER.left() - 48, y - 21, 118, 42)


# the whole name -----------------------------------------------------------------------------
def places(word: str, to_pad: float, to_cover: float) -> tuple[list[float], float, float]:
    """Where every letter begins, and where the name begins and ends."""
    out, x = [], 0.0
    for n, letter in enumerate(word):
        out.append(x)
        wide = WIDTH[letter]
        if letter == "n":
            x += to_pad * PAD_ROOM * 0.2
            out[-1] = x
            wide += (PAD_WIDTH - wide) * to_pad
        x += wide + GAP
        if letter == "E":
            x += COVER_ROOM * to_cover
    return out, (COVER.left() - 48) * to_cover, x - GAP
