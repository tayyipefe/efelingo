"""Follow a text by the way it looks: OCR may misread it, its strokes stay the same."""
import re
from dataclasses import dataclass

import cv2
import numpy as np

from .ocr import stroke_size, strokes
from .screen_text import Box

SAME_LOOK = 0.7           # measured: same text 0.94 or more, other text 0.46 or less
CLEAR_STROKES = 8.0       # stroke contrast below this is empty background
TILE_ALIKE = 0.4          # a letter-sized piece below this does not match
MAX_BAD_TILES = 0.15
REACH = 8                 # pixels a text may move between two pictures


@dataclass(frozen=True)
class Look:
    picture: np.ndarray   # stroke picture of the text
    light: bool           # light letters on a darker background


def _strokes_at(picture: np.ndarray, box: Box, light: bool, reach: int = 0):
    """Stroke picture of an area; returns it with its left and top edge."""
    height, width = picture.shape[:2]
    size = stroke_size(height)
    x, y, w, h = (int(round(v)) for v in box)
    left, top = max(0, x - reach), max(0, y - reach)
    right, bottom = min(width, x + w + reach), min(height, y + h + reach)
    if right - left < 2 or bottom - top < 2:
        return None, left, top
    outer_left, outer_top = max(0, left - size), max(0, top - size)
    area = picture[outer_top:bottom + size, outer_left:right + size]
    result = cv2.GaussianBlur(strokes(area, light, size), (3, 3), 0)
    return (result[top - outer_top:bottom - outer_top, left - outer_left:right - outer_left],
            left, top)


def take_look(picture: np.ndarray, box: Box) -> Look | None:
    found = [(_strokes_at(picture, box, light)[0], light) for light in (True, False)]
    if found[0][0] is None:
        return None
    best, light = max(found, key=lambda f: float(f[0].std()))
    return Look(best.copy(), light) if best.std() >= CLEAR_STROKES / 2 else None


def track_look(look: Look, picture: np.ndarray, box: Box, reach: int = REACH,
               up: int = 0) -> tuple[Box, float] | None:
    """Place and stroke strength of the same text near the box, or None when it is gone."""
    x, y, w, h = box
    area, left, top = _strokes_at(picture, (x, y - up, w, h + up), look.light, reach)
    height, width = look.picture.shape
    if area is None or area.shape[0] < height or area.shape[1] < width or area.std() < 1:
        return None
    match = cv2.matchTemplate(area, look.picture, cv2.TM_CCOEFF_NORMED)
    _, best, _, (dx, dy) = cv2.minMaxLoc(match)
    if best < SAME_LOOK:
        return None
    now = area[dy:dy + height, dx:dx + width]
    if not _tiles_match(look.picture, now):
        return None
    return (left + dx, top + dy, w, h), float(now.std())


def find_look(look: Look, picture: np.ndarray, box: Box, reach: int = REACH) -> Box | None:
    found = track_look(look, picture, box, reach)
    return None if found is None else found[0]


def look_strength(look: Look) -> float:
    return float(look.picture.std())


def surroundings(picture: np.ndarray, box: Box, room: int, light: bool):
    """Stroke picture of a text with the room beside it, and its left edge."""
    x, y, w, h = box
    wide, left, _ = _strokes_at(picture, (x - room, y, w + 2 * room, h), light)
    return (None if wide is None else wide.copy()), left


def letters_appeared(picture: np.ndarray, light: bool, strip: Box, wide: np.ndarray | None,
                     shift: float, brighter: float = 1.0) -> bool:
    """Was this strip beside a text empty when the text was found?"""
    if wide is None:
        return True
    now = _strokes_at(picture, strip, light)[0]
    start = max(0, int(round(strip[0] + shift)))
    then = wide[:, start:start + int(strip[2])]
    if now is None or not then.size or now.std() < CLEAR_STROKES:
        return False
    return float(then.std()) * brighter < 0.5 * float(now.std())


def _tiles_match(old: np.ndarray, new: np.ndarray) -> bool:
    height, width = old.shape
    bad = total = 0
    for x in range(0, max(1, width - height // 2), height):
        a = old[:, x:x + height].astype(np.float32)
        b = new[:, x:x + height].astype(np.float32)
        if a.std() < CLEAR_STROKES:
            continue
        a, b = a - a.mean(), b - b.mean()
        alike = float((a * b).sum() / (np.sqrt((a * a).sum() * (b * b).sum()) + 1e-6))
        total, bad = total + 1, bad + (alike < TILE_ALIKE)
    return bad <= MAX_BAD_TILES * total


def numbers(text: str) -> list[str]:
    return re.findall(r"(?<!\S)[+x]?\d+[.,:%]?(?!\S)", text)
