"""Page with the saved sentences and the last talks, in both languages."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QListWidgetItem, QVBoxLayout, QWidget

from .ink import Button, Rows
from .settings import Settings
from .talks import History, Notebook
from .window_parts import note, part


class NotebookPage(QWidget):
    def __init__(self, settings: Settings, book: Notebook, history: History):
        super().__init__()
        self._settings, self._book, self._history = settings, book, history
        self._shown: dict[Rows, list] = {}
        self.notes, self.talks = Rows("pair"), Rows("pair")
        self.remove, self.keep = Button("Seçileni sil"), Button("Seçileni deftere ekle")
        self.remove.clicked.connect(self._remove)
        self.keep.clicked.connect(self._keep)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.addWidget(note("Oyunda Ctrl+Alt+K, ekrandaki son konuşmayı buraya kaydeder. "
                              "Defter yalnız bu bilgisayarda durur."))
        column.addWidget(self.notes, 1)
        column.addLayout(self._left(self.remove))
        column.addWidget(part("Son konuşmalar"))
        column.addWidget(note("Program kapanınca silinir."))
        column.addWidget(self.talks, 1)
        column.addLayout(self._left(self.keep))
        self.reload()

    @staticmethod
    def _left(button: Button) -> QHBoxLayout:
        row = QHBoxLayout()
        row.addWidget(button)
        row.addStretch(1)
        return row

    def reload(self) -> None:
        """Newest first; an unchanged list keeps its chosen row."""
        for widget, entries in ((self.notes, self._book.all()[::-1]),
                                (self.talks, self._history.all()[::-1])):
            texts = [f"{e.english}\n{e.turkish}" for e in entries]
            if self._shown.get(widget) == texts:
                continue
            self._shown[widget] = texts
            widget.clear()
            for text, entry in zip(texts, entries):
                item = QListWidgetItem(text)
                item.setData(Qt.UserRole, entry)
                widget.addItem(item)

    def _remove(self) -> None:
        item = self.notes.currentItem()
        if item is not None:
            self._book.remove(item.data(Qt.UserRole))
            self.reload()

    def _keep(self) -> None:
        item = self.talks.currentItem()
        if item is not None:
            talk = item.data(Qt.UserRole)
            self._book.add(talk.english, talk.turkish, self._settings.profile["game"])
            self.reload()
