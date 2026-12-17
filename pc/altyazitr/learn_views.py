# SPDX-License-Identifier: AGPL-3.0-only
"""The two exercises of the Öğren page, as LessonView.kt on the Android phone: "Kelime kelime oku" shows the heard
lines one by one with the Turkish of each word under it, and "Kelime sına" asks the words in turns (see
progress.drill_kind): four meanings for a word, the same by ear, and matching five words with their Turkish."""
import random
import time

from PySide6.QtCore import QLocale, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPainterPath
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSizePolicy,
                               QStackedWidget, QVBoxLayout, QWidget)

from . import sketch
from .ink import TEXT, Button, seed_of
from .learning import Learning
from .lessons import LessonBook, Quiz
from .log import get_logger
from .practice_round import Round
from .progress import LISTEN, MATCH, Today, drill_kind
from .sketch import BLUE, FAINT, MARKER, PENCIL, RED
from .teacher import TeachQueue, sense_text, source_text
from .window_parts import note

GREEN = QColor("#2f9e44")
PLAIN = QColor(255, 255, 255, 215)
RIGHT = QColor(47, 158, 68, 64)
WRONG = QColor("#ffd9d4")
CHOSEN = QColor(28, 60, 158, 34)
LINE = QColor(75, 77, 85, 170)
LISTEN_WAIT_MS = 350
FLASH_MS = 600
CHEER_MS = 5000
log = get_logger()


class Speaker:
    """Says English words and lines aloud with an English voice of Windows, when the computer has one."""

    def __init__(self):
        self._speech, self._tried = None, False

    def _voice(self):
        if not self._tried:
            self._tried = True
            try:
                from PySide6.QtTextToSpeech import QTextToSpeech
                for engine in ("winrt", "sapi"):
                    if engine not in QTextToSpeech.availableEngines():
                        continue
                    speech = QTextToSpeech(engine)
                    english = [v for v in speech.availableVoices() if v.locale().language() == QLocale.English]
                    if english:
                        speech.setVoice(english[0])
                        speech.setRate(-0.1)
                        self._speech = speech
                        break
            except Exception:
                log.exception("İngilizce ses açılamadı")
        return self._speech

    @property
    def can_speak(self) -> bool:
        return self._voice() is not None

    def say(self, text: str) -> None:
        speech = self._voice()
        if speech is not None:
            speech.stop()
            speech.say(text)


def ink_label(label: QLabel, size: int = TEXT, bold: bool = False, color: QColor = PENCIL) -> None:
    """The window's style sheet sets every font, so a label's size and colour go in its own style sheet."""
    label.setStyleSheet(f"color: {color.name()}; font-size: {size}px; font-weight: {'bold' if bold else 'normal'};")


def _label(text: str = "", size: int = TEXT, bold: bool = False, color: QColor = PENCIL) -> QLabel:
    label = QLabel(text)
    ink_label(label, size, bold, color)
    label.setWordWrap(True)
    return label


def _scrolled(inside: QWidget) -> QScrollArea:
    area = QScrollArea()
    area.setWidget(inside)
    area.setWidgetResizable(True)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    area.setFrameShape(QFrame.NoFrame)
    return area


class Cell(QPushButton):
    """A box to touch in the exercises (an answer, a word or a meaning); its colour tells how it went."""

    def __init__(self, text: str = "", bold: bool = False):
        super().__init__(text)
        self._bold, self.fill, self.ring = bold, PLAIN, False
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_look(self, fill: QColor, ring: bool = False) -> None:
        self.fill, self.ring = fill, ring
        self.update()

    def sizeHint(self) -> QSize:
        metrics = QFontMetrics(sketch.hand(TEXT + 3, self._bold))
        return QSize(min(260, metrics.horizontalAdvance(self.text()) + 30), 44)

    def minimumSizeHint(self) -> QSize:
        return QSize(60, 44)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(3, 3, -4, -5)
        shape = QPainterPath()
        shape.addRoundedRect(rect, 8, 8)
        p.fillPath(shape, self.fill)
        sketch.stroke(p, sketch.box(rect, seed_of(self.text())), RED if self.ring else LINE, 1.8 if self.ring else 1.2)
        p.setFont(sketch.hand(TEXT + 3, self._bold))
        p.setPen(BLUE if self._bold else PENCIL)
        p.drawText(rect.adjusted(8, 0, -8, 0), Qt.AlignCenter | Qt.TextWordWrap, self.text())


