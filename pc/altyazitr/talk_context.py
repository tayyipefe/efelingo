# SPDX-License-Identifier: AGPL-3.0-only
"""The last few lines said in the game, given to Gemini so that "he", "it" and the tone are understood.

Only settled English lines of talks go in; never menus, hidden names or the line itself. It lives in memory only:
a new game, a new start of the program or another engine starts without it. TalkContext.kt on the Android phone and
TalkContext.swift on the iPhone keep the same rules.
"""
import threading

from .buttons import plain
from .packs import squeeze

MOST_LINES = 4
MOST_CHARS = 500
FEWEST_WORDS = 2          # a single word ("OK", "Continue") says nothing about the talk

HEAD = "Önceki satırlar (yalnız bağlam için; bunları çevirme, cevaba katma):"
LINE = "Çevrilecek satır:"


class TalkContext:
    def __init__(self):
        self._lock, self._lines = threading.Lock(), []

    def add(self, text: str) -> None:
        words = plain(text).split()
        if len([w for w in words if any(c.isalpha() for c in w)]) < FEWEST_WORDS:
            return
        key = squeeze(text)
        with self._lock:
            # the same line again, or a line that grew from it ("We need to" -> "We need to find the boat.")
            self._lines = [line for line in self._lines if not key.startswith(squeeze(line))] + [text.strip()]
            del self._lines[:-MOST_LINES]

    def lines(self, leaving=()) -> list[str]:
        """The newest lines that fit in MOST_CHARS, without the ones being translated now."""
        left = {squeeze(text) for text in leaving}
        with self._lock:
            found = [line for line in self._lines if squeeze(line) not in left]
        kept, room = [], MOST_CHARS
        for line in reversed(found):
            if len(line) > room:
                break
            kept.insert(0, line)
            room -= len(line)
        return kept

    def clear(self) -> None:
        with self._lock:
            self._lines.clear()


def with_context(text: str, lines: list[str]) -> str:
    """The question for Gemini: the earlier lines apart from the line to translate."""
    if not lines:
        return text
    return "\n".join([HEAD, *(f"- {line}" for line in lines), LINE, text])
