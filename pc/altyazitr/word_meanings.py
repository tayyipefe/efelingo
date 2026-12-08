# SPDX-License-Identifier: AGPL-3.0-only
"""The Turkish of the words of the lesson book, as Dictionary.kt on the Android phone: each word is asked alone of the
translator inside this computer (Argos), on a thread of its own, so nothing leaves the computer and no Gemini request
is spent on it. Asked with a full stop ("bridge.") the small model answers with one word instead of repeating it."""
import threading
from typing import Callable

from .lessons import LessonBook
from .log import get_logger

MOST_WORDS = 3          # of an answer: a meaning, not a sentence
log = get_logger()


def clean_meaning(answer: str) -> str:
    """The answer without its marks, each word once and at most three of them."""
    words: list[str] = []
    for word in answer.strip().strip(".!?,;:\"'").split():
        if word.lower() not in (w.lower() for w in words):
            words.append(word)
    return " ".join(words[:MOST_WORDS])


class Meanings:
    def __init__(self, book: LessonBook, translate: Callable[[str], str], changed: Callable[[], None]):
        self._book, self._translate, self._changed = book, translate, changed
        self._lock = threading.Lock()
        self._asked: set[str] = set()
        self._queue: list[str] = []
        self._running = False

    def waiting(self, keys: list[str]) -> list[str]:
        """Of these words, the ones to look up now: in the book without a meaning, and not being looked up."""
        with self._lock:
            needed = [k for k in self._book.missing(keys) if k not in self._asked]
            self._asked.update(needed)
            return needed

    def busy(self) -> bool:
        with self._lock:
            return self._running

    def want(self, keys: list[str]) -> None:
        """Looks these words up in the background, when the book has no meaning for them yet."""
        needed = self.waiting(keys)
        if not needed:
            return
        with self._lock:
            self._queue.extend(needed)
            if self._running:
                return
            self._running = True
        threading.Thread(target=self._work, name="kelime-anlamlari", daemon=True).start()

    def _work(self) -> None:
        while True:
            with self._lock:
                part, self._queue = self._queue[:20], self._queue[20:]
                if not part:
                    self._running = False
                    return
            self.look_up(part)

    def look_up(self, keys: list[str]) -> None:
        """Asks each word in turn; after a failure the rest wait for the next time."""
        defined = 0
        try:
            for key in keys:
                try:
                    answer = self._translate(f"{key}.")
                except Exception as error:
                    log.warning("Kelime anlamı bulunamadı: %s", error)
                    with self._lock:          # the words still in line are asked again next time too
                        self._asked.difference_update(self._queue)
                        self._queue.clear()
                    break
                self._book.define(key, clean_meaning(answer))
                defined += 1
        finally:
            with self._lock:
                self._asked.difference_update(keys)
        if defined:
            self._changed()
