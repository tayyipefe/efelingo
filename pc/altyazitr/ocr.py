"""Windows OCR with line boxes in source-image pixels."""
import asyncio
import math
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace

import cv2
import numpy as np
import winocr

from .language import english_share

Box = tuple[float, float, float, float]
MIN_ANGLE = 0.5     # degrees; smaller turns do not move a box visibly
MAX_ANGLE = 30.0    # steeper turns make the size formula useless
cv2.setNumThreads(2)  # more threads only burn the processor on pictures this small
LETTER_STROKE = 40  # stroke brightness that belongs to a letter
WORD_GAP = 1.6      # widest space between two words, in line heights
SENTENCE_GAP = 6    # unread part of a sentence that certainly goes on, in line heights
MAX_PIECE_GAP = 15  # widest unread part of one line, in line heights
FULLER_STEP = 60    # pixels of text that make one reading the fuller one


@dataclass(frozen=True)
class OcrLine:
    text: str
    x: float
    y: float
    width: float
    height: float
    words: tuple = ()   # (text, box) of every word
    icons: tuple = ()   # boxes of button pictures inside the text


LIGHT_TEXT_MIN = 165  # darkest channel of light subtitle pixels


def isolate_light_text(bgr: np.ndarray) -> np.ndarray:
    """Turn light text on a busy game picture into black text on white.

    Helps button labels over moving scenery, but measured worse than the untouched
    picture on boxed subtitles (0.39 vs 0.85 similarity), so it is off by default.
    """
    mask = np.where(bgr.min(axis=2) > LIGHT_TEXT_MIN, 0, 255).astype(np.uint8)
    return cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR)


def stroke_size(picture_height: int) -> int:
    """Widest letter stroke to look for; always odd."""
    return max(9, round(21 * picture_height / 1080) // 2 * 2 + 1)


def strokes(bgr: np.ndarray, light: bool, size: int) -> np.ndarray:
    """Thin light (or dark) lines stay bright, wide shapes become black."""
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size))
    blue, green, red = cv2.split(bgr)
    if light:
        return cv2.morphologyEx(cv2.min(cv2.min(blue, green), red), cv2.MORPH_TOPHAT, kernel)
    return cv2.morphologyEx(cv2.max(cv2.max(blue, green), red), cv2.MORPH_BLACKHAT, kernel)


def light_strokes(bgr: np.ndarray, size: int = 21) -> np.ndarray:
    """Dark letters on white, made from light text over a busy picture."""
    return _as_print(strokes(bgr, True, size))


def _as_print(lines: np.ndarray) -> np.ndarray:
    found = cv2.normalize(lines, None, 0, 255, cv2.NORM_MINMAX)
    return cv2.cvtColor(255 - found, cv2.COLOR_GRAY2BGR)


def level_box(box: Box, angle: float, size: tuple[int, int]) -> Box:
    """Windows OCR turns the picture when text looks tilted; turn its box back."""
    if abs(angle) < MIN_ANGLE:
        return box
    x, y, w, h = box
    turn = math.radians(angle)
    cos, sin = math.cos(turn), math.sin(turn)
    from_x, from_y = x + w / 2 - size[0] / 2, y + h / 2 - size[1] / 2
    center_x = from_x * cos - from_y * sin + size[0] / 2
    center_y = from_x * sin + from_y * cos + size[1] / 2
    if abs(angle) <= MAX_ANGLE:  # level text gets a taller box when the picture is turned
        tilt, side, double = abs(cos), abs(sin), math.cos(2 * turn)
        real_w, real_h = (w * tilt - h * side) / double, (h * tilt - w * side) / double
        w, h = max(real_w, 0.5 * w), max(real_h, 0.4 * h)
    return center_x - w / 2, center_y - h / 2, w, h


async def _run(image):
    return await winocr.recognize_cv2(image, "en-US")


def _read_words(bgr: np.ndarray, zoom: float) -> list[tuple[str, list[tuple[str, Box]]]]:
    """Lines of words with boxes in source-image pixels."""
    big = cv2.resize(bgr, None, fx=zoom, fy=zoom, interpolation=cv2.INTER_CUBIC)
    result = asyncio.run(_run(big))
    angle, size = result.text_angle or 0.0, (big.shape[1], big.shape[0])
    lines = []
    for line in result.lines:
        words = []
        for word in line.words:
            b = word.bounding_rect
            box = level_box((b.x, b.y, b.width, b.height), angle, size)
            words.append((word.text, tuple(v / zoom for v in box)))
        lines.append((line.text, words))
    return lines


def _merge(text: str, boxes: list[Box]) -> OcrLine:
    left, top = min(b[0] for b in boxes), min(b[1] for b in boxes)
    right, bottom = max(b[0] + b[2] for b in boxes), max(b[1] + b[3] for b in boxes)
    return OcrLine(text, left, top, right - left, bottom - top)


def read_lines(bgr: np.ndarray, scale: float = 2.0) -> list[OcrLine]:
    return [_merge(text, [box for _, box in words])
            for text, words in _read_words(bgr, scale) if words]


