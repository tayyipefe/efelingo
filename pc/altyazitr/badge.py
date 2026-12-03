"""The icon of the program: the notebook of the opening film, closed, with the golden E."""
import ctypes
import struct
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPainterPath, QPixmap, QTransform
from PySide6.QtWidgets import QWidget

from . import intro_logo, sketch

SIZES = (16, 20, 24, 32, 40, 48, 64, 256)
WIRE = QColor("#dfe4ee")
BIG, SMALL = -14, -34            # GCLP_HICON, GCLP_HICONSM
_handles: dict[int, int] = {}    # kept as long as the program runs


def draw(size: int) -> QImage:
    image = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size / 64, size / 64)
    p.setPen(Qt.NoPen)
    p.setBrush(sketch.COVER.darker(135))
    p.drawRoundedRect(QRectF(13, 4.5, 48, 58), 7, 7)
    if size >= 32:               # the pages; smaller icons would only get a grey edge
        p.setBrush(sketch.PAPER)
        p.drawRoundedRect(QRectF(13, 5, 45, 54), 5, 5)
    p.setBrush(sketch.COVER.lighter(135))
    p.drawRoundedRect(QRectF(8, 1.5, 48, 57), 7, 7)
    letter: QPainterPath = intro_logo.letters()["E"]
    room, shape = QRectF(18, 8.5, 34, 43), letter.boundingRect()
    grow = min(room.width() / shape.width(), room.height() / shape.height())
    place = QTransform.fromTranslate(room.center().x(), room.center().y()).scale(grow, grow)
    place.translate(-shape.center().x(), -shape.center().y())
    p.setBrush(sketch.GOLD)
    p.drawPath(place.map(letter))
    p.setBrush(WIRE)
    rings, thick = (3, 6.0) if size < 32 else (4, 4.6)
    for n in range(rings):
        y = 1.5 + 57 * (n + 1) / (rings + 1)
        p.drawRoundedRect(QRectF(2.5, y - thick / 2, 12, thick), thick / 2, thick / 2)
    p.end()
    return image


def make_icon() -> QIcon:
    icon = QIcon()
    for size in SIZES:
        icon.addPixmap(QPixmap.fromImage(draw(size)))
    return icon


def save(path: Path) -> None:
    """A Windows icon file with every size in it."""
    pictures = []
    for size in SIZES:
        buffer = QBuffer()
        buffer.open(QIODevice.WriteOnly)
        draw(size).save(buffer, "PNG")
        pictures.append(bytes(buffer.data()))
    head, start = struct.pack("<3H", 0, 1, len(SIZES)), 6 + 16 * len(SIZES)
    for size, data in zip(SIZES, pictures):
        head += struct.pack("<4B2H2I", size % 256, size % 256, 0, 0, 1, 32, len(data), start)
        start += len(data)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(head + b"".join(pictures))


def dress(widget: QWidget) -> None:
    """Call before showing. The taskbar asks a window for its icon once; a program that is busy
    starting cannot answer, and then Windows takes the one of the window class."""
    put = ctypes.windll.user32.SetClassLongPtrW
    put.argtypes, put.restype = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p], ctypes.c_void_p
    for index, size in ((BIG, 32), (SMALL, 16)):
        if size not in _handles:
            _handles[size] = draw(size).toHICON()
        put(int(widget.winId()), index, _handles[size])
