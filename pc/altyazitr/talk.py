"""Tells what is said in the game from menus, labels and button help."""
import re

from .buttons import _VERB, has_token, plain
from .screen_text import Box, overlap
from .text_logic import split_speaker

LOW = 0.58           # talks have their middle below this part of the picture
OFF_CENTER = 0.2     # and at most this far from its middle, as a share of the width
MANY_WORDS = 4       # words that make a sentence even without punctuation
KEEP = 8.0           # seconds a place stays a place for talks
SAME_PLACE = 0.2
SENTENCE = 3         # words that cannot be a label with a button
_DIRT = re.compile(r"^(?!\.\.)[^\w\s\"'“”‘’(\[…-]+\s*(?=\w)")
_END = re.compile(r"[.!?,…:;\-–—]['\"”’)]*$")


def _in_talk_area(box: Box, size: tuple[int, int]) -> bool:
    x, y, w, h = box
    return y + h / 2 > LOW * size[1] and abs(x + w / 2 - size[0] / 2) < OFF_CENTER * size[0]


def spoken_line(raw: str, marked: str, boxes: tuple, box: Box,
                size: tuple[int, int]) -> tuple[str, tuple]:
    """In a talk a button mark is a letter OCR could not read over the scenery."""
    if not _in_talk_area(box, size):
        return marked, boxes
    if boxes and (len(re.findall(r"[a-z]{2,}", plain(marked))) < SENTENCE
                  or _VERB.search(marked)):
        return marked, boxes
    return _DIRT.sub("", raw if boxes else marked), ()


def is_talk(text: str, box: Box, size: tuple[int, int]) -> bool:
    if not _in_talk_area(box, size):
        return False
    speaker, body = split_speaker(text)
    if not re.search(r"[a-z]", body):
        return False  # labels are written in capitals
    if speaker is not None:
        return True
    if has_token(text):
        return False
    words = [w for w in plain(body).split() if re.search(r"[A-Za-z]{2}", w) or w in ("I", "a")]
    return len(words) >= MANY_WORDS or bool(words) and bool(_END.search(body.strip()))


class TalkPlaces:
    """A place that held a talk keeps its short and badly read follow-ups."""

    def __init__(self):
        self._places: list[tuple[Box, float]] = []

    def decide(self, text: str, box: Box, size: tuple[int, int], now: float) -> bool:
        self._places = [(b, t) for b, t in self._places if now - t <= KEEP]
        talk = is_talk(text, box, size)
        if talk:
            self._places = [(b, t) for b, t in self._places if overlap(b, box) <= SAME_PLACE]
            self._places.append((tuple(box), now))
            return True
        letters = re.search(r"[a-z]", split_speaker(text)[1])
        return bool(letters) and not has_token(text) and any(
            overlap(b, box) > SAME_PLACE for b, _ in self._places)