class GoalBar(QWidget):
    """The streak and today's right answers against the goal, as a bar at the top of the quiz."""

    def __init__(self):
        super().__init__()
        self.today: Today | None = None
        self.setFixedHeight(38)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def show_today(self, today: Today) -> None:
        self.today = today
        self.update()

    def paintEvent(self, event):
        t = self.today
        if t is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setFont(sketch.hand(TEXT))
        p.setPen(FAINT)
        top = QRectF(0, 0, self.width(), 20)
        p.drawText(top, Qt.AlignLeft | Qt.AlignVCenter, f"Seri: {t.streak} gün")
        p.drawText(top, Qt.AlignRight | Qt.AlignVCenter, f"Bugün: {t.right} / {t.goal}")
        bar = QRectF(1, 24, self.width() - 3, 10)
        part = min(1.0, t.right / max(1, t.goal))
        if part > 0:
            sketch.mark(p, QRectF(bar.left(), bar.top(), bar.width() * part, bar.height()), MARKER, 3)
        sketch.stroke(p, sketch.box(bar, 5, 0.5), LINE, 1.1)


class _Spoken(QLabel):
    """A word that is said aloud when it is clicked."""
    clicked = Signal()

    def mousePressEvent(self, event):
        self.clicked.emit()


# Kelime kelime oku ---------------------------------------------------------------------------------

class WordsLine(QWidget):
    """The words of a line in rows, the Turkish of each under it; a click on a word says it aloud."""
    spoken = Signal(str)
    picked = Signal(int)        # the number of the word clicked
    GAP = 12

    def __init__(self):
        super().__init__()
        self.words: list[tuple[str, str]] = []
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

    def show_words(self, words: list[tuple[str, str]]) -> None:
        self.words = words
        self.setMinimumHeight(self.heightForWidth(max(200, self.width())))
        self.updateGeometry()
        self.update()

    def _places(self, width: int) -> tuple[list[QRectF], int]:
        big, small = QFontMetrics(sketch.hand(24, True)), QFontMetrics(sketch.hand(14))
        tall = big.height() + small.height()
        x = y = 0.0
        places = []
        for text, meaning in self.words:
            wide = max(big.horizontalAdvance(text), small.horizontalAdvance(meaning)) + 6
            if x > 0 and x + wide > width:
                x, y = 0.0, y + tall + self.GAP
            places.append(QRectF(x, y, wide, tall))
            x += wide + self.GAP
        return places, int(y + tall) if self.words else 0

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._places(width)[1]

    def sizeHint(self) -> QSize:
        return QSize(400, self.heightForWidth(400))

    def resizeEvent(self, event):
        self.setMinimumHeight(self.heightForWidth(self.width()))

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        big = QFontMetrics(sketch.hand(24, True))
        for place, (text, meaning) in zip(self._places(self.width())[0], self.words):
            p.setFont(sketch.hand(24, True))
            p.setPen(BLUE)
            p.drawText(QRectF(place.left(), place.top(), place.width(), big.height()), Qt.AlignCenter, text)
            p.setFont(sketch.hand(14))
            p.setPen(RED)
            p.drawText(QRectF(place.left(), place.top() + big.height(), place.width(),
                              place.height() - big.height()), Qt.AlignCenter, meaning)

    def mousePressEvent(self, event):
        for number, (place, (text, _)) in enumerate(zip(self._places(self.width())[0], self.words)):
            if place.contains(event.position()):
                self.spoken.emit(text)
                self.picked.emit(number)
                return


