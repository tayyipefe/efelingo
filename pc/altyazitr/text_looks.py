"""Follow a text by the way it looks: OCR may misread it, its strokes stay the same."""
import re
from dataclasses import dataclass, replace

import cv2
import numpy as np

from .ocr import stroke_size, strokes
from .screen_text import Block, Box, overlap
from .text_logic import SIMILAR, similarity

SAME_LOOK = 0.7           # measured: same text 0.94 or more, other text 0.46 or less
CLEAR_STROKES = 8.0       # stroke contrast below this is empty background
TILE_ALIKE = 0.4          # a letter-sized piece below this does not match
MAX_BAD_TILES = 0.15
REACH = 8                 # pixels a text may move between two pictures
READS_SURE = 2            # readings before real English is asked
READS_UNSURE = 3          # readings before a doubtful text is asked
KEEP_MISSED = 2           # pictures without the text before its box goes
OVERLAPS = 0.4
TOO_TALL = 0.75           # a same text this much lower has the better box
ROOM = 1.3                # room left and right of a cut text, in line heights
MORE = 0.3                # a box this much longer (in line heights) may hold more letters
LATE_ANSWER = 2.5         # seconds an answer may come after its text went
ASK_AGAIN = 5.0           # seconds before a rough offline translation is asked online again
MAX_RECENT = 60
SIZE_PLAY = 14            # pixels two boxes around the same text may differ


@dataclass(frozen=True)
class Look:
    picture: np.ndarray   # stroke picture of the text
    light: bool           # light letters on a darker background


@dataclass(frozen=True)
class Answer:
    text: str             # Turkish, "" when there is nothing to show
    offline: bool
    at: float


@dataclass(eq=False)
class Place:
    block: Block
    look: Look
    reads: int = 1
    missed: int = 0
    asked: bool = False
    not_before: float = 0.0
    odd_numbers: int = 0
    answer: Answer | None = None
    gone_at: float | None = None
    shown_at: float | None = None
    ready_at: float | None = None  # when it was first good enough to ask
    born: Box = (0, 0, 0, 0)       # box and wide stroke picture when it was found
    wide: np.ndarray | None = None
    wide_left: int = 0
    rough: bool = False            # a rough translation was already tried


def reading_time(text: str) -> float:
    return min(3.5, 1.0 + 0.05 * len(text))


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


def find_look(look: Look, picture: np.ndarray, box: Box, reach: int = REACH) -> Box | None:
    """The place of the same text near the box, or None when it is not there."""
    area, left, top = _strokes_at(picture, box, look.light, reach)
    height, width = look.picture.shape
    if area is None or area.shape[0] < height or area.shape[1] < width:
        return None
    if area.std() < 1:
        return None
    match = cv2.matchTemplate(area, look.picture, cv2.TM_CCOEFF_NORMED)
    _, best, _, (dx, dy) = cv2.minMaxLoc(match)
    if best < SAME_LOOK:
        return None
    now = area[dy:dy + height, dx:dx + width]
    return (left + dx, top + dy, box[2], box[3]) if _tiles_match(look.picture, now) else None


def _letters_appeared(picture: np.ndarray, place: Place, left: float, width: float) -> bool:
    """Was this strip next to the text empty when the text was found?"""
    if place.wide is None:
        return True
    x, y, w, h = place.block.box
    now = _strokes_at(picture, (left, y, width, h), place.look.light)[0]
    start = int(round(left + place.born[0] - x)) - place.wide_left
    then = place.wide[:, max(0, start):max(0, start) + int(width)]
    if now is None or not then.size or now.std() < CLEAR_STROKES:
        return False
    return float(then.std()) < 0.5 * float(now.std())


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


def _reads_needed(place: Place) -> int:
    return READS_SURE if place.block.sure else READS_UNSURE


def _numbers(text: str) -> list[str]:
    return re.findall(r"(?<!\S)[+x]?\d+[.,:%]?(?!\S)", text)


@dataclass
class _Recent:
    look: Look
    numbers: list[str]
    answer: Answer


