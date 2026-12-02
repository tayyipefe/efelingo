import pytest
from PySide6.QtWidgets import QApplication

from altyazitr.overlay import SubtitleOverlay
from altyazitr.window_finder import Rect


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


@pytest.fixture
def overlay(app):
    box = SubtitleOverlay(30, 0.8, 14, hide_from_capture=False)
    box.follow(Rect(0, 0, 1920, 1080))
    yield box
    box.close()


def test_box_sits_above_the_english_line(overlay):
    overlay.show_text("Merhaba dostum.", False, (0.5, 0.8))
    bottom = overlay.y() + overlay.height()
    assert bottom <= 0.8 * 1080 - 10


def test_long_text_stays_inside_the_picture(overlay):
    overlay.show_text("uzun bir cümle " * 30, False, (0.1, 0.8))
    assert overlay.x() >= 0 and overlay.x() + overlay.width() <= 1920


def test_box_moves_with_the_game_window(overlay):
    overlay.show_text("Merhaba dostum.", False, (0.5, 0.8))
    before = overlay.x()
    overlay.follow(Rect(300, 0, 2220, 1080))
    assert overlay.x() - before == 300


def test_text_shrinks_with_a_smaller_window(overlay):
    overlay.show_text("Merhaba dostum.", False, (0.5, 0.8))
    before = overlay.height()
    overlay.follow(Rect(0, 0, 960, 540))
    assert overlay.height() < before
