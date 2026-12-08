# SPDX-License-Identifier: AGPL-3.0-only
"""What the Öğren page works with, as Lessons.swift on the iPhone: the lesson book of this computer, the streak and
the points, and the Turkish of the words. Everything stays on this computer."""
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QObject, Signal

from .lessons import LessonBook, _now
from .progress import Progress
from .word_meanings import Meanings


class Learning(QObject):
    changed = Signal()      # the book or the progress changed (from any thread)

    def __init__(self, folder: Path | None, translate: Callable[[str], str], clock: Callable[[], int] = _now):
        """With no folder nothing is saved."""
        super().__init__()
        self.book = LessonBook(None if folder is None else Path(folder) / "lessons.json", clock)
        self.progress = Progress(None if folder is None else Path(folder) / "progress.json", clock)
        self.meanings = Meanings(self.book, translate, self.changed.emit)

    def record(self, english: str, turkish: str, game: str = "") -> None:
        """A line the game said with its Turkish (from any thread); its words are looked up."""
        if self.book.record(english, turkish, game):
            self.meanings.want(LessonBook.last_words(english))
            self.changed.emit()

    def catch_up(self) -> None:
        """Looks up the words of the book that still have no meaning."""
        self.meanings.want(self.book.undefined(60))

    def answer(self, word: str, right: bool) -> str | None:
        """An exercise answered: the word's box, the points and the day's goal; a goal met just now gives the words
        to cheer with."""
        learned = self.book.answer(word, right)
        before = self.progress.goal_met_today()
        self.progress.answered(right, learned)
        self.changed.emit()
        if before or not self.progress.goal_met_today():
            return None
        return f"Günlük hedef tamam! Seri: {self.progress.today().streak} gün"

    def clear(self) -> None:
        self.book.clear()
        self.progress.clear()
        self.changed.emit()
