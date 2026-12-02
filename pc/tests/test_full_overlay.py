import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from altyazitr.full_overlay import FullOverlay, Item
from altyazitr.settings import complete_profile
from altyazitr.window_finder import Rect

PICTURE = Rect(0, 0, 1920, 1080)


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


@pytest.fixture
def overlay(app):
    box = FullOverlay(complete_profile({"game": "Her oyun", "mode": "full"}),
                      hide_from_capture=False)
    box.follow(PICTURE)
    yield box
    box.close()


def item(text, x=200, y=300, w=300, h=40, size=40, color=(90, 40, 20)):
    return Item(text, (x / 1920, y / 1080, w / 1920, h / 1080), color, size / 1080, False)


def color_at(overlay, x, y):
    c = overlay.grab().toImage().pixelColor(x, y)
    return c.red(), c.green(), c.blue(), c.alpha()


def test_overlay_covers_the_whole_game_picture(overlay):
    overlay.show_items([item("Yeni Oyun")])
    assert (overlay.x(), overlay.y(), overlay.width(), overlay.height()) == (0, 0, 1920, 1080)


def test_english_place_is_filled_with_its_own_color(overlay):
    overlay.show_items([item("Ok")])
    assert color_at(overlay, 198, 300) == (90, 40, 20, 255)


def test_the_rest_of_the_game_stays_visible(overlay):
    overlay.show_items([item("Ok")])
    assert color_at(overlay, 1000, 800)[3] == 0


def test_long_turkish_never_spills_over_the_neighbour(overlay):
    rects = overlay.place([item("çok uzun bir menü yazısı buraya sığmaz", 200, 300, 150, 40),
                           item("Komşu", 200, 350, 150, 40)])
    assert not rects[0].rect.intersects(rects[1].rect)


def test_every_box_stays_on_the_screen(overlay):
    for placed in overlay.place([item("uzun yazı " * 8, 1800, 1050, 100, 25)]):
        assert overlay.rect().contains(placed.rect) or \
            PICTURE.width >= placed.rect.right() and PICTURE.height >= placed.rect.bottom()


def test_text_is_never_unreadably_small(overlay):
    placed = overlay.place([item("uzun yazı " * 10, 200, 300, 60, 20, size=20)])[0]
    assert placed.font.pixelSize() >= 12


def test_empty_list_hides_everything(overlay):
    overlay.show_items([item("Ok")])
    overlay.show_items([])
    assert overlay.items == []
    assert color_at(overlay, 198, 300)[3] == 0


def test_clicks_pass_through(overlay):
    assert overlay.windowFlags() & Qt.WindowTransparentForInput


def test_hidden_overlay_draws_nothing(overlay):
    overlay.show_items([item("Ok")])
    overlay.set_hidden(True)
    assert color_at(overlay, 198, 300)[3] == 0
    overlay.set_hidden(False)
    assert color_at(overlay, 198, 300)[3] == 255
