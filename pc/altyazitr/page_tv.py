"""Page that connects the notebook with Efelingo on a television or phone."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QRegularExpressionValidator
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QListWidgetItem, QVBoxLayout

from .ink import Button, Check, Choice, Rows, Ruler
from .settings import Settings
from .sketch import BLUE
from .window_page import Page
from .window_parts import note, part

CODE, ADDRESS = r"\d{0,4}", r"[0-9.]{0,15}"


class TvPage(Page):
    changed = Signal()            # the television, its code or what is sent
    chosen = Signal(object)       # Screen
    search_requested = Signal()
    connect_requested = Signal()
    pack_requested = Signal()
    moved = Signal()              # the place of the Turkish, show it

    def __init__(self, settings: Settings):
        super().__init__(settings)
        self.list, self.search = Rows("save"), Button("Televizyonu ara")
        self.list.setFixedHeight(96)
        self.list.hide()             # takes room only when something was found
        self.address, self.code = self._field(ADDRESS, 150), self._field(CODE, 70)
        self.join, self.state = Button("Bağlan", main=True), QLabel()
        self.state.setWordWrap(True)
        self.send = Check("Çeviriyi televizyona gönder")
        self.all = Check("Menüleri ve öbür yazıları da gönder")
        self.help = Check("Televizyona çeviride yardım et")
        self.pack = Button("Bu oyunun yazılarını gönder")
        self.stand = Choice([("İngilizcenin altı", "below"), ("Üstü", "above"), ("Sabit yer", "fixed")])
        self.move_ruler, self.look = Ruler(-100, 100), Button("Televizyonda göster")
        self.stand.changed.connect(self._stand_chosen)
        self.move_ruler.valueChanged.connect(self._ruler_moved)
        self.look.clicked.connect(self.moved)
        self.search.clicked.connect(self._search)
        self.list.currentItemChanged.connect(self._picked)
        self.address.textChanged.connect(lambda v: self._keep("address", v.strip()))
        self.code.textChanged.connect(lambda v: self._keep("code", v.strip()))
        self.send.toggled.connect(lambda on: self._keep("send", on))
        self.all.toggled.connect(lambda on: self._keep("all", on))
        self.help.toggled.connect(lambda on: self._keep("help", on))
        self.join.clicked.connect(self.connect_requested)
        self.pack.clicked.connect(self.pack_requested)
        column = QVBoxLayout()
        column.setSpacing(7)
        column.addWidget(note("Televizyonda (ya da telefonda) Efelingo'yu aç. Ekranında bir "
                              "adres ve 4 rakam yazar. İkisi aynı Wi-Fi'da olmalı. Bağlan'a "
                              "basınca televizyonda Efelingo açılır; oyuna BAŞLAT ile dönülür."))
        column.addWidget(part("Televizyon"))
        find = QHBoxLayout()
        find.addWidget(self.search)
        find.addWidget(self.state, 1)
        column.addLayout(find)
        column.addWidget(self.list)
        column.addLayout(self._row(QLabel("Adres"), self.address, QLabel("Kod"), self.code,
                                   self.join))
        column.addWidget(part("Ne yapılsın?"))
        column.addWidget(self.send)
        column.addWidget(self.all)
        column.addWidget(note("Oyunu bu laptop okur; burada çevrilen televizyonda da çıkar. "
                              "Televizyonda görev \"Yalnız ekran\" olmalı."))
        column.addWidget(part("Altyazının televizyondaki yeri"))
        column.addLayout(self._row(self.stand))
        column.addLayout(self._row(QLabel("Yukarı"), self.move_ruler, QLabel("Aşağı"), self.look))
        column.addWidget(note("Her oyun için ayrı saklanır. Çubuğu oynatırken televizyona bak: "
                              "yazı orada anında yer değiştirir."))
        column.addWidget(part("Televizyon kendisi okursa"))
        column.addWidget(self.help)
        column.addWidget(note("Oyunu televizyon okur; cümleyi bu laptoba sorar. Cevap yama, "
                              "Gemini ya da Qwen'den gelir. Windows izin sorarsa yalnız \"Özel "
                              "ağlar\"a izin ver. Açınca bir kez Bağlan'a bas."))
        column.addWidget(part("Laptop kapalıyken"))
        column.addLayout(self._row(self.pack))
        column.addWidget(note("Seçili oyunun yaması ve hazır yazıları televizyona kopyalanır; "
                              "sonra laptop olmadan da oradan çevrilir."))
        column.addStretch(1)
        self.scroll(column)
        self.reload()

    @staticmethod
    def _field(pattern: str, width: int) -> QLineEdit:
        field = QLineEdit()
        field.setValidator(QRegularExpressionValidator(pattern))
        field.setFixedWidth(width)
        field.setStyleSheet(f"border: none; border-bottom: 2px solid {BLUE.name()}; "
                            f"background: transparent; color: {BLUE.name()}; padding: 2px 4px;")
        return field

    def show_profile(self, profile: dict) -> None:
        tv = self.settings.data["tv"]
        for field, key in ((self.address, "address"), (self.code, "code")):
            if field.text() != tv[key]:
                field.setText(tv[key])
        self.send.setChecked(tv["send"])
        self.all.setChecked(tv["all"])
        self.help.setChecked(tv["help"])
        self.stand.set_value(profile["tv_place"])
        self.move_ruler.setValue(profile["tv_moves"].get(profile["tv_place"], 0))

    def _stand_chosen(self, kind: str) -> None:
        if self._loading:
            return
        profile = self.settings.profile
        profile["tv_place"] = kind
        self._loading = True      # the ruler shows what this choice had; nothing new is chosen
        self.move_ruler.setValue(profile["tv_moves"].get(kind, 0))
        self._loading = False
        self.changed.emit()
        self.moved.emit()

    def _ruler_moved(self, value: int) -> None:
        if not self._loading:
            profile = self.settings.profile
            profile["tv_moves"][profile["tv_place"]] = value
            self.changed.emit()
            self.moved.emit()

    def _keep(self, key: str, value) -> None:
        if not self._loading:
            self.settings.data["tv"][key] = value
            self.changed.emit()

    def _search(self) -> None:
        self.state.setText("Aranıyor...")
        self.search_requested.emit()

    def show_found(self, screens: list) -> None:
        self.list.clear()
        for screen in screens:
            item = QListWidgetItem(f"{screen.name}\n{screen.address}")
            item.setData(Qt.UserRole, screen)
            self.list.addItem(item)
        self.list.setVisible(bool(screens))
        self.state.setText("Adresi televizyonda yazanla aynı olanı seç, kodunu yaz" if screens else
                           "Televizyon bulunamadı. Adresini elle yazabilirsin")

    def _picked(self, item, old=None) -> None:
        if item is not None:
            screen = item.data(Qt.UserRole)
            self.address.setText(screen.address)
            self.chosen.emit(screen)
