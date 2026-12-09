"""Small drawings in the notebook. All of them are made for a box of 100 x 100."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath

from . import sketch


def _curve(*points) -> QPainterPath:
    return sketch.smooth([QPointF(x, y) for x, y in points])


def _line(x0, y0, x1, y1, seed=1) -> QPainterPath:
    return sketch.line(QPointF(x0, y0), QPointF(x1, y1), seed, 0.8)


def gamepad() -> list[QPainterPath]:
    body = _curve((28, 30), (50, 34), (72, 30), (88, 42), (95, 70), (86, 80), (72, 66), (50, 63),
                  (28, 66), (14, 80), (5, 70), (12, 42), (28, 30))
    return [body, _line(30, 42, 30, 56), _line(23, 49, 37, 49, 2),
            sketch.ring(QRectF(66, 40, 8, 8), 1), sketch.ring(QRectF(75, 47, 8, 8), 2),
            sketch.ring(QRectF(44, 46, 5, 5), 3), sketch.ring(QRectF(53, 46, 5, 5), 4)]


def television() -> list[QPainterPath]:
    return [sketch.box(QRectF(8, 22, 84, 54), 3), _line(38, 88, 62, 88), _line(46, 76, 44, 88, 2),
            _line(54, 76, 56, 88, 3), _line(22, 64, 78, 64, 4), _line(32, 55, 68, 55, 5)]


def lines() -> list[QPainterPath]:
    return [sketch.box(QRectF(8, 30, 84, 44), 4), _line(20, 46, 80, 46, 2), _line(20, 60, 62, 60, 5)]


def pin() -> list[QPainterPath]:
    return [_curve((50, 92), (34, 66), (24, 48), (26, 28), (50, 14), (74, 28), (76, 48), (66, 66),
                   (50, 92)), sketch.ring(QRectF(40, 32, 20, 20), 2)]


def pencil() -> list[QPainterPath]:
    return [_line(20, 80, 28, 58), _line(28, 58, 72, 14, 2), _line(72, 14, 86, 28, 3),
            _line(86, 28, 42, 72, 4), _line(42, 72, 20, 80, 5), _line(28, 58, 42, 72, 6),
            _line(64, 22, 78, 36, 7), _line(20, 90, 80, 90, 8)]


def talk() -> list[QPainterPath]:
    bubble = _curve((20, 58), (8, 40), (18, 16), (46, 10), (78, 14), (92, 34), (82, 56), (54, 62),
                    (40, 62))
    tail = _curve((40, 62), (32, 78), (20, 84), (26, 70), (20, 58))
    return [bubble, tail, _curve((30, 46), (38, 24), (46, 46)), _line(33, 39, 43, 39),
            _line(58, 30, 78, 30, 2), _line(58, 42, 72, 42, 3)]


def disk() -> list[QPainterPath]:
    return [sketch.box(QRectF(14, 14, 72, 72), 2), sketch.box(QRectF(30, 14, 40, 24), 4),
            sketch.box(QRectF(26, 52, 48, 34), 6), _line(34, 62, 66, 62), _line(34, 72, 60, 72, 2),
            _line(56, 20, 56, 32, 3)]


def glass() -> list[QPainterPath]:
    return [sketch.ring(QRectF(14, 12, 52, 52), 2), _line(60, 60, 88, 88), _line(64, 56, 91, 83, 2),
            _curve((26, 34), (30, 26), (40, 22))]


def robot() -> list[QPainterPath]:
    return [sketch.box(QRectF(28, 24, 44, 30), 2), sketch.ring(QRectF(37, 33, 9, 9), 2),
            sketch.ring(QRectF(54, 33, 9, 9), 3), _line(50, 24, 50, 12), sketch.ring(
                QRectF(46, 5, 8, 8), 5), sketch.box(QRectF(34, 56, 32, 24), 7),
            _line(42, 80, 40, 94, 2), _line(58, 80, 60, 94, 3), _curve((34, 62), (22, 68), (20, 80)),
            _curve((66, 62), (78, 56), (84, 44)), _line(42, 47, 58, 47, 4)]


def star() -> list[QPainterPath]:
    return [_line(50, 8, 62, 40), _line(62, 40, 94, 40, 2), _line(94, 40, 68, 60, 3),
            _line(68, 60, 78, 92, 4), _line(78, 92, 50, 72, 5), _line(50, 72, 22, 92, 6),
            _line(22, 92, 32, 60, 7), _line(32, 60, 6, 40, 8), _line(6, 40, 38, 40, 9),
            _line(38, 40, 50, 8, 10)]


def speaker() -> list[QPainterPath]:
    """A loudspeaker with its sound waves, for Dublaj."""
    cone = _curve((12, 38), (30, 38), (54, 16), (54, 50), (54, 84), (30, 62), (12, 62), (12, 38))
    return [cone, _curve((66, 36), (74, 50), (66, 64)), _curve((76, 24), (90, 50), (76, 76))]


ALL = {f.__name__: f for f in (gamepad, television, lines, pin, pencil, talk, disk, glass, robot,
                                star, speaker)}


def draw(p: QPainter, name: str, rect: QRectF, color: QColor, width: float = 1.6) -> None:
    size = min(rect.width(), rect.height())
    scale = size / 100
    p.save()
    p.setBrush(Qt.NoBrush)
    p.translate(rect.center().x() - size / 2, rect.center().y() - size / 2)
    p.scale(scale, scale)
    for path in ALL[name]():
        sketch.stroke(p, path, color, width / scale, False)
    p.restore()