class ReadView(QWidget):
    closed = Signal()

    def __init__(self, learning: Learning, speaker: Speaker):
        super().__init__()
        self._learning, self._speaker, self.index = learning, speaker, None   # None: the last line
        self._keys: list[str | None] = []          # the word to learn of each word shown
        self._touched: str | None = None
        self.count, self.close_button = _label(color=FAINT), Button("Kapat")
        self.source = _label(size=13, color=FAINT)
        self.words, self.turkish = WordsLine(), _label(size=20, bold=True)
        self.touched = _label(size=17, bold=True, color=BLUE)
        self.empty = note("Oyun oynarken altyazılar buraya cümle cümle yazılır; her kelimenin Türkçesi altında "
                          "durur.")
        self.back, self.aloud, self.forward = Button("‹ Önceki"), Button("Sesli oku"), Button("Sonraki ›")
        self.close_button.clicked.connect(self.closed)
        self.words.spoken.connect(speaker.say)
        self.words.picked.connect(self._pick)
        self.back.clicked.connect(lambda: self.step(-1))
        self.forward.clicked.connect(lambda: self.step(1))
        self.aloud.clicked.connect(lambda: self._line() and speaker.say(self._line().english))
        inside = QWidget()
        column = QVBoxLayout(inside)
        column.setContentsMargins(2, 0, 10, 8)
        column.setSpacing(12)
        top = QHBoxLayout()
        top.addWidget(self.count, 1)
        top.addWidget(self.close_button)
        column.addLayout(top)
        column.addWidget(self.source)
        column.addWidget(self.empty)
        column.addWidget(self.words)
        column.addWidget(self.turkish)
        column.addWidget(self.touched)
        row = QHBoxLayout()
        for button in (self.back, self.aloud, self.forward):
            row.addWidget(button)
        row.addStretch(1)
        column.addLayout(row)
        column.addWidget(note("Kelimeye tıklayınca sesli okunur ve ne olduğu yazılır. Klavyede ← ve → ile de "
                              "geçebilirsin."))
        column.addStretch(1)
        outside = QVBoxLayout(self)
        outside.setContentsMargins(0, 0, 0, 0)
        outside.addWidget(_scrolled(inside))
        self.setFocusPolicy(Qt.StrongFocus)

    def open(self) -> None:
        self.index = None
        self._touched = None
        self.refresh()
        self.setFocus()

    def _line(self):
        lines = self._learning.book.lines()
        if not lines:
            return None
        return lines[min(len(lines) - 1 if self.index is None else self.index, len(lines) - 1)]

    def step(self, by: int) -> None:
        lines = self._learning.book.lines()
        if lines:
            at = len(lines) - 1 if self.index is None else min(self.index, len(lines) - 1)
            self.index = max(0, min(len(lines) - 1, at + by))
            self._touched = None
            self.refresh()

    def _pick(self, number: int) -> None:
        if 0 <= number < len(self._keys):
            self._touched = self._keys[number]
            self.refresh()

    def refresh(self) -> None:
        lines, book = self._learning.book.lines(), self._learning.book
        line = self._line()
        for widget in (self.words, self.turkish, self.back, self.aloud, self.forward):
            widget.setVisible(line is not None)
        self.empty.setVisible(line is None)
        meanings = self._learning.meanings
        source = meanings.source()
        said = source_text(source != "computer", source == "away", meanings.teaching)
        self.source.setText(said or "")
        self.source.setVisible(line is not None and said is not None)
        self.touched.setVisible(line is not None and self._touched is not None)
        if line is None:
            self.count.setText("")
            return
        at = len(lines) - 1 if self.index is None else min(self.index, len(lines) - 1)
        self.count.setText(f"Cümle {at + 1} / {len(lines)}" + (f"   {line.game}" if line.game else ""))
        tokens = LessonBook.tokens(line.english)
        self._keys = [t.key for t in tokens]
        self.words.show_words([(t.text, (book.meaning_in(line, t.key) or "") if t.key else "") for t in tokens])
        self.turkish.setText(line.turkish)
        if self._touched is not None:
            self.touched.setText(sense_text(self._touched, book.sense(line, self._touched),
                                            book.meaning_in(line, self._touched)))
        self.back.setEnabled(at > 0)
        self.forward.setEnabled(at < len(lines) - 1)
        # this line first, then the ones a step away
        meanings.study([lines[n] for n in (at, at + 1, at - 1, at + 2, at - 2, at + 3) if 0 <= n < len(lines)])

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Left, Qt.Key_Right):
            self.step(-1 if event.key() == Qt.Key_Left else 1)
        elif event.key() == Qt.Key_Escape:
            self.closed.emit()
        else:
            super().keyPressEvent(event)


