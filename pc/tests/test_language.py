import pytest

from altyazitr.language import looks_turkish


@pytest.mark.parametrize("text", [
    "Topu Sakla", "Yeni video klip", "Resmi haberler", "Oyunlarınızdan 4 hikaye",
    "Uzaktan Oynama baölandl.", "Yakin zamanda olusturul...", "Kontrol cihazı bağlandı.",
])
def test_turkish_screen_text_is_recognised(text):
    assert looks_turkish(text) is True


@pytest.mark.parametrize("text", [
    "Elrond: Strange, for Orcs to come so close to our borders.",
    "Thorin: Our business is no concern of Elves.", "Gandalf: Ah!", "Run!", "Hide the ball",
    "Elrond: Gandalf!", "Show him the map!", "Press any button", "New video clip",
    "Elrond: Strange, Vora Orecs f.o corne 50 close to our borderas.",
])
def test_english_subtitles_are_kept(text):
    assert looks_turkish(text) is False
