# SPDX-License-Identifier: AGPL-3.0-only
"""The Öğren page, as on the Android phone and the iPhone: today's streak and goal first, then Kısa pratik (a round of
five exercises of Kelime sına) and Oyuna dön, the lines heard in games word by word, the week and the badges. Under
"Defter ve ayarlar", folded: the day's goal, the evening reminder (asked about once, the first time the goal is met),
where the words' meanings come from (the English teacher or this computer), the most heard words, Anki and clearing."""
import time
from pathlib import Path

from PySide6.QtCore import QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QFileDialog, QLabel, QStackedWidget, QVBoxLayout, QWidget

from . import learn_badges as badges
from . import sketch, slips
from .ink import Button, Choice
from .learn_views import QuizView, ReadView, Speaker
from .learning import Learning
from .practice_round import TEACHER_ON, practice_text
from .lessons import anki_file
from .log import get_logger
from .progress import GOALS, reminder_offer, today_text, week_text
from .settings import Settings
from .teacher import meanings_text
from .window_page import Page
from .window_parts import NOTE, note, part

WEEK_MS = 7 * 86_400_000
OFFER_MS = 900          # the question about the reminder comes after the cheer is seen
log = get_logger()


class BadgeRows(QWidget):
    """The badges, one line for each kind: earned ones filled in gold, the ones to come only a faint ring."""
    NAMES = ((badges.STREAK, "Seri"), (badges.LEARNED, "Öğrenilen"), (badges.MET, "Oyunda"))
    ROW, SIZE, LABEL = 52, 40, 96

    def __init__(self):
        super().__init__()
        self.shown: set[str] = set()
        self.setFixedHeight(self.ROW * len(self.NAMES))

    def sizeHint(self) -> QSize:
        return QSize(self.LABEL + 5 * (self.SIZE + 10), self.ROW * len(self.NAMES))

    def show_badges(self, shown: set[str]) -> None:
        self.shown = shown
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        for row, (kind, name) in enumerate(self.NAMES):
            mid = row * self.ROW + self.ROW / 2
            p.setFont(sketch.hand(15))
            p.setPen(sketch.PENCIL)
            p.drawText(QRectF(0, mid - 14, self.LABEL, 28), Qt.AlignVCenter | Qt.AlignLeft, name)
            for n, badge in enumerate(b for b in badges.ALL if b.kind == kind):
                have = badge.id in self.shown
                x = self.LABEL + n * (self.SIZE + 10) + self.SIZE / 2
                circle = QRectF(x - self.SIZE / 2, mid - self.SIZE / 2, self.SIZE, self.SIZE)
                if have:
                    p.setPen(Qt.NoPen)
                    p.setBrush(sketch.GOLD)
                    p.drawEllipse(circle)
                sketch.stroke(p, sketch.ring(circle, n + row * 7), sketch.PENCIL if have else sketch.FAINT,
                              1.6 if have else 1.0, have)
                p.setFont(sketch.hand(11 if len(badge.mark) > 3 else 14, bold=True))
                p.setPen(sketch.BLUE if have else sketch.FAINT)
                p.drawText(circle, Qt.AlignCenter, badge.mark)
        p.end()


