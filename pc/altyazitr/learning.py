# SPDX-License-Identifier: AGPL-3.0-only
"""What the Öğren page works with, as Lessons.swift on the iPhone: the lesson book of this computer, the streak and
the points, and the Turkish of the words. Everything stays on this computer, but for the lines the English teacher
(Gemini, when chosen) reads for the words' meanings."""
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QObject, Signal

from . import learn_badges as badges
from .lessons import LessonBook, _now
from .private import PrivateWords
from .progress import Progress
from .teacher import GeminiTeacher
from .word_meanings import Meanings


class Learning(QObject):
    changed = Signal()      # the book or the progress changed (from any thread)
    goal_met = Signal()     # the day's goal was met just now

    def __init__(self, folder: Path | None, translate: Callable[[str], str], clock: Callable[[], int] = _now,
                 teacher: Callable[[], GeminiTeacher | None] = lambda: None, busy: Callable[[], bool] = lambda: False,
                 private: Callable[[], PrivateWords] = PrivateWords):
        """With no folder nothing is saved. `teacher` gives the English teacher when it is chosen and has a key."""
        super().__init__()
        self.book = LessonBook(None if folder is None else Path(folder) / "lessons.json", clock)
        self.progress = Progress(None if folder is None else Path(folder) / "progress.json", clock)
        self.meanings = Meanings(self.book, translate, self.changed.emit, teacher=teacher, busy=busy,
                                 private=private)
        self.open = False           # the Öğren page is on the screen: the teacher does not wait for the game then

    def record(self, english: str, turkish: str, game: str = "") -> None:
        """A line the game said with its Turkish (from any thread); its words are looked up."""
        if self.book.record(english, turkish, game):
            self.meanings.want(LessonBook.last_words(english))
            self.changed.emit()

    def catch_up(self) -> None:
        """Looks up the words of the book that still have no meaning."""
        self.meanings.want(self.book.undefined(60))

    def answer(self, word: str, right: bool) -> str | None:
        """An exercise answered: the word's box, the points and the day's goal; a goal met just now and a new badge
        give the words to cheer with. A goal met just now is also told with goal_met (the reminder may be offered)."""
        learned = self.book.answer(word, right)
        before = self.progress.goal_met_today()
        self.progress.answered(right, learned)
        met = not before and self.progress.goal_met_today()
        new = badges.fresh(self.badge_stats(), self.progress.badges())
        if new:
            self.progress.keep([b.id for b in new])
        self.changed.emit()
        if met:
            self.goal_met.emit()
        said = [f"Günlük hedef tamam! Seri: {self.progress.today().streak} gün." if met else "",
                badges.cheer_text(new) if new else ""]
        return "  ".join(s for s in said if s) or None

    def badge_stats(self) -> badges.Stats:
        """What the badges are counted from: the longest streak, the learned words and the words met in the games."""
        tally = self.book.tally()
        return badges.Stats(self.progress.today().best, tally.learned, tally.words)

    def clear(self) -> None:
        self.book.clear()
        self.progress.clear()
        self.changed.emit()
