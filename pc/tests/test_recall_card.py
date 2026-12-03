"""Ctrl+Alt+R: what was said last, on a torn piece of paper."""
import numpy as np
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from altyazitr.recall_card import LONGEST, SHORTEST, RecallCard, reading_time
from altyazitr.talks import History, Talk
from altyazitr.window_finder import Rect

ONE = Talk("1", "Where is the map?", "Harita nerede?")
TWO = Talk("2", "Thorin: The dragon sleeps under the mountain.", "Thorin: Ejderha dağın altında uyuyor.")
THREE = Talk("3", "We leave at dawn.", "Şafakta yola çıkıyoruz.")


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


@pytest.fixture
def card(app):
    box = RecallCard(hide_from_capture=False)
    box.follow(Rect(0, 0, 1920, 1080))
    yield box
    box.close()


def test_last_talk_in_both_languages(card):
    card.recall([ONE, TWO, THREE])
    assert card.isVisible() and card.talk == THREE
    assert card.about == "Son söz"


def test_again_goes_one_back(card):
    for wanted, about in ((THREE, "Son söz"), (TWO, "1 önceki"), (ONE, "2 önceki")):
        card.recall([ONE, TWO, THREE])
        assert card.talk == wanted and card.about == about


def test_oldest_one_stays(card):
    for _ in range(6):
        card.recall([ONE, TWO])
    assert card.talk == ONE


def test_after_it_is_gone_it_starts_with_the_last_again(card):
    card.recall([ONE, TWO, THREE])
    card.recall([ONE, TWO, THREE])
    card.put_away()
    assert not card.isVisible()
    card.recall([ONE, TWO, THREE])
    assert card.talk == THREE


def test_new_talk_while_it_is_open_does_not_skip_one(card):
    card.recall([ONE, TWO])
    card.recall([ONE, TWO, THREE])          # THREE came in between
    assert card.talk == ONE                 # one further back than TWO


def test_nothing_was_said_yet(card):
    card.recall([])
    assert card.isVisible() and "yok" in card.words and card.talk is None


def test_short_note(card):
    card.say("Ekran çevriliyor")
    assert card.isVisible() and card.words == "Ekran çevriliyor" and card.talk is None


def test_note_does_not_count_as_a_talk(card):
    card.recall([ONE, TWO])
    card.say("Ekran çevriliyor")
    card.recall([ONE, TWO])
    assert card.talk == TWO


def test_clicks_go_to_the_game(card):
    assert card.windowFlags() & Qt.WindowTransparentForInput
    assert card.windowFlags() & Qt.WindowDoesNotAcceptFocus


def test_it_stays_long_enough_to_read():
    assert reading_time("Run!") == SHORTEST
    assert reading_time("x" * 80) > SHORTEST
    assert reading_time("x" * 4000) == LONGEST


def test_it_is_on_the_upper_part_of_the_game(card):
    card.follow(Rect(400, 200, 1680, 920))
    card.recall([TWO])
    middle = card.x() + card.width() / 2
    assert abs(middle - 1040) < 4 and 200 <= card.y() < 200 + 720 * 0.3
    assert card.width() < 1280 * 0.7


def test_long_talk_stays_on_the_picture(card):
    card.follow(Rect(0, 0, 1280, 720))
    long = Talk("4", "The road goes ever on and on. " * 12, "Yol durmadan uzayıp gidiyor. " * 12)
    card.recall([long])
    assert card.height() < 720 * 0.7 and card.y() + card.height() < 720


def test_paper_with_both_texts_is_drawn(card):
    card.recall([TWO])
    card.setWindowOpacity(1)
    image = card.grab().toImage().convertToFormat(QImage.Format_RGBA8888)
    data = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.width(), 4)
    solid = data[data[:, :, 3] > 250][:, :3].astype(int)
    assert len(solid) > 0.6 * image.height() * image.width()
    blue = (solid[:, 2] - solid[:, 0] > 60).sum()         # Turkish: the ballpoint
    red = (solid[:, 0] - solid[:, 2] > 90).sum()          # who says it
    assert blue > 200 and red > 60


def test_history_gives_what_the_card_wants(card):
    history = History()
    history.add("1", ONE.english, ONE.turkish)
    history.add("2", THREE.english, THREE.turkish)
    card.recall(history.all())
    assert card.talk.english == THREE.english
