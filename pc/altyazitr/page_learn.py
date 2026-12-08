# SPDX-License-Identifier: AGPL-3.0-only
"""The Öğren page, as on the Android phone and the iPhone: the lines heard in games word by word, the words asked in
turns, the streak and the day's goal, the evening reminder and the words for Anki."""
import time
from pathlib import Path

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import QFileDialog, QLabel, QStackedWidget, QVBoxLayout, QWidget

from . import slips
from .ink import Button, Choice
from .learn_views import QuizView, ReadView, Speaker
from .learning import Learning
from .lessons import anki_file
from .log import get_logger
from .progress import GOALS, today_text, week_text
from .settings import Settings
from .window_page import Page
from .window_parts import NOTE, note, part

WEEK_MS = 7 * 86_400_000
log = get_logger()


class LearnPage(QWidget):
    remind_changed = Signal(bool)

    def __init__(self, settings: Settings, learning: Learning, speaker: Speaker):
        super().__init__()
        self._settings, self._learning = settings, learning
        self.read, self.quiz = ReadView(learning, speaker), QuizView(learning, speaker)
        self.home = Page(settings)
        self.reading, self.asking = Button("Kelime kelime oku"), Button("Kelime sına", main=True)
        self.lines_count, self.learned_count = QLabel(), QLabel()
        self.today, self.week, self.frequent = note(""), note(""), note("")
        self.goal = Choice([(f"{g} kelime", str(g)) for g in GOALS])
        self.remind = Choice([("Kapalı", "off"), ("Akşam 8'de", "on")])
        self.anki, self.anki_count = Button("Anki'ye aktar"), QLabel()
        self.anki_note = note("Anlamı bulunan kelimeler geçtikleri cümleyle bir dosyaya yazılır; Anki'de İçe aktar "
                              "ile açılır.")
        self.wipe = Button("Defteri sil")
        self._build()
        self.stack = QStackedWidget()
        for widget in (self.home, self.read, self.quiz):
            self.stack.addWidget(widget)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.addWidget(self.stack)
        self.reading.clicked.connect(self.open_read)
        self.asking.clicked.connect(self.open_quiz)
        self.read.closed.connect(self.show_home)
        self.quiz.closed.connect(self.show_home)
        self.goal.changed.connect(self._goal_chosen)
        self.remind.changed.connect(self._remind_chosen)
        self.anki.clicked.connect(self.export_anki)
        self.wipe.clicked.connect(self.clear)
        self._later = QTimer(self, singleShot=True, interval=300)
        self._later.timeout.connect(self.refresh)
        learning.changed.connect(self._later.start)
        self.refresh()

    def _build(self) -> None:
        for label in (self.lines_count, self.learned_count, self.anki_count):
            label.setStyleSheet(f"color: {NOTE.name()}; font-size: 13px;")
        column = QVBoxLayout()
        column.setSpacing(8)
        column.addWidget(note("Oyunda geçen her cümle bu bilgisayardaki bir deftere yazılır, hiçbiri bilgisayardan "
                              "çıkmaz. Kelimelerin Türkçesi de bu bilgisayarda bulunur."))
        column.addLayout(Page._row(self.reading, self.lines_count))
        column.addLayout(Page._row(self.asking, self.learned_count))
        column.addWidget(part("Seri ve hedef"))
        column.addWidget(self.today)
        column.addLayout(Page._row(QLabel("Günlük hedef"), self.goal))
        column.addWidget(self.week)
        column.addLayout(Page._row(QLabel("Hatırlatma"), self.remind))
        column.addWidget(note("Hedefin tamam değilse akşam 8'de tepsiden haber verir; yalnız program açıkken."))
        column.addWidget(part("Kelimeler"))
        column.addWidget(self.frequent)
        column.addLayout(Page._row(self.anki, self.anki_count))
        column.addWidget(self.anki_note)
        column.addLayout(Page._row(self.wipe))
        column.addStretch(1)
        self.home.scroll(column)

    # what is shown -----------------------------------------------------------------------------
    def refresh(self) -> None:
        book, progress = self._learning.book, self._learning.progress
        tally = book.tally()
        self.lines_count.setText(f"{tally.lines} cümle, {tally.words} kelime")
        self.learned_count.setText(f"{tally.learned} kelime öğrenildi")
        self.today.setText(today_text(progress.today()))
        self.week.setText(week_text(progress.week(), book.new_words(int(time.time() * 1000) - WEEK_MS)))
        self.goal.set_value(str(progress.goal))
        self.remind.set_value("on" if self._settings.data.get("remind") else "off")
        self.frequent.setText(self._frequent_text())
        known = book.known()
        self.anki_count.setText(f"{known} kelime, dosyaya")
        for widget in (self.anki, self.anki_count, self.anki_note):
            widget.setVisible(known > 0)
        self.wipe.setVisible(tally.lines > 0)
        if self.stack.currentWidget() is self.read:
            self.read.refresh()
        elif self.stack.currentWidget() is self.quiz:
            self.quiz.refresh()

    def _frequent_text(self) -> str:
        book = self._learning.book
        top = book.frequent_fresh(8)
        if not top:
            return "Oyun oynadıkça en çok geçen kelimeler burada görünür."
        self._learning.meanings.want([word for word, _ in top])
        return "En çok geçenler: " + ", ".join(
            f"{word} ({book.meaning(word)})" if book.meaning(word) else word for word, _ in top)

    # what is done ------------------------------------------------------------------------------
    def show_home(self) -> None:
        self.stack.setCurrentWidget(self.home)
        self.refresh()

    def open_read(self) -> None:
        self.stack.setCurrentWidget(self.read)
        self.read.open()

    def open_quiz(self) -> None:
        self._learning.catch_up()
        self.stack.setCurrentWidget(self.quiz)
        self.quiz.start()

    def _goal_chosen(self, value: str) -> None:
        self._learning.progress.goal = int(value)
        self.refresh()

    def _remind_chosen(self, value: str) -> None:
        on = value == "on"
        if bool(self._settings.data.get("remind")) != on:
            self._settings.data["remind"] = on
            self.remind_changed.emit(on)

    def export_anki(self) -> None:
        start = str(Path.home() / "Desktop" / "Efelingo-kelimeler.txt")
        place, _ = QFileDialog.getSaveFileName(self, "Anki'ye aktar", start, "Yazı dosyası (*.txt)")
        if place:
            self.write_anki(Path(place))

    def write_anki(self, place: Path) -> bool:
        try:
            place.write_text(anki_file(self._learning.book.cards()), encoding="utf-8")
        except OSError:
            log.exception("Anki dosyası yazılamadı")
            slips.tell(self, "Dosya yazılamadı.")
            return False
        slips.tell(self, "Kaydedildi. Anki'de İçe aktar ile bu dosyayı aç.")
        return True

    def clear(self) -> None:
        if slips.ask_yes(self, "Öğren defterindeki bütün cümleler, kelimeler, seri ve puanlar silinsin mi? "
                               "Geri alınamaz."):
            self._learning.clear()
            self.refresh()
