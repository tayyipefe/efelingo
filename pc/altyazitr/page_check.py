"""Page that shows how the last texts were read and translated."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QHBoxLayout, QListWidgetItem, QVBoxLayout, QWidget

from .ink import Button, Choice, Rows
from .measure import STAGES
from .records import Record, Records, seconds
from .window_parts import note

CHOICES = [("Hepsi", "all"), ("Konuşmalar", "talks"), ("Yavaşlar", "slow"), ("Cevapsızlar", "none")]


def in_words(record: Record) -> str:
    """Three lines: the English, the Turkish, and how it went."""
    english = record.corrected or record.read
    about = (f"{record.when}, {record.kind}, {record.engine}, okuma "
             f"{seconds(record.read_ms / 1000)}, cevap {seconds(record.answer_s)}")
    if record.corrected:
        about += f". Ekranda okunan: {record.read}"
    lines = (english, record.turkish or "Cevap yok", about)
    return "\n".join(line.replace("\n", " ") for line in lines)


class CheckPage(QWidget):
    BAD = Qt.UserRole + 1

    def __init__(self, records: Records):
        super().__init__()
        self._records, self._shown = records, None
        self.choice, self.list, self.summary = Choice(CHOICES), Rows("check"), note("")
        self.copy, self.empty = Button("Listeyi kopyala"), Button("Listeyi temizle")
        self.choice.changed.connect(lambda _: self.reload())
        self.copy.clicked.connect(self._copy)
        self.empty.clicked.connect(self._empty)
        column, buttons = QVBoxLayout(self), QHBoxLayout()
        column.setContentsMargins(0, 0, 0, 0)
        column.addWidget(note("Okunan son yazılar: kim çevirdi, kaç saniye sürdü. Kırmızı olanlar "
                              "yavaş ya da cevapsız. Liste yalnız bu bilgisayarda durur, program "
                              "kapanınca silinir."))
        column.addWidget(self.summary)
        column.addWidget(self.choice)
        column.addWidget(self.list, 1)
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
            item = QListWidgetItem(in_words(record))
            item.setData(Qt.UserRole, record)
            item.setData(self.BAD, record.slow or not record.turkish)
            self.list.addItem(item)
        bar.setValue(place)

    def _copy(self) -> None:
        records = self._records.chosen(self.choice.value())
        QApplication.clipboard().setText("\n\n".join(
            [self._records.summary(), *(in_words(r) for r in records)]))

    def _empty(self) -> None:
        self._records.clear()
        self.reload()
