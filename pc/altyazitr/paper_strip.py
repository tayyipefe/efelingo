"""Subtitles on a strip of paper torn out of the notebook."""
from PySide6.QtCore import QPointF, QRect, QRectF
from PySide6.QtGui import QFont, QPainter

from . import sketch
from .overlay import make_font
from .settings import PROFILE_DEFAULTS


def paper_font(profile: dict, pixels: float) -> QFont:
    """Handwriting, unless the player has chosen other letters."""
    if profile["font_family"] != PROFILE_DEFAULTS["font_family"]:
        return make_font(profile, pixels)
    return sketch.hand(max(8, pixels * 0.92), profile["bold"])


def draw_strip(p: QPainter, rect: QRect, seed: int = 0) -> None:
    sheet = QRectF(rect).adjusted(-6, -1, 6, 1)
    path = sketch.torn(sheet, seed or rect.width(), 1.8, "lr")
    sketch.shadow(p, path, 4, 60)
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setClipPath(path)
    p.fillRect(sheet.adjusted(-4, -4, 4, 4), sketch.PAPER)
    step = max(16.0, rect.height() / max(1, round(rect.height() / 22)))
    y = sheet.top() + step
    while y < sheet.bottom():
        sketch.stroke(p, sketch.line(QPointF(sheet.left(), y), QPointF(sheet.right(), y), int(y), 0.2),
                      sketch.GRID, 1, False)
        y += step
    p.restore()