# Kelime sına -------------------------------------------------------------------------------------

class QuizView(QWidget):
    """The words asked in turns of exercises; a word answered wrong comes back soon, a known one rarely, and right
    answers give points towards the day's goal and the streak. Kısa pratik: five exercises make a round, then a
    stop offers the game or one more round."""
    closed = Signal()
    game_requested = Signal()       # "Oyuna dön" at the end of a round

    def __init__(self, learning: Learning, speaker: Speaker, chance: random.Random | None = None):
        super().__init__()
        self._learning, self._speaker = learning, speaker
        self._random = chance or random.Random()
        self.kind, self.drills, self.right, self.wrong = "", 0, 0, 0
        self.quiz: Quiz | None = None
        self.picked: int | None = None
        self._recent: list[str] = []
        self.pairs: list[tuple[str, str]] | None = None
        self.left_side: list[int] = []
        self.right_side: list[int] = []
        self.matched: set[int] = set()
        self.missed: set[int] = set()
        self.selected: int | None = None
        self.flash: int | None = None
        self._match_start, self.match_seconds = 0.0, None
        self.round, self.round_over = Round(), False
        self.goal, self.close_button = GoalBar(), Button("Kapat")
        self.counter = _label(color=FAINT)
        self.counter.setWordWrap(False)
        self.cheer, self.hint = _label(size=18, bold=True, color=GREEN), _label(color=FAINT)
        self.close_button.clicked.connect(self.closed)
        self.pages = QStackedWidget()
        self.pages.addWidget(self._card_page())
        self.pages.addWidget(self._match_page())
        self.empty = _label("Sınav için en az 4 kelimenin anlamı gerekli. Oyun oynadıkça kelimeler ve anlamları "
                            "birikir.", size=17, color=FAINT)
        empty_page = QWidget()
        empty_column = QVBoxLayout(empty_page)
        empty_column.addWidget(self.empty)
        empty_column.addStretch(1)
        self.pages.addWidget(empty_page)
        self.pages.addWidget(self._end_page())
        inside = QWidget()
        column = QVBoxLayout(inside)
        column.setContentsMargins(2, 0, 10, 8)
        column.setSpacing(8)
        top = QHBoxLayout()
        top.addWidget(self.goal, 1)
        top.addSpacing(14)
        top.addWidget(self.counter)
        top.addSpacing(14)
        top.addWidget(self.close_button)
        column.addLayout(top)
        column.addWidget(self.cheer)
        column.addWidget(self.pages)
        column.addWidget(self.hint)
        column.addStretch(1)
        outside = QVBoxLayout(self)
        outside.setContentsMargins(0, 0, 0, 0)
        outside.addWidget(_scrolled(inside))
        self._clock = QTimer(self, interval=1000)
        self._clock.timeout.connect(self._show_seconds)
        self._cheer_timer = QTimer(self, singleShot=True, interval=CHEER_MS)
        self._cheer_timer.timeout.connect(self.cheer.hide)
        self.cheer.hide()
        self.setFocusPolicy(Qt.StrongFocus)

    def _card_page(self) -> QWidget:
        page = QWidget()
        column = QVBoxLayout(page)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(8)
        self.heading = _label(size=17, bold=True, color=BLUE)
        self.word = _Spoken()
        ink_label(self.word, 36, True, BLUE)
        self.word.setCursor(Qt.PointingHandCursor)
        self.word.clicked.connect(lambda: self.quiz and self._speaker.say(self.quiz.word))
        self.line = _label(size=15)
        self.listen = Button("Dinle", main=True)
        self.listen.clicked.connect(lambda: self.quiz and self._speaker.say(self.quiz.word))
        self.options = [Cell() for _ in range(4)]
        for number, cell in enumerate(self.options):
            cell.clicked.connect(lambda _=False, n=number: self.choose(n))
        self.result, self.turkish = _label(size=19, bold=True), _label(size=15, color=FAINT)
        self.sense = _label(size=15, bold=True, color=BLUE)       # the teacher's word on it
        self.card_next = Button("Sıradaki", main=True)
        self.card_next.clicked.connect(self.next)
        column.addWidget(self.heading)
        column.addWidget(self.word)
        column.addWidget(self.line)
        listen_row = QHBoxLayout()
        listen_row.addWidget(self.listen)
        listen_row.addStretch(1)
        column.addLayout(listen_row)
        grid = QGridLayout()
        grid.setSpacing(6)
        for number, cell in enumerate(self.options):
            grid.addWidget(cell, number // 2, number % 2)
        column.addLayout(grid)
        column.addWidget(self.result)
        column.addWidget(self.turkish)
        column.addWidget(self.sense)
        next_row = QHBoxLayout()
        next_row.addWidget(self.card_next)
        next_row.addStretch(1)
        column.addLayout(next_row)
        return page

    def _match_page(self) -> QWidget:
        page = QWidget()
        column = QVBoxLayout(page)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(8)
        self.seconds = _label(color=FAINT)
        self.seconds.setWordWrap(False)
        top = QHBoxLayout()
        top.addWidget(_label("Eşleştir: kelimeye, sonra Türkçesine tıkla.", size=17, bold=True, color=BLUE), 1)
        top.addWidget(self.seconds)
        column.addLayout(top)
        grid = QGridLayout()
        grid.setSpacing(6)
        self.left_cells = [Cell(bold=True) for _ in range(5)]
        self.right_cells = [Cell() for _ in range(5)]
        for row, (left, right) in enumerate(zip(self.left_cells, self.right_cells)):
            left.clicked.connect(lambda _=False, r=row: self.pick_word(self.left_side[r]))
            right.clicked.connect(lambda _=False, r=row: self.pick_meaning(self.right_side[r]))
            grid.addWidget(left, row, 0)
            grid.addWidget(right, row, 1)
        column.addLayout(grid)
        self.match_note, self.done = _label(color=RED), _label(size=18, bold=True, color=GREEN)
        self.match_next = Button("Sıradaki", main=True)
        self.match_next.clicked.connect(self.next)
        column.addWidget(self.match_note)
        column.addWidget(self.done)
        next_row = QHBoxLayout()
        next_row.addWidget(self.match_next)
        next_row.addStretch(1)
        column.addLayout(next_row)
        return page

    def _end_page(self) -> QWidget:
        """The stop after a round: how it went and today's goal, then the game or one more round."""
        page = QWidget()
        column = QVBoxLayout(page)
        column.setContentsMargins(0, 12, 0, 0)
        column.setSpacing(10)
        self.summary, self.summary_day = _label(size=24, bold=True, color=BLUE), _label(size=17)
        self.back_button, self.again_button = Button("Oyuna dön", main=True), Button("Bir tur daha")
        self.back_button.clicked.connect(self.game_requested)
        self.again_button.clicked.connect(self.again)
        column.addWidget(self.summary)
        column.addWidget(self.summary_day)
        buttons = QHBoxLayout()
        buttons.addWidget(self.back_button)
        buttons.addWidget(self.again_button)
        buttons.addStretch(1)
        column.addLayout(buttons)
        column.addStretch(1)
        return page

    # the turns ---------------------------------------------------------------------------------
    def start(self) -> None:
        self.round.again()
        self.round_over = False
        self.drills = self.right = self.wrong = 0
        self._recent.clear()
        self.cheer.hide()
        self.next()
        self.setFocus()

    def again(self) -> None:
        """Bir tur daha: the counter starts again; the turns of the exercises go on where they were."""
        self.round.again()
        self.round_over = False
        self.next()
        self.setFocus()

    def next(self) -> None:
        if self.round.over:
            self.round_over = True
            self.quiz, self.picked, self.pairs = None, None, None
            self._clock.stop()
            self.refresh()
            return
        book = self._learning.book
        self._learning.meanings.want(book.undefined(30))
        self._learning.meanings.study(book.unchecked(TeachQueue.BATCH))
        found = book.pairs(self._random)
        self.kind = drill_kind(self.drills, self._speaker.can_speak, found is not None)
        self.drills += 1
        self.quiz, self.picked, self.pairs = None, None, None
        self._clock.stop()
        if self.kind == MATCH and found:
            self._start_match(found)
        else:
            self.quiz = book.quiz(self._random, set(self._recent))
            if self.quiz is not None:
                self._recent = (self._recent + [self.quiz.word])[-3:]
                if self.kind == LISTEN:
                    asked = self.quiz
                    QTimer.singleShot(LISTEN_WAIT_MS,
                                      lambda: self.quiz is asked and self.picked is None and self._speaker.say(asked.word))
        self.refresh()

    def _start_match(self, pairs: list[tuple[str, str]]) -> None:
        self.pairs = pairs
        self.left_side = self._random.sample(range(len(pairs)), len(pairs))
        self.right_side = self._random.sample(range(len(pairs)), len(pairs))
        self.matched, self.missed = set(), set()
        self.selected = self.flash = None
        self._match_start, self.match_seconds = time.monotonic(), None
        self.match_note.setText("")
        self._clock.start()

    def choose(self, option: int) -> None:
        if self.quiz is None or self.picked is not None:
            return
        self.picked = option
        good = option == self.quiz.answer
        if good:
            self.right += 1
            self.round.right_answer()
        else:
            self.wrong += 1
        self.round.finish()
        self._celebrate(self._learning.answer(self.quiz.word, good))
        self.refresh()

    def pick_word(self, n: int) -> None:
        if self.pairs is None or n in self.matched or self.match_seconds is not None:
            return
        self.selected = n
        self.match_note.setText("")
        self.refresh()

    def pick_meaning(self, n: int) -> None:
        """A meaning was touched: right for the chosen word, it is matched; wrong, that word counts as missed."""
        if self.pairs is None or n in self.matched or self.match_seconds is not None:
            return
        if self.selected is None:
            self.match_note.setText("Önce soldan bir kelime seç.")
            return
        self.match_note.setText("")
        if n == self.selected:
            self.matched.add(n)
            first = n not in self.missed
            if first:
                self.right += 1
                self.round.right_answer()
            self._celebrate(self._learning.answer(self.pairs[n][0], first))
            self.selected = None
            if len(self.matched) == len(self.pairs):
                self.match_seconds = int(time.monotonic() - self._match_start)
                self._clock.stop()
                self.round.finish()
        else:
            self.missed.add(self.selected)
            self.wrong += 1
            self.flash = n
            QTimer.singleShot(FLASH_MS, lambda: self._end_flash(n))
        self.refresh()

    def _end_flash(self, n: int) -> None:
        if self.flash == n:
            self.flash = None
            self.refresh()

    def _celebrate(self, said: str | None) -> None:
        if said:
            self.cheer.setText(said)
            self.cheer.show()
            self._cheer_timer.start()

    # what is shown -------------------------------------------------------------------------------
    def refresh(self) -> None:
        book = self._learning.book
        tally = book.tally()
        self.goal.show_today(self._learning.progress.today())
        self.hint.setText(f"Bu sefer {self.right} doğru, {self.wrong} yanlış. Öğrenilen kelime: "
                          f"{tally.learned} / {tally.words}")
        waiting = (self.pairs is not None and self.match_seconds is None) or (
            self.quiz is not None and self.picked is None)
        self.counter.setText("" if self.round_over else f"Soru {self.round.shown(waiting)}")
        if self.round_over:
            self.pages.setCurrentIndex(3)
            today = self._learning.progress.today()
            self.summary.setText(self.round.summary())
            self.summary_day.setText(f"Bugünkü hedef tamam: {today.right} / {today.goal} doğru."
                                     if today.right >= today.goal else f"Bugün {today.right} / {today.goal} doğru.")
        elif self.pairs is not None:
            self.pages.setCurrentIndex(1)
            self._show_match()
        elif self.quiz is not None:
            self.pages.setCurrentIndex(0)
            self._show_card()
        else:
            self.pages.setCurrentIndex(2)

    def _show_card(self) -> None:
        quiz, picked = self.quiz, self.picked
        listening = self.kind == LISTEN and picked is None
        self.heading.setText("Dinle: bu kelime ne demek?" if self.kind == LISTEN else "Bu kelime ne demek?")
        self.word.setText(quiz.word)
        self.line.setText(quiz.line.english)
        self.word.setVisible(not listening)
        self.line.setVisible(not listening)
        self.listen.setVisible(listening)
        for number, cell in enumerate(self.options):
            cell.setText(quiz.options[number])
            cell.set_look(PLAIN if picked is None else RIGHT if number == quiz.answer
                          else WRONG if number == picked else PLAIN)
        answered = picked is not None
        for widget in (self.result, self.turkish, self.card_next):
            widget.setVisible(answered)
        sense = self._learning.book.sense(quiz.line, quiz.word)
        self.sense.setVisible(answered and sense is not None)
        if answered:
            good = picked == quiz.answer
            self.result.setText("Doğru!" if good else f"Doğrusu: {quiz.options[quiz.answer]}")
            ink_label(self.result, 19, True, GREEN if good else RED)
            self.turkish.setText(quiz.line.turkish)
            self.sense.setText(sense_text(quiz.word, sense, None) if sense else "")

    def _show_match(self) -> None:
        for row, n in enumerate(self.left_side):
            cell = self.left_cells[row]
            cell.setText(self.pairs[n][0])
            cell.set_look(RIGHT if n in self.matched else CHOSEN if n == self.selected else PLAIN,
                          ring=n == self.selected)
        for row, n in enumerate(self.right_side):
            cell = self.right_cells[row]
            cell.setText(self.pairs[n][1])
            cell.set_look(RIGHT if n in self.matched else WRONG if n == self.flash else PLAIN)
        for cells in (self.left_cells, self.right_cells):
            for row, cell in enumerate(cells):
                cell.setVisible(row < len(self.pairs))
        finished = self.match_seconds is not None
        self.done.setVisible(finished)
        self.match_next.setVisible(finished)
        if finished:
            first = len(self.pairs) - len(self.missed)
            self.done.setText(f"Bitti! {self.match_seconds} saniye, {first} / {len(self.pairs)} ilk seferde.")
        self._show_seconds()

    def _show_seconds(self) -> None:
        if self.pairs is None:
            return
        seconds = self.match_seconds if self.match_seconds is not None else int(time.monotonic() - self._match_start)
        self.seconds.setText(f"{seconds} sn")

    def keyPressEvent(self, event):
        key = event.key()
        if self.round_over and key in (Qt.Key_Return, Qt.Key_Enter):
            self.game_requested.emit()
        elif Qt.Key_1 <= key <= Qt.Key_4 and self.quiz is not None and self.pairs is None:
            self.choose(key - Qt.Key_1)
        elif key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space) and (
                self.picked is not None or self.match_seconds is not None):
            self.next()
        elif key == Qt.Key_Escape:
            self.closed.emit()
        else:
            super().keyPressEvent(event)

    def hideEvent(self, event):
        self._clock.stop()
        super().hideEvent(event)
