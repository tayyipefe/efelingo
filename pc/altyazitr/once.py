"""One whole screen in Turkish: what is shown, and when it is over."""
from dataclasses import replace
from statistics import median

import cv2
import numpy as np

from .screen_text import Block, Box

ALIKE = 0.45        # likeness of a text place to what was read there
CHECKS = 3          # looks in a row that must say a text is gone
LEFT = 0.5          # with fewer texts left than this share, it is another screen
LONGEST = 180.0     # seconds; the usual subtitles wait meanwhile
AT_ONCE = 20        # texts in one question for Gemini
LOCAL_AT_ONCE = 3   # texts the computer's own model gets at once
TALL = 24           # places are compared at this height
SAME_LEFT = 0.6     # in line heights
CLEARLY = 0.7       # so much nearer the left edges must be than the middles
SAME_LETTERS = 0.3  # lines this different in height may still have the same letters
WIDER = 0.6         # a label may get this much wider when nothing stands there
APART = 0.8         # room that stays between two texts, in line heights


class OnceView:
    def __init__(self, blocks: list[Block], picture: np.ndarray, now: float):
        self.blocks, self.answers = blocks, {}     # number of the block -> Translation
        self.here = set(range(len(blocks)))        # texts that are still on the screen
        self.picture, self._began = picture, now
        self._missed = [0] * len(blocks)
        self._places = [self._place(picture, b) for b in blocks]
        self._other_size = False

    @staticmethod
    def _place(picture: np.ndarray, block: Block) -> np.ndarray:
        """Only the thin shapes of a place: letters stay alike in front of moving scenery."""
        x, y, w, h = (int(v) for v in block.box)
        area = picture[max(0, y):max(0, y) + max(2, h), max(0, x):max(0, x) + max(2, w)]
        gray = cv2.cvtColor(area, cv2.COLOR_BGR2GRAY).astype(np.float32)
        rows = max(1, round(h / max(1.0, block.line_height or h)))
        tall = TALL * rows
        wide = max(2, round(gray.shape[1] * tall / gray.shape[0]))
        small = cv2.resize(gray, (wide, tall), interpolation=cv2.INTER_AREA)
        return small - cv2.blur(small, (TALL // 2, TALL // 2))

    def look(self, picture: np.ndarray, now: float) -> bool:
        """True when a text went away since the last look."""
        if picture.shape != self.picture.shape:
            self._other_size = True
            return False
        before = len(self.here)
        for number in list(self.here):
            then = self._places[number]
            place = self._place(picture, self.blocks[number])
            both = float(np.sqrt((then ** 2).sum() * (place ** 2).sum()))
            alike = float((then * place).sum()) / both if both > 1 else 0.0
            self._missed[number] = 0 if alike >= ALIKE else self._missed[number] + 1
            if self._missed[number] >= CHECKS:
                self.here.discard(number)
        return len(self.here) < before

    def over(self, now: float) -> bool:
        return (self._other_size or now - self._began > LONGEST
                or len(self.here) < LEFT * len(self.blocks))


def parts(texts: list, online: bool) -> list[list]:
    size = AT_ONCE if online else LOCAL_AT_ONCE
    return [texts[i:i + size] for i in range(0, len(texts), size)]


def alignment(block: Block, blocks: list[Block]) -> str:
    """Labels in a column and long texts start at the left, others stay in the middle."""
    x, _, w, h = block.box
    line = block.line_height or h
    if h > 2.6 * line:
        return "left"
    near, lefts, middles = SAME_LEFT * line, [], []
    for other in blocks:
        left, middle = abs(other.box[0] - x), abs(other.box[0] + other.box[2] / 2 - x - w / 2)
        if other is not block and min(left, middle) < near:
            lefts.append(left)
            middles.append(middle)
    return "left" if sum(lefts) < CLEARLY * sum(middles) else "center"


def even_heights(blocks: list[Block]) -> list[Block]:
    """Letters of one size stay so, whether a line has a g in it or not."""
    tall = [b.line_height or b.box[3] for b in blocks]
    return [replace(b, line_height=median(t for t in tall if abs(t - own) <= SAME_LETTERS
                                          * max(t, own)))
            for b, own in zip(blocks, tall)]


def room_for(block: Block, blocks: list[Block], align: str, width: int) -> Box:
    """Turkish is often longer than English: a label may grow where nothing stands."""
    x, y, w, h = block.box
    line = block.line_height or h
    if h > 1.8 * line:
        return block.box
    most = WIDER * w if align == "left" else WIDER * w / 2
    right, left = min(most, width - x - w), min(most, x)
    for other in blocks:
        ox, oy, ow, oh = other.box
        if other is block or oy > y + h + 0.5 * line or oy + oh < y - 0.5 * line:
            continue
        if ox >= x + w:
            right = min(right, max(0.0, ox - x - w - APART * line))
        elif ox + ow <= x:
            left = min(left, max(0.0, x - ox - ow - APART * line))
    if align == "left":
        return x, y, w + right, h
    both = min(left, right)
    return x - both, y, w + 2 * both, h
