"""Page for the languages and the look of the subtitles."""
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QFormLayout, QHBoxLayout, QLabel

from .ink import Check, Choice, ColorBox, Decimal, FontBlank, Number, Ruler
from .settings import Settings
from .window_page import Page
from .window_parts import note, part

KEYS = (("F", "Ekranı çevir: ekrandaki bütün yazılar bir kez Türkçe olur. Yeniden basınca kapanır."),
        ("R", "Son sözü iki dilde gösterir. Yeniden basınca bir öncekini gösterir."),
        ("K", "Son konuşmayı deftere kaydeder."),
        ("L", "Altyazı dilini değiştirir."),
        ("M", "Okunan yazıları değiştirir."),
        ("H", "Türkçeyi gizler ve geri getirir."),
        ("T", "Çeviriyi duraklatır ve sürdürür."))


class SubtitlePage(Page):
    def __init__(self, settings: Settings):
        super().__init__(settings)
        self.language = Choice([("İkisi birden", "both"), ("Yalnız Türkçe", "tr"),
                                ("Önce İngilizce", "english_first")])
        self.language.changed.connect(lambda v: self._set("language", v))
        self.language_note = note("")
        self.first_wait = Decimal(minimum=1.0, maximum=5.0, singleStep=0.5, decimals=1,
                                         suffix=" saniye")
        self.first_wait.valueChanged.connect(lambda v: self._set("first_wait", v))
        self.menus = Choice([("Türkçe", "tr"), ("İki dil", "both"), ("İngilizce kalsın", "en")])
        self.menus.changed.connect(lambda v: self._set("menus", v))
        self.scale = Ruler(70, 150)
        self.scale.valueChanged.connect(lambda v: self._set("scale", v / 100))
        self.scale_label = QLabel()
        self.style_choice = Choice([("Bulanık", "soft"), ("Dolu kutu", "box"),
                                    ("Defter kâğıdı", "paper")])
        self.style_choice.changed.connect(lambda v: self._set("style", v))
        self.name_color = ColorBox([("Altın sarısı", "#ffd166"), ("Açık mavi", "#7fd1ff"),
                                    ("Açık yeşil", "#9be36b"), ("Pembe", "#ff9ecb"),
                                    ("Yazıyla aynı", "text")])
        self.text_color = ColorBox([("Otomatik (en okunaklı)", "auto"), ("Beyaz", "#ffffff"),
                                    ("Sarı", "#ffe566")])
        self.background = ColorBox([("Otomatik (oyundan al)", "auto"), ("Siyah", "siyah"),
                                    ("Koyu gri", "koyu gri"), ("Lacivert", "lacivert")])
        for key in ("name_color", "text_color", "background"):
            getattr(self, key).picked.connect(lambda v, k=key: self._set_color(k, v))
        self.opacity = Ruler(0, 100)
        self.opacity.valueChanged.connect(lambda v: self._set("opacity", v / 100))
        self.opacity_label = QLabel()
        self.font_family = FontBlank()
        self.font_family.currentFontChanged.connect(lambda f: self._set("font_family", f.family()))
        self.font_size = Number(minimum=14, maximum=80, suffix=" px")
        self.font_size.valueChanged.connect(lambda v: self._set("font_size", v))
        checks = QHBoxLayout()
        for key, label in (("bold", "Kalın"), ("outline", "Kontur"), ("shadow", "Gölge"),
                           ("auto_fit", "Kutuya sığdır")):
            box = Check(label)
            box.toggled.connect(lambda on, k=key: self._set(k, on))
            setattr(self, key, box)
            checks.addWidget(box)
        checks.addStretch(1)
        form = QFormLayout()
        form.setVerticalSpacing(8)
        form.setHorizontalSpacing(18)
        form.addRow(part("Konuşmalar"))
        form.addRow("Altyazı dili", self.language)
        form.addRow("", self.language_note)
        form.addRow("Bekleme", self.first_wait)
        form.addRow(part("Menüler ve diğer yazılar"))
        form.addRow("Dil", self.menus)
        form.addRow(part("Görünüm"))
        form.addRow("Yazı boyu", self._row(self.scale, self.scale_label))
        form.addRow("Arka plan", self.style_choice)
        form.addRow("Konuşanın adı", self.name_color)
        form.addRow("Yazı rengi", self.text_color)
        form.addRow("Yazı tipi", self.font_family)
        form.addRow("", checks)
        form.addRow(part("Dolu kutu ve eski altyazı modları"))
        form.addRow("Kutu rengi", self.background)
        form.addRow("Kutu doluluğu", self._row(self.opacity, self.opacity_label))
        form.addRow("Yazı boyutu", self.font_size)
        form.addRow(part("Oyundaki tuşlar"))
        for letter, text in KEYS:
            form.addRow(f"Ctrl+Alt+{letter}", note(text))
        self.scroll(form)
        self.reload()

    def show_profile(self, profile: dict) -> None:
        self.language.set_value(profile["language"])
        self.menus.set_value(profile["menus"])
        self.style_choice.set_value(profile["style"])
        self.first_wait.setValue(profile["first_wait"])
        self.scale.setValue(round(profile["scale"] * 100))
        for key in ("name_color", "text_color", "background"):
            getattr(self, key).show_value(profile[key])
        self.opacity.setValue(round(profile["opacity"] * 100))
        self.font_family.setCurrentFont(QFont(profile["font_family"]))
        self.font_size.setValue(profile["font_size"])
        for key in ("auto_fit", "bold", "outline", "shadow"):
            getattr(self, key).setChecked(profile[key])

    def refresh(self) -> None:
        profile = self.settings.profile
        self.first_wait.setEnabled(profile["language"] == "english_first")
        self.language_note.setText({
            "both": "Oyunun İngilizcesi durur, Türkçe yanına gelir.",
            "tr": "İngilizce silinir, yerine Türkçe gelir.",
            "english_first": "Önce İngilizceyi okursun, Türkçe sonra gelir."}[profile["language"]]
            + " Oyunda değiştirmek için Ctrl+Alt+L.")
        self.scale_label.setText(f"%{round(profile['scale'] * 100)}")
        self.opacity_label.setText(f"%{round(profile['opacity'] * 100)}")

    def _set_color(self, key: str, value: str) -> None:
        if value:
            self._set(key, value)
        else:
            self.reload()  # the colour window was closed without a choice
