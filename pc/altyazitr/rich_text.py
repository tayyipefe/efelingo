"""Lines of words, speaker names and button pictures: measuring, wrapping and drawing."""
import re
from dataclasses import dataclass

import numpy as np
from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QImage, QPainter, QPainterPath, QPen

from .buttons import MARK, TOKEN
from .text_logic import split_speaker

ICON = 1.28     # size of a button picture compared with the letters


@dataclass(frozen=True)
class Piece:
    text: str
    kind: str = "text"         # text | name | icon
    icon: int | None = None    # number of the button picture, None: draw the button's name


Word = list[Piece]
Lines = list[list[Word]]


def _words(text: str, pictures: int) -> list[Word]:
    speaker, body = split_speaker(text)
    if speaker is not None and not re.search(r"[a-zçğıöşü]", body):
        speaker, body = None, text  # a label such as "NEW: MAP", not a talk
    words: list[Word] = []
    if speaker is not None:
        words += [[Piece(x, "name")] for x in f"{speaker}:".split()]
    tokens = TOKEN.findall(body)
    use = pictures if len(tokens) <= pictures and (
        len(tokens) == pictures or all(t == "*" for t in tokens)) else 0
    number = 0
    for raw in body.split():
        word: Word = []
        for part in re.split(r"(\[[^\[\]\s]{1,10}\])", raw):
            token = TOKEN.fullmatch(part)
            if token is None:
                if part:
                    word.append(Piece(part))
                continue
            picture = number if number < use else None
            number += 1
            if picture is not None or part != MARK:
                word.append(Piece(part, "icon", picture))
        if word:
            words.append(word)
    return words


def _piece_width(piece: Piece, metrics: QFontMetrics, wide: dict[int, float]) -> float:
    if piece.kind == "icon":
        tall = metrics.height() * 0.75 * ICON
        if piece.icon is not None:
            return tall * wide.get(piece.icon, 1.0)
        return metrics.horizontalAdvance(piece.text[1:-1]) + 0.7 * tall
    return metrics.horizontalAdvance(piece.text)


def _word_width(word: Word, metrics: QFontMetrics, wide: dict[int, float]) -> float:
    return sum(_piece_width(p, metrics, wide) for p in word)


def rich_lines(text: str, font: QFont, width: float, pictures: int = 0,
               wide: dict[int, float] | None = None) -> Lines:
    metrics, wide = QFontMetrics(font), wide or {}
    space = metrics.horizontalAdvance(" ")
    lines: Lines = [[]]
    used = 0.0
    for word in _words(text, pictures):
        need = _word_width(word, metrics, wide)
        if lines[-1] and used + space + need > width:
            lines.append([])
            used = 0.0
        used += need + (space if lines[-1] else 0)
        lines[-1].append(word)
    return lines


def even_lines(text: str, font: QFont, width: float, pictures: int = 0,
               wide: dict[int, float] | None = None) -> Lines:
    """As few lines as fit, without a lonely word in the last one."""
    lines = best = rich_lines(text, font, width, pictures, wide)
    low, high = width / 2, width
    while len(lines) > 1 and high - low > 4:
        middle = (low + high) / 2
        tried = rich_lines(text, font, middle, pictures, wide)
        if len(tried) == len(lines):
            best, high = tried, middle
        else:
            low = middle
    return best


def line_width(line: list[Word], font: QFont, wide: dict[int, float] | None = None) -> float:
    metrics = QFontMetrics(font)
    return (sum(_word_width(w, metrics, wide or {}) for w in line)
            + metrics.horizontalAdvance(" ") * max(0, len(line) - 1))


def plain_lines(lines: Lines) -> list[str]:
    return [" ".join("".join(p.text for p in word) for word in line) for line in lines]


def cut_lines(lines: Lines, most: int) -> Lines:
    if len(lines) <= most:
        return lines
    kept = lines[:most]
    kept[-1] = kept[-1][:-1] + [[Piece("…")]] if len(kept[-1]) > 1 else kept[-1]
    return kept


def draw_rich(painter: QPainter, rect: QRect, lines: Lines, font: QFont, color: QColor,
              name_color: QColor, profile: dict, align: str, icons: tuple = ()) -> None:
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.SmoothPixmapTransform)
    metrics = QFontMetrics(font)
    space, wide = metrics.horizontalAdvance(" "), icon_shapes(icons)
    top = rect.top() + (rect.height() - metrics.lineSpacing() * len(lines)) / 2
    paths = {"text": QPainterPath(), "name": QPainterPath()}
    pictures = []
    for number, line in enumerate(lines):
        x = float(rect.left())
        if align == "center":
            x += (rect.width() - line_width(line, font, wide)) / 2
        base = top + number * metrics.lineSpacing() + metrics.ascent()
        for word in line:
            for piece in word:
                need = _piece_width(piece, metrics, wide)
                if piece.kind == "icon":
                    tall = metrics.height() * 0.75 * ICON
                    middle = base - metrics.capHeight() / 2
                    pictures.append((piece, QRectF(x, middle - tall / 2, need, tall)))
                else:
                    paths[piece.kind].addText(x, base, font, piece.text)
                x += need
            x += space
    edge = QColor(0, 0, 0) if color.lightness() > 127 else QColor(255, 255, 255)
    for kind, path in paths.items():
        ink = name_color if kind == "name" else color
        if profile["shadow"]:
            shade = QColor(edge)
            shade.setAlpha(150)
            painter.fillPath(path.translated(2, 2), shade)
        if profile["outline"]:
            painter.strokePath(path, QPen(edge, max(2, font.pixelSize() / 10), Qt.SolidLine,
                                          Qt.RoundCap, Qt.RoundJoin))
        painter.fillPath(path, ink)
    for piece, place in pictures:
        if piece.icon is not None:
            _draw_picture(painter, place, icons[piece.icon])
        else:
            _draw_badge(painter, place, piece.text[1:-1], font)


def icon_shapes(icons: tuple) -> dict[int, float]:
    return {i: x.shape[1] / max(1, x.shape[0]) for i, x in enumerate(icons)}


def _draw_picture(painter: QPainter, place: QRectF, icon: np.ndarray) -> None:
    tall, wide = icon.shape[:2]
    image = QImage(icon.data, wide, tall, wide * 4, QImage.Format_ARGB32)
    painter.drawImage(place, image)


def _draw_badge(painter: QPainter, place: QRectF, name: str, font: QFont) -> None:
    painter.setPen(QPen(QColor(255, 255, 255), 2))
    painter.setBrush(QColor(30, 30, 34, 230))
    painter.drawRoundedRect(place, place.height() * 0.3, place.height() * 0.3)
    small = QFont(font)
    small.setPixelSize(max(8, round(font.pixelSize() * 0.78)))
    painter.setFont(small)
    painter.drawText(place, Qt.AlignCenter, name)