class PictureTracker:
    """Which texts are on the screen now, which must be asked, which can be shown."""

    def __init__(self):
        self._places: list[Place] = []
        self._recent: list[_Recent] = []

    def feed(self, picture: np.ndarray, blocks: list[Block] | None, now: float = 0.0) -> None:
        """blocks is None when the picture did not change since the last reading."""
        if blocks is None:
            for place in self._places:
                if place.missed:
                    place.missed += 1
                else:
                    place.reads += 1
            self._tidy(now)
            return
        for place in self._places:
            box = find_look(place.look, picture, place.block.box)
            if box is None:
                place.missed += 1
                place.gone_at = now if place.gone_at is None else place.gone_at
            else:
                place.gone_at = None
                place.block = replace(place.block, box=box)
                place.missed, place.reads = 0, place.reads + 1
        for block in blocks:
            self._place_block(picture, block)
        self._tidy(now)

    def _place_block(self, picture: np.ndarray, block: Block) -> None:
        here = [p for p in self._places if overlap(p.block.box, block.box) > OVERLAPS]
        for place in here:
            if place.missed and similarity(place.block.text, block.text) >= SIMILAR:
                look = take_look(picture, place.block.box)  # a flash or a fade changed the look
                if look is not None:
                    place.look, place.missed, place.gone_at = look, 0, None
        same = [p for p in here if p.missed == 0 and not self._is_new_text(picture, p, block)]
        if same:
            self._tighten(picture, same[0], block)
            return
        look = take_look(picture, block.box)
        if look is None:
            return
        gone = [p for p in here if p.missed or p.answer is None]
        for place in gone:
            self._forget(place)
        place = Place(block, look)
        self._note_surroundings(picture, place)
        place.answer = self._recall(picture, place)
        self._places.append(place)

    @staticmethod
    def _note_surroundings(picture: np.ndarray, place: Place) -> None:
        place.born = x, y, w, h = place.block.box
        room = int(ROOM * (place.block.line_height or h)) + 2
        place.wide, place.wide_left, _ = _strokes_at(
            picture, (x - room, y, w + 2 * room, h), place.look.light)

    def _tighten(self, picture: np.ndarray, place: Place, block: Block) -> None:
        """A misread line may have got a far too tall box; a later reading corrects it."""
        old, new = place.block.box, block.box
        if new[3] > TOO_TALL * old[3] or new[2] < 0.7 * old[2]:
            return
        look = take_look(picture, new)
        if look is not None:
            place.block, place.look = replace(block, text=place.block.text), look
            self._note_surroundings(picture, place)

    @staticmethod
    def _is_new_text(picture: np.ndarray, place: Place, block: Block) -> bool:
        old, new = place.block.box, block.box
        line = place.block.line_height or old[3]
        before, after = old[0] - new[0], new[0] + new[2] - old[0] - old[2]
        if max(before, after) > ROOM * line or new[3] > 1.5 * old[3]:
            return True  # more than the cut picture showed
        if after > MORE * line and _letters_appeared(picture, place, old[0] + old[2], after):
            return True  # still being typed
        if before > MORE * line and _letters_appeared(picture, place, new[0], before):
            return True
        before, now = _numbers(place.block.text), _numbers(block.text)
        place.odd_numbers = place.odd_numbers + 1 if before and now and before != now else 0
        return place.odd_numbers >= 2

    def _tidy(self, now: float) -> None:
        for place in list(self._places):
            newer = self._places[self._places.index(place) + 1:]
            covered = any(p.answer and p.answer.text
                          and overlap(p.block.box, place.block.box) > OVERLAPS for p in newer)
            if covered or place.missed > KEEP_MISSED and not self._lingers(place, now):
                self._forget(place)

    @staticmethod
    def _lingers(place: Place, now: float) -> bool:
        """A late or short-lived translation stays until it can be read."""
        if place.answer is None:
            return place.asked and now - place.gone_at < LATE_ANSWER
        if not place.answer.text:
            return False
        if place.shown_at is None:
            return now - place.gone_at < LATE_ANSWER
        return now - place.shown_at < reading_time(place.answer.text)

    def _forget(self, place: Place) -> None:
        self._places.remove(place)
        if place.answer is not None and not place.answer.offline:
            self._recent.append(_Recent(place.look, _numbers(place.block.text), place.answer))
            del self._recent[:-MAX_RECENT]

    def _recall(self, picture: np.ndarray, place: Place) -> Answer | None:
        numbers, size = _numbers(place.block.text), place.look.picture.shape
        for recent in reversed(self._recent):
            old = recent.look.picture.shape
            if (recent.numbers == numbers and recent.look.light == place.look.light
                    and abs(old[0] - size[0]) <= SIZE_PLAY and abs(old[1] - size[1]) <= SIZE_PLAY
                    and find_look(recent.look, picture, place.block.box, REACH + SIZE_PLAY)):
                return recent.answer
        return None

    def to_ask(self, now: float, online: bool) -> list[Place]:
        places = [p for p in self._places if self._may_ask(p, now, online)
                  and (p.answer is not None or p.reads >= _reads_needed(p))]
        for place in places:
            place.ready_at = now if place.ready_at is None else place.ready_at
        return places

    def lively(self) -> bool:
        """Something is shown, or a clear text still waits for its first answer."""
        return any(bool(p.answer.text) if p.answer is not None else p.block.sure
                   for p in self._places)

    def waiting(self, now: float, seconds: float) -> list[Place]:
        """Asked places that still have nothing to show after some seconds."""
        return [p for p in self._places if p.asked and p.answer is None and not p.rough
                and p.ready_at is not None and now - p.ready_at > seconds]

    def in_a_hurry(self, now: float, online: bool) -> bool:
        """Some clear text only waits for another reading."""
        return any(p.block.sure and p.answer is None and self._may_ask(p, now, online)
                   and p.reads < _reads_needed(p) for p in self._places)

    @staticmethod
    def _may_ask(place: Place, now: float, online: bool) -> bool:
        if place.asked or place.missed or now < place.not_before:
            return False
        if place.answer is not None:
            return place.answer.offline and online and now - place.answer.at > ASK_AGAIN
        return place.block.sure or online

    def shown(self, now: float = 0.0) -> list[Place]:
        places = [p for p in self._places if p.answer is not None and p.answer.text]
        for place in places:
            place.shown_at = now if place.shown_at is None else place.shown_at
        return places
