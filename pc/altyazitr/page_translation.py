"""Page for the translator, the key, names and hidden texts."""
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QLabel, QPlainTextEdit,
                               QPushButton)

from .settings import Settings
from .window_page import Page
from .window_parts import Choice, note, part


def _lines(field: QPlainTextEdit) -> list[str]:
    return [x.strip() for x in field.toPlainText().splitlines() if x.strip()]


class TranslationPage(Page):
    key_requested = Signal()

    def __init__(self, settings: Settings):
        super().__init__(settings)
        self.engine = Choice([("Gemini, bitince Qwen", "gemini"), ("Yalnız Qwen", "local"),
                              ("Yalnız Argos", "offline")])
        self.engine.changed.connect(lambda v: self._set_global("engine", v))
        self.pictures = QCheckBox("Yazıları Gemini resimden okusun")
        self.pictures.toggled.connect(lambda on: self._set_global("read_pictures", on))
        self.key_state, self.key_button = QLabel(), QPushButton("Gemini anahtarını gir...")
        self.key_button.clicked.connect(self.key_requested)
        self.private = QPlainTextEdit(placeholderText="Her satıra bir yazı: PS hesabının adı")
        self.private.textChanged.connect(
            lambda: self._set_global("private", _lines(self.private)))
        self.tone = QComboBox()
        self.tone.addItems(["doğal ve samimi", "resmi"])
        self.tone.currentTextChanged.connect(lambda v: self._set("tone", v, engine=True))
        self.names = QPlainTextEdit(placeholderText="Her satıra bir ad: Gandalf")
        self.names.textChanged.connect(lambda: self._set("names", _lines(self.names), engine=True))
        for field in (self.private, self.names):
            field.setFixedHeight(84)
        form = QFormLayout()
        form.setVerticalSpacing(10)
        form.addRow(part("Çeviren"))
        form.addRow(self.engine)
        form.addRow(note("Gemini internetten çevirir ve daha doğaldır; günde 500 ücretsiz soru "
                         "hakkı vardır. Qwen bu bilgisayarda çalışır, sınırsızdır. Argos en basit "
                         "olandır."))
        form.addRow("Okuma", self.pictures)
        form.addRow(note("Açıkken süslü yazılar daha doğru okunur. Google'a yalnız yazının küçük "
                         "resmi gider; ücretsiz Gemini'de Google gönderileni ürünlerini "
                         "geliştirmek için kullanabilir."))
        form.addRow("Anahtar", self._row(self.key_state, self.key_button))
        form.addRow(part("Google'a gönderilmeyecek yazılar (bütün oyunlarda)"))
        form.addRow(self.private)
        form.addRow(note("Ekranda bu yazılardan biri okunursa o satır gönderilmez ve çevrilmez. "
                         "Yazı çok bozuk okunursa gözden kaçabilir."))
        form.addRow(part("Bu oyunda"))
        form.addRow("Konuşma tonu", self.tone)
        form.addRow("Çevrilmeyecek adlar", self.names)
        self.scroll(form)
        self.reload()

    def show_profile(self, profile: dict) -> None:
        data = self.settings.data
        self.engine.set_value(data["engine"])
        self.pictures.setChecked(data["read_pictures"])
        self.tone.setCurrentText(profile["tone"])
        if _lines(self.names) != profile["names"]:
            self.names.setPlainText("\n".join(profile["names"]))
        if _lines(self.private) != data["private"]:
            self.private.setPlainText("\n".join(data["private"]))

    def refresh(self) -> None:
        self.pictures.setEnabled(self.settings.data["engine"] != "offline")
        self.key_state.setText("Kayıtlı" if self.settings.gemini_key else "Girilmedi")
