"""Short everyday lines are ready before any game says them."""
import pytest

from altyazitr.cache import TranslationCache
from altyazitr.packs import GamePack
from altyazitr.phrases import PHRASES, common_phrase
from altyazitr.translation import TranslationService


@pytest.mark.parametrize("text, turkish", [
    ("Copy that.", "Anlaşıldı."), ("Behind you!", "Arkanda!"), ("What took you so long?", "Neden bu kadar geç kaldın?"),
    ("Hold on!", "Dayan!"), ("Hold on.", "Dur biraz."), ("I've got your back.", "Arkandayım."),
    ("Are you ok ay?", "İyi misin?"), ("What do you mean", "Ne demek istiyorsun?"),
    ("Let's not waste any tirne.", "Vakit kaybetmeyelim."), ("Whoa...", "Vay."), ("I’m on it.", "Hallediyorum.")])
def test_everyday_lines_are_known(text, turkish):
    assert common_phrase(text) == turkish


@pytest.mark.parametrize("text", ["CLEAR", "FIRE", "Clear", "Fire", "Right", "Go", "Run", "", "Find the old tower.",
                                  "I trust the Empire.", "Are you sure you want to quit the game?", "Where is the map room?"])
def test_menu_words_and_other_lines_are_left_alone(text):
    assert common_phrase(text) is None


def test_sign_at_the_end_follows_the_english():
    assert common_phrase("Copy that!") == "Anlaşıldı!"
    assert common_phrase("Is it safe.") == "Güvenli mi?"  # a question stays a question


def test_there_are_hundreds_of_them():
    assert len(PHRASES) > 500


@pytest.fixture
def service(tmp_path):
    cache = TranslationCache(tmp_path / "c.db")
    yield TranslationService(None, None, cache, pack=GamePack({"game": "x", "lines": [
        ("Behind you!", "Arkana bak!"), ("Hold [*] to block most enemy attacks", "Saldırıları engellemek için [*] basılı tut"),
        ("Press [*] and [*] to pull enemies closer", "Düşmanları çekmek için [*] ve [*] düğmelerine bas")]}))
    cache.close()


def test_game_pack_comes_first(service):
    assert service.known("Behind you!") == "Arkana bak!"


@pytest.mark.parametrize("text, turkish", [
    ("BODE - Copy that.", "BODE: Anlaşıldı."), ("CAL: Behind you!", "CAL: Arkana bak!"),
    ("CSF CAPTAIN - Let's go!", "CSF CAPTAIN: Gidelim!")])
def test_speaker_is_kept(service, text, turkish):
    assert service.known(text) == turkish


def test_named_buttons_are_put_into_a_known_line(service):
    assert service.known("Hold [L2] to block most enemy attacks") == "Saldırıları engellemek için [L2] basılı tut"
    assert service.known("Press [L1] and [R2] to pull enemies closer") == \
        "Düşmanları çekmek için [L1] ve [R2] düğmelerine bas"


def test_known_line_is_used_even_when_the_button_was_not_read(service):
    assert service.known("Hold to block most enemy attacks") == "Saldırıları engellemek için [*] basılı tut"
