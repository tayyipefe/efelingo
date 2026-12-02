"""Page with saved settings, the way back to the first settings, and the opening film."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QHBoxLayout, QInputDialog, QListWidget, QListWidgetItem,
                               QMessageBox, QPushButton, QVBoxLayout, QWidget)

from .saves import AUTO, Saves
from .settings import Settings
from .window_parts import note, part

TITLE = "Efelingo"


class SavesPage(QWidget):
    replaced = Signal()          # other settings are in use now
    changed = Signal()           # only the opening film was switched
    intro_requested = Signal()

    def __init__(self, settings: Settings, saves: Saves):
        super().__init__()
        self._settings, self._saves = settings, saves
        self.list = QListWidget()
        self.save, self.load = QPushButton("Şimdiki ayarları kaydet..."), QPushButton("Yükle")
        self.remove = QPushButton("Sil")
        self.reset_game = QPushButton("Bu oyunu döndür")
        self.reset_all = QPushButton("Her şeyi döndür")
        self.intro = QCheckBox("Açılışta film jeneriği oynasın")
        self.watch = QPushButton("Şimdi izle")
        self.list.itemSelectionChanged.connect(self._refresh)
        self.list.itemDoubleClicked.connect(lambda _: self._load())
        self.save.clicked.connect(self._save)
        self.load.clicked.connect(self._load)
        self.remove.clicked.connect(self._remove)
        self.reset_game.clicked.connect(self._reset_game)
        self.reset_all.clicked.connect(self._reset_all)
        self.intro.toggled.connect(self._switch_intro)
        self.watch.clicked.connect(self.intro_requested)
        column = QVBoxLayout(self)
        column.addWidget(part("Kayıtlarım"))
        column.addWidget(note("Bütün oyunların ayarları bir ada kaydedilir. Gemini anahtarın ve "
                              "gizli yazıların kayda girmez."))
        column.addWidget(self.list, 1)
        column.addLayout(self._row(self.save, self.load, self.remove))
        column.addWidget(part("Varsayılana döndür"))
        column.addWidget(note("Ayarlar ilk hâline döner. Anahtarın, gizli yazıların, defterin ve "
                              f"kayıtların silinmez. Vazgeçersen \"{AUTO}\" kaydını yükle."))
        column.addLayout(self._row(self.reset_game, self.reset_all))
        column.addWidget(part("Açılış"))
        column.addLayout(self._row(self.intro, self.watch))
        self.reload()

    @staticmethod
    def _row(*widgets) -> QHBoxLayout:
        row = QHBoxLayout()
        for widget in widgets:
            row.addWidget(widget)
        row.addStretch(1)
        return row

    def reload(self) -> None:
        self.intro.blockSignals(True)
        self.intro.setChecked(bool(self._settings.data["intro"]))
        self.intro.blockSignals(False)
        self.list.clear()
        for save in self._saves.all():
            item = QListWidgetItem(f"{save.name}\n{save.when.replace('T', ' ')}")
            item.setData(Qt.UserRole, save.name)
            self.list.addItem(item)
        self._refresh()

    def _refresh(self) -> None:
        chosen = self._chosen() is not None
        self.load.setEnabled(chosen)
        self.remove.setEnabled(chosen)

    def _chosen(self) -> str | None:
        items = self.list.selectedItems()
        return items[0].data(Qt.UserRole) if items else None

    def _sure(self, text: str) -> bool:
        return QMessageBox.question(self, TITLE, text) == QMessageBox.Yes

    def _save(self) -> None:
        name, accepted = QInputDialog.getText(self, TITLE, "Kaydın adı:")
        if not accepted or not name.strip():
            return
        if self._saves.has(name) and not self._sure(f'"{name.strip()}" kaydı değiştirilsin mi?'):
            return
        self._saves.add(name, self._settings)
        self.reload()

    def _load(self) -> None:
        name = self._chosen()
        if name is not None:
            self._saves.load(name, self._settings)
            self.replaced.emit()

    def _remove(self) -> None:
        name = self._chosen()
        if name is not None and self._sure(f'"{name}" kaydı silinsin mi?'):
            self._saves.remove(name)
            self.reload()

    def _reset_game(self) -> None:
        game = self._settings.profile["game"]
        if self._sure(f'"{game}" oyununun ayarları ilk hâline dönsün mü?'):
            self._saves.add(AUTO, self._settings)
            self._settings.reset_game()
            self.replaced.emit()

    def _reset_all(self) -> None:
        if self._sure("Bütün oyunların ayarları ilk hâline dönsün mü?"):
            self._saves.add(AUTO, self._settings)
            self._settings.reset_all()
            self.replaced.emit()

    def _switch_intro(self, on: bool) -> None:
        self._settings.data["intro"] = on
        self.changed.emit()
