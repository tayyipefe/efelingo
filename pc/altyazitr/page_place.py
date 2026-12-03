"""Page for where the Turkish stands and which part of the picture is read."""
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFormLayout, QLabel

from .ink import Blank, Button, Choice, Number
from .settings import PRESET_REGIONS, Settings
from .window_page import Page
from .window_parts import note, part

WHOLE = [0.0, 0.0, 1.0, 1.0]


class PlacePage(Page):
    place_requested = Signal()   # drag the Turkish over the game
    area_requested = Signal()
    move_requested = Signal()
    sample_requested = Signal()

    def __init__(self, settings: Settings):
        super().__init__(settings)
        self.place_choice = Choice([("İngilizcenin üstünde", "up"), ("Altında", "down"),
                                    ("Benim seçtiğim yer", "own")])
        self.place_choice.changed.connect(lambda v: self._set("place", v))
        self.drag = Button("Oyunun üstünde sürükle", main=True)
        self.drag.clicked.connect(self.place_requested)
        self.mode = Blank()
        self.mode.addItem("Bütün yazılar (önerilen)", "full")
        self.mode.addItem("Yalnız altyazı alanı, Türkçe üstte", "above")
        self.mode.addItem("Yalnız altyazı alanı, İngilizcenin üstüne", "cover")
        self.mode.currentIndexChanged.connect(lambda: self._set("mode", self.mode.currentData()))
        self.preset, self.use_preset = Blank(), Button("Kullan")
        self.preset.addItems(PRESET_REGIONS)
        self.use_preset.clicked.connect(
            lambda: self.set_region(PRESET_REGIONS[self.preset.currentText()]))
        self.whole, self.draw_area = Button("Bütün ekran"), Button("Alanı fareyle çiz")
        self.whole.clicked.connect(lambda: self.set_region(WHOLE))
        self.draw_area.clicked.connect(self.area_requested)
        self.region_label = QLabel()
        self.gap = Number(minimum=0, maximum=120, suffix=" px")
        self.gap.valueChanged.connect(lambda v: self._set("gap", v))
        self.edit_position = Button("Kutuyu sürükle (Enter)")
        self.edit_position.clicked.connect(self.move_requested)
        self.reset_offset = Button("Otomatiğe döndür")
        self.reset_offset.clicked.connect(lambda: self._set("offset", [0.0, 0.0]))
        self.sample = Button("Örnek göster")
        self.sample.clicked.connect(self.sample_requested)
        form = QFormLayout()
        form.setVerticalSpacing(8)
        form.setHorizontalSpacing(18)
        form.addRow(part("Türkçe nerede dursun"))
        form.addRow(self.place_choice)
        form.addRow(self._row(self.drag))
        form.addRow(note("Üstte yer yoksa program alta geçer, altta yer yoksa üste. "
                         "Yalnız Türkçe seçiliyse Türkçe hep İngilizcenin yerinde durur."))
        form.addRow(part("Ekranın neresi okunsun"))
        form.addRow("Okunan yazılar", self.mode)
        form.addRow("Seçili alan", self.region_label)
        form.addRow("", self._row(self.whole, self.draw_area))
        form.addRow("Hazır alanlar", self._row(self.preset, self.use_preset))
        form.addRow(part("Yalnız altyazı alanı seçiliyse"))
        form.addRow("Boşluk", self.gap)
        form.addRow("Kutunun yeri", self._row(self.edit_position, self.reset_offset))
        form.addRow("", self._row(self.sample))
        self.scroll(form)
        self.reload()

    def show_profile(self, profile: dict) -> None:
        self.place_choice.set_value(profile["place"])
        self.mode.setCurrentIndex(self.mode.findData(profile["mode"]))
        self.gap.setValue(profile["gap"])

    def refresh(self) -> None:
        left, top, right, bottom = (round(v * 100) for v in self.settings.profile["region"])
        self.region_label.setText("Bütün ekran" if (left, top, right, bottom) == (0, 0, 100, 100)
                                  else f"Soldan %{left}-{right}, yukarıdan %{top}-{bottom}")
        area = self.settings.profile["mode"] != "full"
        for widget in (self.gap, self.edit_position, self.reset_offset, self.sample):
            widget.setEnabled(area)
        self.reset_offset.setEnabled(area)

    def set_region(self, region: list[float]) -> None:
        self._set("region", list(region))

    def set_offset(self, x: float, y: float) -> None:
        self._set("offset", [round(x, 4), round(y, 4)])

    def set_own_place(self, x: float, y: float) -> None:
        self.settings.profile["own_place"] = [round(x, 4), round(y, 4)]
        self._set("place", "own")
        self.reload()