class LearnPage(QWidget):
    remind_changed = Signal(bool)
    meanings_changed = Signal()
    key_requested = Signal()        # the teacher was chosen without a Gemini key
    game_requested = Signal()       # Oyuna dön: the window steps aside for PS Remote Play

    def __init__(self, settings: Settings, learning: Learning, speaker: Speaker):
        super().__init__()
        self._settings, self._learning = settings, learning
        self.read, self.quiz = ReadView(learning, speaker), QuizView(learning, speaker)
        self.home = Page(settings)
        self.reading, self.asking = Button("Kelime kelime oku"), Button("Kısa pratik", main=True)
        self.back = Button("Oyuna dön")
        self.more = Button("Defter ve ayarlar")
        self.teacher_note = note(TEACHER_ON)
        self.lines_count, self.learned_count = QLabel(), QLabel()
        self.today, self.week, self.frequent, self.badges = note(""), note(""), note(""), note("")
        self.badge_rows = BadgeRows()
        self.goal = Choice([(f"{g} kelime", str(g)) for g in GOALS])
        self.remind = Choice([("Kapalı", "off"), ("Akşam 8'de", "on")])
        self.intro = note("")
        self.meaning_choice = Choice([("Gemini öğretmen", "gemini"), ("Bilgisayar", "computer")])
        self.meanings_note = note("")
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
        self.back.clicked.connect(self.game_requested)
        self.more.clicked.connect(self.toggle_more)
        self.quiz.game_requested.connect(self._back_from_quiz)
        self.read.closed.connect(self.show_home)
        self.quiz.closed.connect(self.show_home)
        self.goal.changed.connect(self._goal_chosen)
        self.remind.changed.connect(self._remind_chosen)
        self.meaning_choice.changed.connect(self._meanings_chosen)
        self.anki.clicked.connect(self.export_anki)
        self.wipe.clicked.connect(self.clear)
        self._later = QTimer(self, singleShot=True, interval=300)
        self._later.timeout.connect(self.refresh)
        learning.changed.connect(self._later.start)
        learning.goal_met.connect(lambda: QTimer.singleShot(OFFER_MS, self.offer_reminder))
        self.refresh()

    def _build(self) -> None:
        for label in (self.lines_count, self.learned_count, self.anki_count):
            label.setStyleSheet(f"color: {NOTE.name()}; font-size: 13px;")
        # the folded part: every setting and tool of the page, none taken away
        self.folded = QWidget()
        more = QVBoxLayout(self.folded)
        more.setContentsMargins(0, 0, 0, 0)
        more.setSpacing(8)
        more.addWidget(part("Seri ve hedef"))
        more.addLayout(Page._row(QLabel("Günlük hedef"), self.goal))
        more.addLayout(Page._row(QLabel("Hatırlatma"), self.remind))
        more.addWidget(note("Hedefin tamam değilse akşam 8'de tepsiden haber verir; yalnız program açıkken."))
        more.addWidget(note("Tepsideki simgenin üstüne gelince serin ve bugünkü hedefin görünür."))
        more.addWidget(part("Kelime anlamları"))
        more.addWidget(self.meaning_choice)
        more.addWidget(self.meanings_note)
        more.addWidget(part("Kelimeler"))
        more.addWidget(self.frequent)
        more.addLayout(Page._row(self.anki, self.anki_count))
        more.addWidget(self.anki_note)
        more.addLayout(Page._row(self.wipe))
        self.folded.setVisible(False)

        column = QVBoxLayout()
        column.setSpacing(8)
        column.addWidget(self.intro)
        column.addWidget(self.today)
        column.addLayout(Page._row(self.asking, self.back))
        column.addWidget(self.learned_count)
        column.addLayout(Page._row(self.reading, self.lines_count))
        column.addWidget(self.week)
        column.addWidget(part("Rozetler"))
        column.addWidget(self.badges)
        column.addWidget(self.badge_rows)
        column.addWidget(self.teacher_note)
        column.addLayout(Page._row(self.more))
        column.addWidget(self.folded)
        column.addStretch(1)
        self.home.scroll(column)

    # what is shown -----------------------------------------------------------------------------
    def refresh(self) -> None:
        book, progress = self._learning.book, self._learning.progress
        tally = book.tally()
        self.lines_count.setText(f"{tally.lines} cümle, {tally.words} kelime")
        self.learned_count.setText(practice_text(tally.learned))
        self.today.setText(today_text(progress.today()))
        self.week.setText(week_text(progress.week(), book.new_words(int(time.time() * 1000) - WEEK_MS)))
        self.goal.set_value(str(progress.goal))
        self.remind.set_value("on" if self._settings.data.get("remind") else "off")
        teacher = self._settings.teacher_on
        self.meaning_choice.set_value("gemini" if teacher else "computer")
        self.meanings_note.setText(meanings_text(teacher))
        self.teacher_note.setVisible(teacher and self.folded.isHidden())
        self.intro.setVisible(tally.lines == 0)
        self.intro.setText(
            "Oyunda geçen her cümle bu bilgisayardaki bir deftere yazılır. Gemini öğretmen kelimelerin anlamı için "
            "cümlelerin yazısını okur; bunun için cümleler Google'a gider." if teacher else
            "Oyunda geçen her cümle bu bilgisayardaki bir deftere yazılır, hiçbiri bilgisayardan çıkmaz. "
            "Kelimelerin Türkçesi de bu bilgisayarda bulunur.")
        stats, kept = self._learning.badge_stats(), progress.badges()
        self.badges.setText(badges.badges_text(stats, kept))
        self.badge_rows.show_badges({b.id for b in badges.shown(stats, kept)})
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
    def toggle_more(self) -> None:
        """Defter ve ayarlar opens under the button, or folds away again."""
        self.folded.setVisible(self.folded.isHidden())
        self.more.setText("Defter ve ayarları gizle" if self.folded.isVisible() else "Defter ve ayarlar")
        self.refresh()

    def _back_from_quiz(self) -> None:
        self.show_home()
        self.game_requested.emit()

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

    def _meanings_chosen(self, value: str) -> None:
        if value == "gemini" and not self._settings.gemini_key:
            self.key_requested.emit()               # the key is asked for right away
            if not self._settings.gemini_key:
                self.refresh()
                return
        self._settings.data["meanings"] = value
        self.meanings_changed.emit()
        self.refresh()
        if value == "gemini":
            self._learning.catch_up()

    def showEvent(self, event):
        self._learning.open = True
        super().showEvent(event)

    def hideEvent(self, event):
        self._learning.open = False
        super().hideEvent(event)

    def _remind_chosen(self, value: str) -> None:
        on = value == "on"
        self._settings.data["remind_asked"] = True
        if bool(self._settings.data.get("remind")) != on:
            self._settings.data["remind"] = on
            self.remind_changed.emit(on)

    def offer_reminder(self) -> None:
        """The day's goal was met just now: with the reminder off, asked once whether to turn it on."""
        data = self._settings.data
        if not self.isVisible() or not reminder_offer(bool(data.get("remind")), bool(data.get("remind_asked"))):
            return      # asked on the page where the goal was met, not later out of nowhere
        data["remind_asked"] = True
        if slips.ask(self, "Serin başladı. Serini korumak için her akşam 8'de hatırlatayım mı? O günün hedefini "
                           "bitirdiysen hiçbir şey demem. Öğren sayfasından istediğin zaman kapatabilirsin.",
                     "Hatırlat", "Gerek yok"):
            self.remind.set_value("on")
            self._remind_chosen("on")
        else:
            self._settings.save()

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
        if slips.ask_yes(self, "Öğren defterindeki bütün cümleler, kelimeler, seri, puanlar ve rozetler silinsin mi? "
                               "Geri alınamaz."):
            self._learning.clear()
            self.refresh()
