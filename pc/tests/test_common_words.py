import pytest

from altyazitr.common_words import common_translation


@pytest.mark.parametrize("text, turkish", [("Back", "Geri"), ("back", "Geri"), ("NEW GAME", "YENİ OYUN"),
                                           ("Loading...", "Yükleniyor"), ("OK", "Tamam"),
                                           ("Main  Menu", "Ana menü"), ("SKIP", "GEÇ"),
                                           ("PAUSED", "DURAKLATILDI")])
def test_known_game_words(text, turkish):
    assert common_translation(text) == turkish


@pytest.mark.parametrize("text", ["", "Come back here", "Gandalf", "Selec", "New Game+"])
def test_other_texts_are_left_to_the_engines(text):
    assert common_translation(text) is None
