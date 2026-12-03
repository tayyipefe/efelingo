"""Finds the Turkish of a text in a translation patch.

A patch holds the Turkish and only a number (CRC-32) of the English. The number of what is on
the screen is looked up; a text with one wrongly read letter is found by trying every repair.
"""
import re
import zlib

from .common_words import turkish_upper
from .language import real_word

LETTERS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ '.,!?-"
SHORTEST, LONGEST = 8, 220   # letters of a text that may be repaired
LABEL_WORDS = 5              # a speaker and the signs read after it
_CODES = {c: c.encode("utf-32-le") for c in LETTERS}
_WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)*")


def fingerprint(text: str) -> int:
    """The number Unreal Engine keeps for a text."""
    return zlib.crc32(text.encode("utf-32-le", errors="replace"))


def _plain(text: str) -> str:
    for odd, usual in (("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"'), ("…", "...")):
        text = text.replace(odd, usual)
    return re.sub(r"^(?:[-–—]\s*)+", "", " ".join(text.split()))


def behind_label(text: str) -> list[tuple[str, str]]:
    """Ways to cut a badly read speaker off: ("BODE •", "Let's go.")"""
    words, ways = text.split(), []
    for k in range(1, min(len(words), LABEL_WORDS + 1)):
        letters = [c for c in words[k - 1] if c.isalpha()]
        small = sum(c.islower() for c in letters)
        if small > 1 or small and len(letters) > 3:     # a word of the talk itself
            break
        label = " ".join(words[:k])
        if sum(c.isupper() for c in label) >= 2:
            ways.append((label, " ".join(words[k:])))
    return ways


class PatchTexts:
    def __init__(self, texts: dict[int, str] | None = None):
        self._texts = {n: t for n, t in (texts or {}).items()
                       if t and "{" not in t and fingerprint(t) != n}

    def __len__(self) -> int:
        return len(self._texts)

    def all(self) -> dict[int, str]:
        return dict(self._texts)

    def find(self, text: str, repair: bool = True) -> tuple[str, str] | None:
        """(Turkish, the English it belongs to)"""
        seen = _plain(text)
        if not seen or not self._texts:
            return None
        for form in (seen, seen + " ", seen.replace("'", "’"), seen.replace("...", "…")):
            turkish = self._texts.get(fingerprint(form))
            if turkish:
                return turkish, seen
        if seen.isupper():
            return self._capitals(seen)
        return self._repaired(seen) if repair else None

    def _capitals(self, seen: str) -> tuple[str, str] | None:
        # the game itself turns titles into capitals
        for form in (seen.title(), seen.capitalize(), seen.lower()):
            turkish = self._texts.get(fingerprint(form))
            if turkish:
                return turkish_upper(turkish), seen
        return None

    def _repaired(self, seen: str) -> tuple[str, str] | None:
        if not SHORTEST <= len(seen) <= LONGEST:
            return None
        texts, crc = self._texts, zlib.crc32
        code = seen.encode("utf-32-le")
        before = 0
        for i in range(len(seen) + 1):
            here, rest = code[4 * i:], code[4 * i + 4:]
            inside = i < len(seen)
            if inside and crc(rest, before) in texts and (
                    found := self._accept(seen[:i] + seen[i + 1:], i)):
                return found
            for letter, letter_code in _CODES.items():
                number = crc(letter_code, before)
                if inside and crc(rest, number) in texts and (
                        found := self._accept(seen[:i] + letter + seen[i + 1:], i)):
                    return found
                if crc(here, number) in texts and (
                        found := self._accept(seen[:i] + letter + seen[i:], i)):
                    return found
            before = crc(code[4 * i:4 * i + 4], before)
        return None

    def _accept(self, repaired: str, at: int) -> tuple[str, str] | None:
        """A number may fit by chance; then the repaired word is no English word."""
        touched = [m.group() for m in _WORD.finditer(repaired) if m.start() - 1 <= at <= m.end()]
        if not all(real_word(word) for word in touched):
            return None
        return self._texts[fingerprint(repaired)], repaired
