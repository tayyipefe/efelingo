import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from altyazitr.overlay import Spot, SubtitleOverlay
from altyazitr.settings import complete_profile
from altyazitr.window_finder import Rect

PICTURE = Rect(0, 0, 1920, 1080)
SPOT = Spot((0.2, 0.8, 0.5, 0.04), (90, 40, 20))  # English at x 384-1344, y 864-907
ENGLISH = (384, 864, 960, 43)


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


@pytest.fixture
def make(app):
    made = []

    def build(**profile):
        box = SubtitleOverlay(complete_profile({"game": "T", **profile}), hide_from_capture=False)
        box.follow(PICTURE)
        made.append(box)
        return box
    yield build
    for box in made:
        box.close()


def pixel(box, x, y):
    return box.grab().toImage().pixelColor(x, y)


def test_above_mode_leaves_the_english_visible(make):
    box = make(mode="above")
    box.show_text("Merhaba dostum.", False, SPOT)
    assert box.y() + box.height() <= ENGLISH[1]


def test_cover_mode_hides_the_whole_english_line(make):
    box = make(mode="cover")
    box.show_text("Kısa.", False, SPOT)
    assert box.x() < ENGLISH[0] and box.y() < ENGLISH[1]
    assert box.x() + box.width() > ENGLISH[0] + ENGLISH[2]
    assert box.y() + box.height() > ENGLISH[1] + ENGLISH[3]


def test_cover_mode_is_solid_even_when_opacity_is_low(make):
    box = make(mode="cover", opacity=0.1, background="lacivert")
    box.show_text("Kısa.", False, SPOT)
    corner = pixel(box, 1, 1)
    assert (corner.red(), corner.green(), corner.blue(), corner.alpha()) == (16, 28, 72, 255)


def test_automatic_background_uses_the_sampled_color(make):
    box = make(mode="cover", background="auto")
    box.show_text("Kısa.", False, SPOT)
    corner = pixel(box, 1, 1)
    assert (corner.red(), corner.green(), corner.blue()) == (90, 40, 20)


@pytest.mark.parametrize("opacity, alpha", [(0.0, 0), (0.5, 127), (1.0, 255)])
def test_opacity_changes_the_background_only(make, opacity, alpha):
    box = make(mode="above", opacity=opacity, background="siyah")
    box.show_text("Merhaba", False, SPOT)
    assert abs(pixel(box, box.width() // 2, 2).alpha() - alpha) <= 2
    image = box.grab().toImage()
    assert any(image.pixelColor(x, y).lightness() > 200
               for x in range(image.width()) for y in range(0, image.height(), 2))


def test_long_text_stays_inside_the_picture(make):
    box = make(mode="cover")
    box.show_text("uzun bir cümle " * 30, False, SPOT)
    assert box.x() >= 0 and box.x() + box.width() <= 1920
    assert box.y() + box.height() <= 1080


def test_box_moves_with_the_game_window(make):
    box = make()
    box.show_text("Merhaba dostum.", False, SPOT)
    before = box.x()
    box.follow(Rect(300, 0, 2220, 1080))
    assert box.x() - before == 300


def test_text_shrinks_with_a_smaller_window(make):
    box = make()
    box.show_text("Merhaba dostum.", False, SPOT)
    before = box.height()
    box.follow(Rect(0, 0, 960, 540))
    assert box.height() < before


def test_new_look_is_applied_at_once(make):
    box = make(font_size=30)
    box.show_text("Merhaba dostum.", False, SPOT)
    before = box.height()
    box.apply(complete_profile({"game": "T", "font_size": 60}))
    assert box.height() > before


def test_dragging_in_edit_mode_reports_the_new_offset(make):
    box = make()
    box.show_text("Merhaba dostum.", False, SPOT)
    saved = []
    box.offset_saved.connect(lambda x, y: saved.append((round(x, 3), round(y, 3))))
    box.set_edit_mode(True)
    QTest.mousePress(box, Qt.LeftButton, pos=QPoint(10, 10))
    QTest.mouseMove(box, QPoint(10 + 192, 10 - 108))
    QTest.mouseRelease(box, Qt.LeftButton, pos=QPoint(10, 10))
    QTest.keyClick(box, Qt.Key_Return)
    assert saved == [(0.1, -0.1)]
    assert box.editing is False


def test_box_lets_clicks_through_outside_edit_mode(make):
    box = make()
    assert box.windowFlags() & Qt.WindowTransparentForInput
    box.set_edit_mode(True)
    assert not box.windowFlags() & Qt.WindowTransparentForInput
    box.set_edit_mode(False)
    assert box.windowFlags() & Qt.WindowTransparentForInput


def test_offline_label_does_not_touch_the_text_in_cover_mode(make):
    box = make(mode="cover")
    box.show_text("Bir şey veya birisi onları buraya kadar yaklaştırdı galiba dostum.", False,
                  Spot((0.2, 0.8, 0.1, 0.04)))
    online = box.width()
    box.show_text("Bir şey veya birisi onları buraya kadar yaklaştırdı galiba dostum.", True,
                  Spot((0.2, 0.8, 0.1, 0.04)))
    assert box.width() - online >= 80
