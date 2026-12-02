"""Pure logic for whole-screen mode: group lines, filter noise, keep blocks steady."""
import re
from dataclasses import dataclass, replace

import cv2
import numpy as np
from wordfreq import zipf_frequency

from .language import KNOWN, english_share, looks_turkish
from .text_logic import SIMILAR, similarity, split_speaker

Box = tuple[float, float, float, float]
GRID = (8, 6)             # columns, rows
CELL_PIXELS = 8           # each grid cell is shrunk to 8x8 before comparing
CHANGE = 12.0             # brightness change that counts as new content
LINE_GAP = 0.8            # largest space between lines of one block, in line heights
LONG_LINE = 10            # lines this long (in line heights) are no menu items
HEIGHT_DIFFERENCE = 0.35  # lines of one block have about the same height
MIN_KNOWN_SHARE = 0.5     # at least half the words must be real English
KEEP_MISSED_READS = 2
SAME_PLACE = 0.6          # strongly overlapping boxes may read quite differently
SAME_PLACE_SIMILAR = 0.55
REUSE_SIMILAR = 0.82      # long texts this alike share one translation
REUSE_MIN_LENGTH = 25     # short texts must match exactly: one letter changes them
_WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?")
_ODD_SIGNS = re.compile(r"[^\w\s.,!?'’\":;()…&/%+\-]")
CLEAN = 0.85              # share of real English words in a cleanly read text
CLEAR_WORDS = 3           # texts with fewer real words must not contain odd signs
_SENTENCE_END = re.compile(r"[.!?…][\"'”’)]*$")


@dataclass(frozen=True)
class Block:
    text: str
    box: Box                                   # x, y, w, h in picture pixels
    background: tuple[int, int, int] = (0, 0, 0)
    line_height: float = 0.0                   # height of one English line
    sure: bool = True                          # OCR read real English, not a guess
    icons: tuple = ()                          # boxes of button pictures inside the text


def _union(a: Box, b: Box) -> Box:
    x, y = min(a[0], b[0]), min(a[1], b[1])
    return x, y, max(a[0] + a[2], b[0] + b[2]) - x, max(a[1] + a[3], b[1] + b[3]) - y


def overlap(a: Box, b: Box) -> float:
    """Shared area as a part of the smaller box."""
    width = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    height = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    if width <= 0 or height <= 0:
        return 0.0
    return width * height / min(a[2] * a[3], b[2] * b[3])


def _continues(above: str, below: str) -> bool:
    """Does the lower line carry on the sentence, or is it the next menu item?"""
    if _SENTENCE_END.search(above):
        return False
    return below[:1].islower() or len(above.split()) >= 4


def _same_block(above: Block, last: Block, below: Block) -> bool:
    height, other = last.box[3], below.box[3]
    if abs(height - other) > HEIGHT_DIFFERENCE * max(height, other):
        return False
    gap = below.box[1] - (last.box[1] + height)
    if not -0.5 * height <= gap <= LINE_GAP * height:
        return False
    left = abs(last.box[0] - below.box[0]) <= height
    center = abs(last.box[0] + last.box[2] / 2 - below.box[0] - below.box[2] / 2) <= height
    long = min(last.box[2], below.box[2]) >= LONG_LINE * max(height, other)
    return (left or center) and (long or _continues(last.text, below.text))


def group_indexes(lines: list[Block]) -> list[list[int]]:
    """Which lines belong together, from top to bottom."""
    groups: list[list[int]] = []
    for i in sorted(range(len(lines)), key=lambda k: (lines[k].box[1], lines[k].box[0])):
        home = next((g for g in groups if _same_block(lines[g[0]], lines[g[-1]], lines[i])), None)
        if home is not None:
            home.append(i)
        else:
            groups.append([i])
    return groups


def group_lines(lines: list[Block]) -> list[Block]:
    blocks = []
    for indexes in group_indexes(lines):
        group = [lines[i] for i in indexes]
        box = group[0].box
        for line in group[1:]:
            box = _union(box, line.box)
        blocks.append(Block(" ".join(x.text for x in group), box,
                            line_height=sum(x.box[3] for x in group) / len(group)))
    return blocks


def reads_clean(text: str) -> bool:
    """OCR read this so well that it needs no second look at the picture."""
    lone = re.findall(r"(?<![\w'’])[^\W\d_](?![\w'’])", text)
    return (english_share(text) >= CLEAN and not has_odd_signs(text)
            and text.replace("’", "'").replace("—", "-").replace("…", "...").isascii()
            and not re.match(r"\d{3,}\b", text) and all(x in "aAI" for x in lone))


