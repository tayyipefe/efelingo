"""Page with every game: choosing one brings its pack, look and place together."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QHBoxLayout, QInputDialog, QLabel, QListWidget, QListWidgetItem,
                               QMessageBox, QPushButton, QVBoxLayout, QWidget)

from .settings import APP_NAME, GENERAL, Settings
from .window_parts import note


class GamesPage(QWidget):
    opened = Signal()           # another game is open now
    file_requested = Signal()   # a text file should be added to the pack

    def __init__(self, settings: Settings):
        super().__init__()
        self._settings, self._packs, self._loading = settings, {}, False
        self.list = QListWidget()
        self.list.itemClicked.connect(lambda item: self.choose(item.data(Qt.UserRole)))
        self.add, self.remove = QPushButton("Oyun ekle..."), QPushButton("Ayarlarını sil")
        self.file = QPushButton("Yama ya da yazı dosyası ekle...")
        self.state = QLabel()
        self.state.setWordWrap(True)
        self.add.clicked.connect(self._ask_name)
        self.remove.clicked.connect(self._ask_remove)
        self.file.clicked.connect(self.file_requested)
        buttons = QHBoxLayout()
        for button in (self.add, self.file, self.remove):
            buttons.addWidget(button)
        buttons.addStretch(1)
        column = QVBoxLayout(self)
        column.addWidget(note("Oynadığın oyuna tıkla. Oyunun hazır yazıları, görünümü ve altyazı "
                              "yeri birlikte gelir. Oynadıkça çevrilen yazılar da pakete eklenir."))
        column.addWidget(self.list, 1)
        column.addLayout(buttons)
        column.addWidget(self.state)
        self.reload()

    def names(self) -> list[str]:
        known = dict.fromkeys([*self._packs, *self._settings.profile_names])
        return sorted((n for n in known if n != GENERAL["game"]), key=str.lower) + [
            GENERAL["game"]]

    def show_packs(self, packs: dict[str, str]) -> None:
        """Game names with a short description of what their pack holds."""
        self._packs = packs
        self.reload()

    def reload(self) -> None:
        active = self._settings.profile["game"]
        self.list.clear()
        for name in self.names():
            about = [t for t in ("açık" if name == active else "", self._packs.get(name, ""),
                                 "paketsiz" if name == GENERAL["game"] else "") if t]
            item = QListWidgetItem(f"{name}\n{' · '.join(about) or 'henüz paketi yok'}")
            item.setData(Qt.UserRole, name)
            self.list.addItem(item)
            if name == active:
                self.list.setCurrentItem(item)
        general = active == GENERAL["game"]
        self.remove.setEnabled(not general)
        self.file.setEnabled(not general)

    def choose(self, game: str) -> None:
        if game == self._settings.profile["game"]:
            return
        self._settings.open_game(game)
        self.state.clear()
        self.reload()
        self.opened.emit()

    def add_game(self, game: str) -> None:
        if game.strip():
            self.choose(game.strip())

    def remove_game(self, game: str) -> None:
        self._settings.remove_profile(game)
        self.reload()
        self.opened.emit()

    def _ask_name(self) -> None:
        game, accepted = QInputDialog.getText(self, APP_NAME, "Oyunun adı:")
        if accepted:
            self.add_game(game)

    def _ask_remove(self) -> None:
        game = self._settings.profile["game"]
        text = f'"{game}" oyununun ayarları silinsin mi? Hazır yazıları silinmez.'
        if QMessageBox.question(self, APP_NAME, text) == QMessageBox.Yes:
            self.remove_game(game)