def read_segments(bgr: np.ndarray, zoom: float, gap: float = WORD_GAP) -> list[OcrLine]:
    """Like read_lines, but a line is cut where a wide space separates two columns."""
    segments = []
    for _, line in _read_words(bgr, zoom):
        words: list[tuple[str, Box]] = []
        for text, box in line:
            if words:
                last = words[-1][1]
                if box[0] - (last[0] + last[2]) > gap * max(box[3], last[3]):
                    segments.append(_join(words))
                    words = []
            words.append((text, box))
        if words:
            segments.append(_join(words))
    return segments


def _join(words: list[tuple[str, Box]]) -> OcrLine:
    line = _merge(" ".join(text for text, _ in words), [box for _, box in words])
    return replace(line, words=tuple(words))


def _meet(a: OcrLine, b: OcrLine) -> bool:
    down = min(a.y + a.height, b.y + b.height) - max(a.y, b.y)
    across = min(a.x + a.width, b.x + b.width) - max(a.x, b.x)
    return across > 0 and down > 0.5 * min(a.height, b.height)


def merge_segments(first: list[OcrLine], second: list[OcrLine]) -> list[OcrLine]:
    """Two readings of one picture; at each place the fuller, then the better one stays."""
    groups: list[tuple[list[OcrLine], list[OcrLine]]] = []
    for index, reading in enumerate((first, second)):
        for line in reading:
            near = [g for g in groups if any(_meet(line, x) for x in g[0] + g[1])]
            group = ([x for g in near for x in g[0]], [x for g in near for x in g[1]])
            group[index].append(line)
            groups = [g for g in groups if g not in near] + [group]
    return [line for group in groups for line in max(group, key=_worth)]


def _worth(lines: list[OcrLine]) -> tuple[float, float]:
    letters = sum(c.isalnum() for x in lines for c in x.text)
    width = sum(x.width for x in lines)
    return (0.0, 0.0) if not letters else (
        round(width / FULLER_STEP), english_share(" ".join(x.text for x in lines)))


def join_pieces(segments: list[OcrLine], lines: np.ndarray) -> list[OcrLine]:
    """Two pieces in one row belong together when the gap between them also holds letters."""
    result: list[OcrLine] = []
    for piece in sorted(segments, key=lambda s: s.x):
        home = next((i for i, x in enumerate(result) if _one_row(x, piece, lines)), None)
        if home is None:
            result.append(piece)
            continue
        left = result[home]
        x1, y1 = max(left.x + left.width, piece.x + piece.width), max(
            left.y + left.height, piece.y + piece.height)
        y0 = min(left.y, piece.y)
        result[home] = OcrLine(f"{left.text} {piece.text}", left.x, y0, x1 - left.x, y1 - y0,
                               left.words + piece.words)
    return result


def _one_row(left: OcrLine, right: OcrLine, lines: np.ndarray) -> bool:
    height, other = left.height, right.height
    gap = right.x - left.x - left.width
    center = abs(left.y + height / 2 - right.y - other / 2)
    if (center > 0.35 * max(height, other) or max(height, other) > 1.6 * min(height, other)
            or not 0 <= gap <= MAX_PIECE_GAP * max(height, other)):
        return False
    top, bottom = int(max(0, min(left.y, right.y))), int(max(left.y + height, right.y + other))

    def filled(x: float, width: float) -> float:
        part = lines[top:bottom, int(max(0, x)):int(x + width)]
        return float((part > LETTER_STROKE).mean()) if part.size else 0.0
    # a sentence goes on: small letters after several words, only a few words were not read
    if (gap <= SENTENCE_GAP * max(height, other) and right.text[:1].islower()
            and len(left.text.split()) >= 3 and not left.text.isupper()):
        return True
    letters = min(filled(left.x, left.width), filled(right.x, right.width))
    return gap < WORD_GAP * max(height, other) or filled(left.x + left.width, gap) > 0.6 * letters > 0


_readers = ThreadPoolExecutor(max_workers=2)


def find_segments(bgr: np.ndarray, zoom: float, steady: np.ndarray | None = None) -> list[OcrLine]:
    """Finds more text than one reading: also over bright, busy scenery."""
    plain = _readers.submit(read_segments, bgr, zoom)
    still = bgr if steady is None or steady.shape != bgr.shape else steady
    lines = strokes(still, True, stroke_size(bgr.shape[0]))
    thin = _readers.submit(read_segments, _as_print(lines), zoom)
    return join_pieces(merge_segments(plain.result(), thin.result()), lines)


def screen_zoom(picture_height: int) -> float:
    """Whole-screen reading: 1.5 keeps a full-HD picture at about 0.1 s."""
    return 1.5 if picture_height >= 900 else 2.0 if picture_height >= 600 else 3.0


def zoom_for(picture_height: int) -> float:
    """Best zoom measured on real subtitles: smaller pictures need more."""
    return 2.0 if picture_height >= 1000 else 3.0 if picture_height >= 700 else 4.0
