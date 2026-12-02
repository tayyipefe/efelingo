"""Pure subtitle logic: change detection, text cleanup and stability."""
import difflib
import re

import cv2
import numpy as np

SIMILAR = 0.9          # texts at least this alike count as the same subtitle
GROWTH = 3             # extra characters that mean the line went on
MIN_LETTER_RATIO = 0.6
_SENTENCE_END = re.compile(r"[.!?…][\"'”’)]*$")
_CAPS_SPEAKER = re.compile(  # CAL - text
    r"^([A-Z][A-Z0-9'’.-]{1,20}(?: [A-Z0-9][A-Z0-9'’.-]{0,20}){0,2})\s+"
    r"(?:[-–—]\s?[-–—]\s*|[-–—]\s+)(\S.*)$", re.DOTALL)
_SPEAKER = re.compile(r"^([A-Z][\w'’.-]*(?: [A-Z0-9][\w'’.-]*){0,2}):\s+(\S.*)$", re.DOTALL)


class ChangeDetector:
    """Tells whether the cropped area differs from the last changed frame."""

    def __init__(self, size=(64, 16), threshold: float = 10.0):
        self._size, self._threshold = size, threshold
        self._last: np.ndarray | None = None
        self._shape = None

    def changed(self, bgr: np.ndarray) -> bool:
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        small = cv2.resize(gray, self._size, interpolation=cv2.INTER_AREA).astype(np.int16)
        if self._last is not None and self._shape == bgr.shape:
            # the largest cell is used: one new word barely moves the average
            if np.abs(small - self._last).max() < self._threshold:
                return False
        self._last, self._shape = small, bgr.shape
        return True


def similarity(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, a.lower(), b.lower(), autojunk=False).ratio()


def is_subtitle_line(line: str) -> bool:
    """Reject numbers, button labels and other loose on-screen words."""
    compact = re.sub(r"\s", "", line)
    if len(compact) < 2:
        return False
    if sum(c.isalpha() for c in compact) / len(compact) < MIN_LETTER_RATIO:
        return False
    return len(line.split()) >= 2 or bool(_SENTENCE_END.search(line.strip()))


def compose_subtitle(lines: list[str]) -> str:
    return re.sub(r"\s+", " ", " ".join(x for x in lines if is_subtitle_line(x))).strip()


def split_speaker(text: str) -> tuple[str | None, str]:
    match = _SPEAKER.match(text) or _CAPS_SPEAKER.match(text)
    return (match.group(1), match.group(2)) if match else (None, text)


def apply_ocr_fixes(text: str, rules: list[list[str]]) -> str:
    for pattern, replacement in rules:
        try:
            text = re.sub(pattern, replacement, text)
        except re.error:
            continue
    return text


def fix_speaker(text: str, names: list[str]) -> str:
    speaker, body = split_speaker(text)
    if speaker is None:
        return text
    match = difflib.get_close_matches(speaker, names, n=1, cutoff=0.75)
    return f"{match[0]}: {body}" if match else text


class SubtitleTracker:
    """Emits ("show", text) or ("hide", "") once the on-screen text settles."""

    def __init__(self):
        self._previous = ""
        self._shown = ""
        self._empty_reads = 0

    def feed(self, text: str) -> tuple[str, str] | None:
        previous, self._previous = self._previous, text
        if not text:
            self._empty_reads += 1
            if self._shown and self._empty_reads >= 2:
                self._shown = ""
                return "hide", ""
            return None
        self._empty_reads = 0
        settled = similarity(previous, text) >= SIMILAR and len(text) - len(previous) <= 1
        if not settled:
            return None
        went_on = len(text) - len(self._shown) >= GROWTH
        if self._shown and similarity(self._shown, text) >= SIMILAR and not went_on:
            return None
        self._shown = text
        return "show", text
