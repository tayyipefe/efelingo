"""Names the player wants to keep: texts that hold one never leave this computer."""
import re
from difflib import SequenceMatcher

import cv2
import numpy as np

from .packs import squeeze

LONG, SHORT = 8, 4        # letters
LONG_FITS, SHORT_FITS = 0.72, 0.85
PLAY = 2                  # a misread name may be this many letters longer or shorter
KEEP = 3.0                # seconds a place stays hidden after a name was read there
SAME_PLACE = 0.3


class PrivateWords:
    def __init__(self, words: list[str] = ()):
        self._names = [n for n in dict.fromkeys(squeeze(w) for w in words) if n]
        parts = [squeeze(p) for w in words for p in re.split(r"[\s_.-]+", w)]
        self._parts = {p for p in parts if len(p) >= SHORT} | {
            n for n in self._names if len(n) < SHORT}
        # a short part of a longer name is often an English word too
        self._parts -= {p for p in self._parts if len(p) < SHORT and p not in self._names}

    def __bool__(self) -> bool:
        return bool(self._names)

    def found_in(self, text: str) -> bool:
        if not self._names or not text:
            return False
        words = {squeeze(w) for w in re.split(r"[^\w]+", text)}
        if words & self._parts:
            return True
        whole = squeeze(text)
        return any(len(n) >= SHORT and self._like(n, whole) for n in self._names)

    @staticmethod
    def _like(name: str, text: str) -> bool:
        if name in text:
            return True
        needed = LONG_FITS if len(name) >= LONG else SHORT_FITS
        for size in range(len(name) - PLAY, len(name) + PLAY + 1):
            for start in range(0, max(1, len(text) - size + 1)):
                piece = text[start:start + size]
                matcher = SequenceMatcher(None, name, piece, autojunk=False)
                if (len(piece) >= len(name) - PLAY and matcher.quick_ratio() >= needed
                        and matcher.ratio() >= needed):
                    return True
        return False


def paint_over(picture: np.ndarray, boxes) -> np.ndarray:
    """A copy of the picture without what is inside the boxes."""
    if not boxes:
        return picture
    result = picture.copy()
    height, width = result.shape[:2]
    for x, y, w, h in boxes:
        room = int(0.35 * h) + 4
        x0, y0 = max(0, int(x) - 2 * room), max(0, int(y) - room)
        x1, y1 = min(width, int(x + w) + 2 * room), min(height, int(y + h) + room)
        if x1 > x0 and y1 > y0:
            edge = np.concatenate([result[y0, x0:x1], result[y1 - 1, x0:x1]])
            color = tuple(int(v) for v in np.median(edge, axis=0))
            cv2.rectangle(result, (x0, y0), (x1 - 1, y1 - 1), color, -1)
    return result
