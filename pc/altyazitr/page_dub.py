# SPDX-License-Identifier: AGPL-3.0-only
"""The Dublaj page: the Turkish of the spoken lines read aloud, by Windows' own Turkish voice or by
Google's voice with the player's own key. The same choices as the Dublaj page of the Android phone."""
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFormLayout, QLabel

from . import dub
from .ink import Button, Choice
from .settings import Settings
from .window_page import Page
from .window_parts import note, part

NO_VOICE = ("Bu bilgisayarda Türkçe ses yok. Windows Ayarlar › Zaman ve dil › Konuşma › Ses ekle › "
            "Türkçe'yi kur, sonra Efelingo'yu yeniden aç.")
NOTES = {
    dub.OFF: "Dublaj kapalı. Açınca oyundaki konuşmaların Türkçesi sesli okunur.",
    dub.DEVICE: "Ücretsiz, internetsiz. Windows'un Türkçe sesi okur; biraz robot gibi konuşur.",
    dub.GOOGLE: "Doğal ses. Kendi Gemini anahtarınla çalışır; Google'a yalnız Türkçe yazı gider. "
                "Google cevap vermezse o satırı Windows'un sesi okur.",
}


class DubPage(Page):
    key_requested = Signal()

    def __init__(self, settings: Settings, make_dubber=dub.Dubber, has_voice=dub.has_turkish_voice):
        super().__init__(settings)
        self._make, self._has_voice, self._voice_found = make_dubber, has_voice, None
        self._tester: dub.Dubber | None = None
        self._said: str | None = None
        self.kind = Choice([("Kapalı", dub.OFF), ("Cihazın sesi", dub.DEVICE), ("Google sesi", dub.GOOGLE)])
        self.kind.changed.connect(lambda v: self._choose("dub", v))
        self.kind_note = note("")
        self.key_state, self.key_button = QLabel(), Button("Gemini anahtarını gir...")
        self.key_button.clicked.connect(self.key_requested)
        self.google_says = note("")
        self.speed = Choice([("Normal", "normal"), ("Hızlı", "fast"), ("Çok hızlı", "faster")])
        self.speed.changed.connect(lambda v: self._choose("dub_speed", v))
        self.voices = Choice([("Ayrı sesler", "many"), ("Tek ses", "one")])
        self.voices.changed.connect(lambda v: self._choose("dub_voices", v))
        self.voices_note = note("Altyazıda konuşanın adı yazıyorsa her karakter kendi sesiyle konuşur. "
                                "Cümle hep sonuna kadar okunur; arada gelenler sıraya girer ve biraz hızlı okunur.")
        self.sample = Button("Sesi dene", main=True)
        self.sample.clicked.connect(self.try_voice)
        self.sample_note = note("Oyunun sesini biraz kıs ya da kulaklık tak. Ses bu bilgisayardan çıkar; "
                                "televizyonda oynarken de.")
        self._key_row, self._sample_row = self._row(self.key_state, self.key_button), self._row(self.sample)
        form = self._form = QFormLayout()
        form.setVerticalSpacing(8)
        form.setHorizontalSpacing(18)
        form.addRow(part("Okuyan ses"))
        form.addRow(self.kind)
        form.addRow(self.kind_note)
        form.addRow("Anahtar", self._key_row)
        form.addRow(self.google_says)
        form.addRow("Hız", self.speed)
        form.addRow("Karakterler", self.voices)
        form.addRow(self.voices_note)
        form.addRow(self._sample_row)
        form.addRow(self.sample_note)
        self.scroll(form)
        self.reload()

    def show_profile(self, profile: dict) -> None:
        data = self.settings.data
        self.kind.set_value(data["dub"])
        self.speed.set_value(data["dub_speed"])
        self.voices.set_value(data["dub_voices"])

    def refresh(self) -> None:
        kind = self.settings.data["dub"]
        google, on = kind == dub.GOOGLE, kind != dub.OFF
        self.kind_note.setText(NO_VOICE if kind == dub.DEVICE and not self.voice_found() else NOTES.get(kind, ""))
        self._form.setRowVisible(self._key_row, google)
        self.key_state.setText("Kayıtlı" if self.settings.gemini_key else "Girilmedi")
        self.google_says.setVisible(google and self._said is not None)
        if self._said is not None:
            more = "" if self._said == "works" else ". Bu arada Windows'un sesi okuyor."
            self.google_says.setText(f"Google sesi: {dub.label(self._said)}{more}")
        for row in (self.speed, self.voices, self.voices_note, self._sample_row, self.sample_note):
            self._form.setRowVisible(row, on)
        self.sample.setEnabled(on and not (google and not self.settings.gemini_key))

    def voice_found(self) -> bool:
        if self._voice_found is None:
            self._voice_found = self._has_voice()
        return self._voice_found

    def show_verdict(self, said: str) -> None:
        """What Google's voice answered, from the reading or from Sesi dene."""
        self._said = said
        self.refresh()

    def try_voice(self) -> None:
        if self.settings.data["dub"] == dub.OFF:
            return
        if self._tester is None:
            self._tester = self._make(self.settings.data, heard=self.show_verdict)
        self._tester.say(dub.SAMPLE, None)

    def close_voice(self) -> None:
        if self._tester is not None:
            self._tester.close()
            self._tester = None

    def _choose(self, key: str, value) -> None:
        if self._loading or self.settings.data.get(key) == value:
            return
        self.close_voice()
        self._said = None
        self._set_global(key, value, engine=False)
