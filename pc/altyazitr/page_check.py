"""Page that shows how the last texts were read and translated."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QHBoxLayout, QListWidgetItem, QVBoxLayout, QWidget

from .feedback import SCORES, FeedbackBook
from .ink import Button, Choice, Rows
from .measure import STAGES
from .slips import ask_yes
from .records import Record, Records, seconds
from .window_parts import note

CHOICES = [("Hepsi", "all"), ("Konuşmalar", "talks"), ("Yavaşlar", "slow"), ("Cevapsızlar", "none")]


def english_of(record: Record) -> str:
    return record.corrected or record.read


def in_words(record: Record, score: str | None = None) -> str:
    """Three lines: the English, the Turkish, and how it went; the player's score after them."""
    english = record.corrected or record.read
    about = (f"{record.when}, {record.kind}, {record.engine}, okuma "
             f"{seconds(record.read_ms / 1000)}, cevap {seconds(record.answer_s)}")
    if record.corrected:
        about += f". Ekranda okunan: {record.read}"
    if score:
        about += f". Senin puanın: {score}"
    lines = (english, record.turkish or "Cevap yok", about)
    return "\n".join(line.replace("\n", " ") for line in lines)


class CheckPage(QWidget):
    BAD = Qt.UserRole + 1

    def __init__(self, records: Records, feedback: FeedbackBook | None = None, game=lambda: ""):
        super().__init__()
        self._records, self._shown = records, None
        self._feedback, self._game = feedback or FeedbackBook(None), game
        # small and only for a chosen line: nothing asks the player during the game
        self.scores = {score: Button(score) for score in SCORES}
        self.forget = Button("Puanları sil")
        for score, button in self.scores.items():
            button.clicked.connect(lambda _=False, s=score: self._rate(s))
        self.forget.clicked.connect(self._forget)
        self.choice, self.list, self.summary = Choice(CHOICES), Rows("check"), note("")
        self.copy, self.empty = Button("Listeyi kopyala"), Button("Listeyi temizle")
        self.choice.changed.connect(lambda _: self.reload())
        self.copy.clicked.connect(self._copy)
        self.empty.clicked.connect(self._empty)
        column, buttons = QVBoxLayout(self), QHBoxLayout()
        column.setContentsMargins(0, 0, 0, 0)
        column.addWidget(note("Okunan son yazılar: kim çevirdi, kaç saniye sürdü. Kırmızı olanlar "
                              "yavaş ya da cevapsız. Liste yalnız bu bilgisayarda durur, program "
                              "kapanınca silinir. Bir satırı seçip çevirisine puan verebilirsin; puanlar "
                              "yalnız bu bilgisayarda kalır, hiçbir yere gönderilmez."))
        column.addWidget(self.summary)
        column.addWidget(self.choice)
        column.addWidget(self.list, 1)
        rating = QHBoxLayout()
        for button in self.scores.values():
            rating.addWidget(button)
        rating.addStretch(1)
        rating.addWidget(self.forget)
        column.addLayout(rating)
        self.list.currentRowChanged.connect(lambda _: self._can_rate())
        buttons.addWidget(self.copy)
        buttons.addWidget(self.empty)
        buttons.addStretch(1)
        column.addLayout(buttons)
        self.reload()

    def reload(self) -> None:
        """An unchanged list keeps its place."""
        state = self._records.version, self.choice.value()
        if state == self._shown:
            return
        bar = self.list.verticalScrollBar()
        place = bar.value() if self._shown and self._shown[1] == state[1] else 0
        self._shown = state
        self.summary.setText(f"{self._records.summary()}\nGenelde: {STAGES.line()}")
        self.list.clear()
        for record in self._records.chosen(state[1]):
            item = QListWidgetItem(in_words(record, self._score(record)))
            item.setData(Qt.UserRole, record)
            item.setData(self.BAD, record.slow or not record.turkish)
            self.list.addItem(item)
        bar.setValue(place)
        self._can_rate()

    def _chosen(self) -> Record | None:
        item = self.list.currentItem()
        record = item.data(Qt.UserRole) if item is not None else None
        return record if record is not None and record.turkish else None

    def _can_rate(self) -> None:
        for button in self.scores.values():
            button.setEnabled(self._chosen() is not None)
        self.forget.setEnabled(bool(self._feedback.all()))

    def _score(self, record: Record) -> str | None:
        return self._feedback.score_of(self._game(), english_of(record), record.turkish) if record.turkish else None

    def _rate(self, score: str) -> None:
        record = self._chosen()
        if record is None:
            return
        self._feedback.rate(english=english_of(record), turkish=record.turkish, engine=record.engine,
                            game=self._game(), score=score, read_ms=record.read_ms, answer_s=record.answer_s)
        self._refresh_rows()

    def _forget(self) -> None:
        if ask_yes(self, f"Verdiğin {len(self._feedback.all())} puan silinsin mi? Geri alınamaz."):
            self._feedback.clear()
            self._refresh_rows()

    def _refresh_rows(self) -> None:
        for n in range(self.list.count()):
            item = self.list.item(n)
            record = item.data(Qt.UserRole)
            item.setText(in_words(record, self._score(record)))
        self._can_rate()

    def _copy(self) -> None:
        records = self._records.chosen(self.choice.value())
        QApplication.clipboard().setText("\n\n".join(
            [self._records.summary(), *(in_words(r) for r in records)]))

    def _empty(self) -> None:
        self._records.clear()
        self.reload()
