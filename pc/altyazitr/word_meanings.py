# SPDX-License-Identifier: AGPL-3.0-only
"""The Turkish of the words of the lesson book, as Dictionary.kt on the Android phone. With the English teacher
chosen (Gemini, the player's own key), whole lines go to it a few at a time and it gives each word's meaning in its
line (see teacher.py); a line with a private name never goes. Otherwise, or while the teacher cannot be reached, each
word is asked alone of the translator inside this computer (Argos), on a thread of its own, so nothing leaves the
computer. Asked with a full stop ("bridge.") the small model answers with one word instead of repeating it."""
import threading
import time
from typing import Callable

from .lessons import Line, LessonBook, _now
from .log import get_logger
from .private import PrivateWords
from .teacher import GeminiTeacher, Lesson, TeachQueue, TeacherRefused

MOST_WORDS = 3          # of an answer: a meaning, not a sentence
log = get_logger()


def clean_meaning(answer: str) -> str:
    """The answer without its marks, each word once and at most three of them."""
    words: list[str] = []
    for word in answer.strip().strip(".!?,;:\"'").split():
        if word.lower() not in (w.lower() for w in words):
            words.append(word)
    return " ".join(words[:MOST_WORDS])


def _thread(work: Callable[[], None]) -> None:
    threading.Thread(target=work, name="kelime-anlamlari", daemon=True).start()


def _once(keys) -> list[str]:
    return list(dict.fromkeys(keys))


class Meanings:
    def __init__(self, book: LessonBook, translate: Callable[[str], str], changed: Callable[[], None],
                 teacher: Callable[[], GeminiTeacher | None] = lambda: None, busy: Callable[[], bool] = lambda: False,
                 private: Callable[[], PrivateWords] = PrivateWords, clock: Callable[[], int] = _now,
                 run: Callable[[Callable[[], None]], None] = _thread, sleep: Callable[[float], None] = time.sleep):
        """`teacher` gives the teacher when it is chosen and has a key, else None; `busy` is true while the game is
        being read and the Öğren page is closed: the teacher then waits longer between questions."""
        self._book, self._translate, self._changed = book, translate, changed
        self._teacher, self._busy, self._private = teacher, busy, private
        self._run, self._sleep = run, sleep
        self._lock = threading.Lock()
        self._asked: set[str] = set()
        self._queue: list[str] = []
        self._running = False
        self._lessons = TeachQueue(clock)
        self._teaching = False

    # where the meanings come from ---------------------------------------------------------------
    def source(self) -> str:
        """"computer", "teacher", or "away" (the teacher rests after a failure: the computer's meanings for now)."""
        if self._teacher() is None:
            return "computer"
        return "away" if self._lessons.paused() else "teacher"

    @property
    def teaching(self) -> bool:
        """True while the teacher has lines to read."""
        with self._lock:
            return self._teaching

    def want(self, keys: list[str]) -> None:
        """Meanings for these words, when the book has no sure one for them yet."""
        if self.source() != "teacher":
            self.look_up_later(keys)
            return
        lines = self._sendable(self._book.lines_of(self._book.unsure(keys)))
        self._teach(lines)
        # a word whose every line was read already, or kept private, has only the computer left
        covered = {k for line in lines for k in LessonBook.keys(line.english)}
        self.look_up_later([k for k in keys if k not in covered])

    def study(self, lines: list[Line]) -> None:
        """These lines for the teacher, the first one first; their words from the computer when there is none."""
        open_lines = [line for line in lines if not line.checked]
        if self.source() != "teacher":
            self.look_up_later(_once(k for line in open_lines for k in LessonBook.keys(line.english)))
            return
        sendable = self._sendable(open_lines)
        self._teach(sendable)
        kept = [line for line in open_lines if line not in sendable]
        self.look_up_later(_once(k for line in kept for k in LessonBook.keys(line.english)))

    def _sendable(self, lines: list[Line]) -> list[Line]:
        """The lines that may leave the computer: none with a private name."""
        private = self._private()
        return [line for line in lines if not private.found_in(line.english)]

    def _teach(self, lines: list[Line]) -> None:
        if not lines:
            return
        self._lessons.want([line.english for line in lines])
        with self._lock:
            if self._teaching or not self._lessons.waiting():
                return
            self._teaching = True
        self._run(self._teach_all)

    def _teach_all(self) -> None:
        try:
            while True:
                wait_ms = self._lessons.wait_before(self._busy())
                if wait_ms > 0:
                    self._sleep(wait_ms / 1000)
                with self._lock:
                    batch = self._lessons.next(TeachQueue.BATCH)
                    if not batch:
                        self._teaching = False
                        break
                teacher = self._teacher()
                if teacher is None:         # turned off meanwhile
                    self.look_up_later(_once(k for line in batch for k in LessonBook.keys(line)))
                    continue
                # a name may have been made private while the line waited: checked again just before it goes
                private = self._private()
                kept = [line for line in batch if private.found_in(line)]
                if kept:
                    self.look_up_later(_once(k for line in kept for k in LessonBook.keys(line)))
                    batch = [line for line in batch if not private.found_in(line)]
                    if not batch:
                        continue
                lessons = [Lesson(line, LessonBook.keys(line)) for line in batch]
                self._lessons.asked()
                try:
                    studies = teacher.teach(lessons)
                except Exception as error:
                    log.warning("Öğretmen cevap vermedi: %s", error)
                    with self._lock:
                        self._lessons.failed(batch, isinstance(error, TeacherRefused) and error.code == 429)
                        self._teaching = False
                    self.look_up_later(_once(k for lesson in lessons for k in lesson.keys))
                    break
                for lesson, study in zip(lessons, studies):
                    if study is None:       # an answer not understood: the computer's meanings for its words
                        self.look_up_later(lesson.keys)
                    else:
                        self._book.teach(lesson.english, study.turkish, study.senses)
                self._changed()
        finally:
            with self._lock:
                self._teaching = False
        self._changed()

    # the translator inside this computer ------------------------------------------------------------

    def waiting(self, keys: list[str]) -> list[str]:
        """Of these words, the ones to look up now: in the book without a meaning, and not being looked up."""
        with self._lock:
            needed = [k for k in self._book.missing(keys) if k not in self._asked]
            self._asked.update(needed)
            return needed

    def busy(self) -> bool:
        with self._lock:
            return self._running

    def look_up_later(self, keys: list[str]) -> None:
        """Looks these words up in the background, when the book has no meaning for them yet."""
        needed = self.waiting(keys)
        if not needed:
            return
        with self._lock:
            self._queue.extend(needed)
            if self._running:
                return
            self._running = True
        self._run(self._work)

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