def has_odd_signs(text: str) -> bool:
    return bool(_ODD_SIGNS.search(text))


def worth_translating(text: str, names: list[str]) -> bool:
    """Only real English passes: no numbers, HUD values, noise, names or Turkish."""
    known_names = {name.lower() for name in names}
    _, body = split_speaker(text)
    words = [w for w in _WORD.findall(body) if len(w) >= 2 or w in ("I", "a")]
    words = [w for w in words if w.lower() not in known_names]
    real = [w for w in words if len(w) >= 3 and zipf_frequency(w, "en") >= KNOWN]
    if len(words) == 1 and len(words[0]) <= 3 and not _SENTENCE_END.search(body):
        return False
    if not real or (len(real) < CLEAR_WORDS and _ODD_SIGNS.search(body)):
        return False
    compact = re.sub(r"\s", "", body)
    if sum(c.isalpha() for c in compact) < 0.6 * len(compact):
        return False
    known = [w for w in words if zipf_frequency(w, "en") >= KNOWN]
    if len(known) < MIN_KNOWN_SHARE * len(words):
        return False
    return not looks_turkish(body)


def looks_like_text(text: str, names: list[str]) -> bool:
    """Looser than worth_translating: the picture will show whether it is real text."""
    known_names = {name.lower() for name in names}
    compact = re.sub(r"\s", "", text)
    words = [w for w in _WORD.findall(text) if w.lower() not in known_names]
    letters = sum(len(w) for w in words)
    return (letters >= 3 and any(len(w) >= 2 for w in words)
            and letters >= 0.5 * len(compact) and not looks_turkish(text))


class KnownTexts:
    """Translations of recent texts; slightly different readings of one text share them."""

    def __init__(self, limit: int = 200):
        self._items: dict = {}
        self._limit = limit

    def put(self, text: str, value) -> None:
        self._items.pop(text, None)
        self._items[text] = value
        while len(self._items) > self._limit:
            del self._items[next(iter(self._items))]

    def key(self, text: str) -> str | None:
        if text in self._items:
            return text
        if len(text) < REUSE_MIN_LENGTH:
            return None
        digits = re.findall(r"\d+", text)
        best, score = None, REUSE_SIMILAR
        for known in list(self._items):
            if abs(len(known) - len(text)) > 0.12 * len(text) or re.findall(r"\d+", known) != digits:
                continue
            alike = similarity(known, text)
            if alike >= score:
                best, score = known, alike
        return best

    def get(self, text: str):
        key = self.key(text)
        return None if key is None else self._items[key]


class GridWatch:
    """Tells whether any part of the picture has new content."""

    def __init__(self):
        self._last: np.ndarray | None = None

    def changed(self, bgr: np.ndarray) -> bool:
        size = GRID[0] * CELL_PIXELS, GRID[1] * CELL_PIXELS
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        small = cv2.resize(gray, size, interpolation=cv2.INTER_AREA).astype(np.int16)
        if self._last is not None and np.abs(small - self._last).max() < CHANGE:
            return False
        self._last = small
        return True


@dataclass
class _Seen:
    block: Block
    reads: int = 1
    missed: int = 0


class ScreenTracker:
    """Keeps blocks steady between readings so translations do not flicker."""

    def __init__(self):
        self._seen: list[_Seen] = []

    def _same(self, old: Block, new: Block) -> bool:
        shared, alike = overlap(old.box, new.box), similarity(old.text, new.text)
        return (shared > 0.4 and alike >= SIMILAR
                or shared > SAME_PLACE and alike >= SAME_PLACE_SIMILAR)

    @staticmethod
    def _grew(old: Block, new: Block) -> bool:
        """More letters appeared: the line is still being typed or it went on."""
        return len(new.text) - len(old.text) >= max(3, 0.08 * len(old.text))

    def feed(self, blocks: list[Block]) -> list[Block]:
        left, kept = list(blocks), []
        for seen in self._seen:
            match = next((b for b in left if self._same(seen.block, b)), None)
            if match is not None:
                left.remove(match)
                if self._grew(seen.block, match):
                    kept.append(_Seen(match))
                    continue
                # the first stable text stays, so one line is translated only once
                text = seen.block.text if seen.reads >= 2 else match.text
                kept.append(_Seen(replace(match, text=text), seen.reads + 1))
                continue
            replaced = any(overlap(seen.block.box, b.box) > 0.3 for b in blocks)
            if not replaced and seen.missed < KEEP_MISSED_READS:
                kept.append(_Seen(seen.block, seen.reads, seen.missed + 1))
        self._seen = kept + [_Seen(b) for b in left]
        return [s.block for s in self._seen if s.reads >= 2]
