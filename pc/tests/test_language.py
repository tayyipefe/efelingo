import pytest

from altyazitr.language import looks_turkish, repair_words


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


@pytest.mark.parametrize("read, meant", [
    ("so corne close", "so come close"),
    ("SorneChing, or sorneone", "Something, or someone"),
    ("has drawn thern near.", "has drawn them near."),
    ("The corner of the barn.", "The corner of the barn."),
    ("Thorin, show him.", "Thorin, show him."),
    ("Erebor awaits.", "Erebor awaits."),
])
def test_misread_letters_are_repaired_only_in_unknown_words(read, meant):
    assert repair_words(read) == meant
