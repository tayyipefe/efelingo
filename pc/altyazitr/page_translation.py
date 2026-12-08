"""Page for the translator, the key, names and hidden texts."""
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFormLayout, QLabel, QPlainTextEdit

from . import slips
from .cache import TranslationCache
from .ink import Blank, Button, Check, Choice, Lines
from .settings import Settings
from .window_page import Page
from .window_parts import note, part


def _lines(field: QPlainTextEdit) -> list[str]:
    return [x.strip() for x in field.toPlainText().splitlines() if x.strip()]


class TranslationPage(Page):
    key_requested = Signal()

    def __init__(self, settings: Settings, memory: TranslationCache | None = None):
        super().__init__(settings)
        self._memory = memory
        self.memory, self.forget = note(""), Button("Hafızayı sil")
        self.forget.clicked.connect(self.forget_all)
        self.engine = Choice([("Gemini, bitince Qwen", "gemini"), ("Yalnız Qwen", "local"),
                              ("Yalnız Argos", "offline")])
        self.engine.changed.connect(lambda v: self._set_global("engine", v))
        self.pictures = Check("Yazıları Gemini resimden okusun")
        self.pictures.toggled.connect(lambda on: self._set_global("read_pictures", on))
        self.key_state, self.key_button = QLabel(), Button("Gemini anahtarını gir...")
        self.key_button.clicked.connect(self.key_requested)
        self.private = Lines(placeholderText="Her satıra bir yazı: PS hesabının adı")
        self.private.textChanged.connect(
            lambda: self._set_global("private", _lines(self.private)))
        self.tone = Blank()
        self.tone.addItems(["doğal ve samimi", "resmi"])
        self.tone.currentTextChanged.connect(lambda v: self._set("tone", v, engine=True))
        self.names = Lines(placeholderText="Her satıra bir ad: Gandalf")
        self.names.textChanged.connect(lambda: self._set("names", _lines(self.names), engine=True))
        for field in (self.private, self.names):
            field.setFixedHeight(84)
        form = QFormLayout()
        form.setVerticalSpacing(8)
        form.setHorizontalSpacing(18)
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
        if memory is not None:
            form.addRow(part("Hafıza"))
            form.addRow(self.memory)
            form.addRow(self._row(self.forget))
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
        self.show_memory()

    # Hafıza: what was translated once comes at once the next time -----------------------------
    def show_memory(self) -> None:
        if self._memory is None:
            self.memory.hide()
            self.forget.hide()
            return
        count = self._memory.count()
        self.memory.setText("Hafıza boş. Çevrilen her yazı bu bilgisayarda saklanır, bir daha anında gelir."
                            if count == 0 else
                            f"Hafızada {count} çeviri var. Hepsi bu bilgisayarda; aynısı bir daha anında gelir.")
        self.forget.setVisible(count > 0)

    def forget_all(self) -> None:
        if self._memory is not None and slips.ask_yes(
                self, "Hafızadaki bütün çeviriler silinsin mi? Öğren defteri ve oyun paketleri kalır. "
                      "Geri alınamaz."):
            self._memory.clear()
            self.show_memory()
