"""Speaker names in their own colour and button pictures inside the Turkish text; no overlaps."""
import numpy as np
import pytest
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from altyazitr.captions import Answer, CaptionTracker
from altyazitr.full_overlay import FullOverlay, Item
from altyazitr.rich_text import plain_lines, rich_lines
from altyazitr.settings import complete_profile
from altyazitr.soft_patch import soft_patch
from altyazitr.window_finder import Rect

PICTURE = Rect(0, 0, 1920, 1080)
SCREEN = np.full((1080, 1920, 3), (40, 30, 20), np.uint8)


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


@pytest.fixture
def overlay(app):
    box = FullOverlay(complete_profile({"game": "Her oyun", "mode": "full"}), hide_from_capture=False)
    box.follow(PICTURE)
    yield box
    box.close()


def item(text, box=(400, 900, 1100, 60), line=26, icons=(), age=1.0):
    size = (1920, 1080, 1920, 1080)
    patch, where = soft_patch(SCREEN, box, line)
    return Item(text, tuple(v / s for v, s in zip(box, size)), (0, 0, 0), line / 1080, False, "center",
                patch, tuple(v / s for v, s in zip(where, size)), 1, icons=tuple(icons), age=age)


def colours(overlay, placed):
    image = overlay.grab(placed.rect).toImage()
    found = {}
    for y in range(image.height()):
        for x in range(0, image.width()):
            c = image.pixelColor(x, y)
            found[(c.red() // 32, c.green() // 32, c.blue() // 32)] = found.get(
                (c.red() // 32, c.green() // 32, c.blue() // 32), 0) + 1
    return found


GOLD = (0xff // 32, 0xd1 // 32, 0x66 // 32)
WHITE = (7, 7, 7)


def test_speaker_is_drawn_in_gold_and_the_rest_in_white(overlay):
    overlay.show_items([item("Bode: İşimin bir parçası, Kestis.")])
    found = colours(overlay, overlay._placed[0])
    assert found.get(GOLD, 0) > 60 and found.get(WHITE, 0) > 200


def test_text_without_a_speaker_has_no_gold(overlay):
    overlay.show_items([item("İşimin bir parçası, Kestis.")])
    assert colours(overlay, overlay._placed[0]).get(GOLD, 0) == 0


def test_name_colour_can_be_changed_or_turned_off(overlay):
    overlay.apply(complete_profile({"game": "x", "mode": "full", "name_color": "text"}))
    overlay.show_items([item("Bode: İşimin bir parçası, Kestis.")])
    assert colours(overlay, overlay._placed[0]).get(GOLD, 0) == 0


def test_button_picture_is_drawn_inside_the_text(overlay):
    icon = np.zeros((40, 40, 4), np.uint8)
    icon[:] = (0, 0, 255, 255)  # BGRA: pure red
    overlay.show_items([item("Havadayken [*] düğmesine bas", icons=[icon])])
    found = colours(overlay, overlay._placed[0])
    assert found.get((7, 0, 0), 0) > 200


def test_button_without_a_picture_is_a_small_badge_with_its_name(overlay):
    with_badge = overlay.place([item("Nişan almak için [L2] düğmesini basılı tut")])[0]
    assert any("[L2]" in x for x in with_badge.lines)
    overlay.show_items([item("[L2]")])
    assert colours(overlay, overlay._placed[0]).get(WHITE, 0) > 20


def test_unknown_button_without_a_picture_is_left_out(overlay):
    placed = overlay.place([item("Zıplamak için [*] düğmesine bas")])[0]
    assert plain_lines(placed.rich) == ["Zıplamak için düğmesine bas"]


def test_pictures_belong_to_marks_in_their_order(app):
    font = QFont("Segoe UI")
    font.setPixelSize(26)
    lines = rich_lines("[*] veya [L2] ya da [*]", font, 2000, 3)
    icons = [p.icon for word in lines[0] for p in word if p.kind == "icon"]
    assert icons == [0, 1, 2]


def test_named_buttons_use_the_pictures_when_the_count_fits(app):
    font = QFont("Segoe UI")
    font.setPixelSize(26)
    lines = rich_lines("[△] basılı tut, [R2] bas", font, 2000, 2)
    assert [p.icon for word in lines[0] for p in word if p.kind == "icon"] == [0, 1]
    lines = rich_lines("[△] basılı tut, [R2] bas", font, 2000, 1)
    assert [p.icon for word in lines[0] for p in word if p.kind == "icon"] == [None, None]


def test_long_text_wraps_inside_the_width(app):
    font = QFont("Segoe UI")
    font.setPixelSize(26)
    lines = rich_lines("Bode: " + "uzun bir cümle [*] " * 12, font, 600, 12)
    assert len(lines) > 2
    assert "".join(plain_lines(lines)).count("uzun") == 12


# no overlaps -----------------------------------------------------------------
def test_newer_text_wins_when_two_would_overlap(overlay):
    placed = overlay.place([item("Eski yazı burada duruyor", age=1.0),
                            item("Yeni yazı geldi", box=(420, 910, 1000, 30), age=2.0)])
    assert [p.item.text for p in placed] == ["Yeni yazı geldi"]


def test_texts_at_different_places_both_stay(overlay):
    placed = overlay.place([item("Üstteki", box=(400, 200, 500, 30)), item("Alttaki", box=(400, 900, 500, 30))])
    assert len(placed) == 2


def test_menu_items_close_to_each_other_all_stay(overlay):
    rows = [item(f"Seçenek {i}", box=(400, 300 + 44 * i, 260, 26), line=26, age=i) for i in range(6)]
    assert len(overlay.place(rows)) == 6


def test_old_translation_leaves_soon_after_a_new_text_came(app):
    from test_captions import ONE, THREE, TOP, Film
    film = Film()
    film.reply(film.show((ONE, TOP), times=2).ask(), "Bu uzun cümlenin okunması normalde dört saniye sürer, uzun")
    assert film.texts()
    film.show((THREE, TOP), times=3)
    assert film.texts()                # a moment to finish reading
    film.show((THREE, TOP), times=4)
    assert film.texts() == []          # then the English is free to be read


def test_lines_under_a_shown_text_are_known(app):
    from test_captions import ONE, THREE, TOP, Film
    film = Film()
    film.reply(film.show((ONE, TOP), times=2).ask(), "BİR")
    film.texts()
    film.show((THREE, TOP), times=2)
    boxes = film.tracker.lines_at((100, TOP, 800, 34))
    assert boxes and boxes[0][1] == pytest.approx(TOP, abs=4)
    assert CaptionTracker().lines_at((0, 0, 10, 10)) == []
    assert Answer("a", False, 0.0).text == "a"


@pytest.mark.parametrize("text", ["SKILL LEARNED: HAMLELİ VURUŞ", "Oynama süresi: 2:4", "YENİ: HARİTA"])
def test_labels_are_not_speakers(app, text):
    font = QFont("Segoe UI")
    font.setPixelSize(20)
    assert all(p.kind == "text" for line in rich_lines(text, font, 2000) for word in line for p in word)


def test_speaker_with_a_dash_is_coloured_too(app):
    font = QFont("Segoe UI")
    font.setPixelSize(20)
    pieces = [p for line in rich_lines("CAL KESTIS - Sağ ol.", font, 2000) for word in line for p in word]
    assert [p.text for p in pieces if p.kind == "name"] == ["CAL", "KESTIS:"]
