"""Soft style: the English is wiped out of the game's own picture and the Turkish stands still on it."""
import cv2
import numpy as np
import pytest
from PySide6.QtCore import QRect
from PySide6.QtWidgets import QApplication

from altyazitr.full_overlay import FullOverlay, Item
from altyazitr.placement import Slots
from altyazitr.settings import complete_profile
from altyazitr.soft_patch import soft_patch
from altyazitr.window_finder import Rect


def screen(text="I could not help overhearing", at=(300, 800), color=(255, 255, 255), base=(60, 90, 40)):
    picture = np.full((1080, 1920, 3), base, np.uint8)
    cv2.putText(picture, text, at, cv2.FONT_HERSHEY_DUPLEX, 1.0, color, 2, cv2.LINE_AA)
    return picture


BOX = (296, 770, 560, 40)


def test_letters_disappear_and_the_background_stays():
    patch, (x, y, w, h) = soft_patch(screen(), BOX, 30)
    inner = patch[12:-12, 12:-12, :3].reshape(-1, 3).astype(int)
    assert np.abs(inner - (60, 90, 40)).max() <= 14
    assert x < 296 and y < 770 and x + w > 856 and y + h > 810


def test_dark_letters_on_a_light_page_disappear_too():
    patch, _ = soft_patch(screen(color=(20, 20, 20), base=(220, 225, 230)), BOX, 30)
    assert patch[12:-12, 12:-12, :3].min() > 170


def test_patch_is_solid_over_the_text_and_fades_at_its_edges():
    patch, (x, y, w, h) = soft_patch(screen(), BOX, 30)
    assert patch.shape == (h, w, 4)
    alpha = patch[:, :, 3]
    inside = alpha[770 - y:810 - y, 296 - x:856 - x]
    assert inside.min() == 255
    assert alpha[0].max() < 60 and alpha[:, 0].max() < 60


def test_background_keeps_its_own_colours_from_left_to_right():
    picture = screen()
    picture[:, 600:] = (20, 20, 160)
    cv2.putText(picture, "I could not help overhearing", (300, 800), cv2.FONT_HERSHEY_DUPLEX, 1.0,
                (255, 255, 255), 2, cv2.LINE_AA)
    patch, (x, y, w, h) = soft_patch(picture, BOX, 30)
    middle = patch[h // 2]
    assert middle[350 - x][1] > 70 and middle[800 - x][2] > 120


def test_patch_at_the_picture_edge():
    patch, (x, y, w, h) = soft_patch(screen(at=(2, 24)), (-4, -6, 500, 40), 30)
    assert x == 0 and y == 0 and patch.shape[:2] == (h, w)
    assert patch[5, 200, 3] == 255  # no fade at the edge of the picture itself


# places that stand still -----------------------------------------------------
def test_same_place_keeps_its_box_while_the_lines_roll():
    slots, first = Slots(), None
    for i in range(20):
        box, _ = slots.place((334, 799 - i * 0.8, 1242, 57), 23, 0.25 * i)
        first = first or box
        assert box == first


def test_one_line_left_of_two_does_not_move_the_text():
    slots = Slots()
    both, _ = slots.place((334, 799, 1242, 57), 23, 0.0)
    assert slots.place((334, 832, 1242, 23), 23, 0.3)[0] == both
    assert slots.place((334, 805, 1100, 57), 23, 0.6)[0] == both


def test_longer_text_makes_the_place_larger_but_not_smaller_again():
    slots = Slots()
    slots.place((400, 800, 500, 25), 23, 0.0)
    wide, _ = slots.place((334, 800, 1242, 57), 23, 0.3)
    assert wide[2] >= 1242
    assert slots.place((400, 800, 500, 25), 23, 0.6)[0] == wide


def test_place_is_forgotten_after_a_pause():
    slots = Slots()
    slots.place((334, 799, 1242, 57), 23, 0.0)
    assert slots.place((500, 805, 300, 25), 23, 5.0)[0] == (500, 805, 300, 25)


def test_different_places_do_not_mix():
    slots = Slots()
    slots.place((100, 100, 300, 30), 25, 0.0)
    assert slots.place((100, 700, 300, 30), 25, 0.1)[0] == (100, 700, 300, 30)


def test_text_that_really_moves_takes_its_place_along():
    slots = Slots()
    slots.place((500, 100, 300, 30), 25, 0.0)
    box = None
    for i in range(12):
        box, _ = slots.place((500, 100 + 30 * i, 300, 30), 25, 0.25 * i)
    assert abs(box[1] - 430) <= 40 and box[3] < 120


def test_two_left_aligned_lines_are_written_from_the_left():
    slots = Slots()
    lines = [(334, 799, 1242, 23), (334, 832, 1100, 23)]
    assert slots.place((334, 799, 1242, 57), 23, 0.0, lines)[1] == "left"


def test_centered_lines_and_short_texts_are_centered():
    slots = Slots()
    lines = [(400, 799, 1120, 23), (600, 832, 720, 23)]
    assert slots.place((400, 799, 1120, 57), 23, 0.0, lines)[1] == "center"
    assert slots.place((100, 100, 120, 30), 25, 0.0, [(100, 100, 120, 30)])[1] == "center"


# drawing ---------------------------------------------------------------------
PICTURE = Rect(0, 0, 1920, 1080)


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


@pytest.fixture
def overlay(app):
    box = FullOverlay(complete_profile({"game": "Her oyun", "mode": "full"}), hide_from_capture=False)
    box.follow(PICTURE)
    yield box
    box.close()


def soft_item(text, box=(334, 799, 1242, 57), line=23, align="left", picture=None, number=1):
    patch, where = soft_patch(screen("x") if picture is None else picture, box, line)
    return Item(text, tuple(v / s for v, s in zip(box, (1920, 1080, 1920, 1080))), (0, 0, 0),
                line / 1080, False, align, patch,
                tuple(v / s for v, s in zip(where, (1920, 1080, 1920, 1080))), number)


def pixel(overlay, x, y):
    c = overlay.grab().toImage().pixelColor(x, y)
    return c.red(), c.green(), c.blue(), c.alpha()


def test_soft_style_is_the_default():
    assert complete_profile({"game": "x"})["style"] == "soft"


def test_patch_is_drawn_instead_of_a_dark_box(overlay):
    overlay.show_items([soft_item("Kısa")])
    red, green, blue, alpha = pixel(overlay, 1500, 830)
    assert alpha == 255 and abs(red - 40) < 20 and abs(green - 90) < 20 and abs(blue - 60) < 20
    assert pixel(overlay, 1000, 300)[3] == 0


def test_box_style_can_still_be_chosen(overlay):
    overlay.apply(complete_profile({"game": "Her oyun", "mode": "full", "style": "box"}))
    overlay.show_items([soft_item("Kısa")])
    assert pixel(overlay, 1500, 830)[:3] == (0, 0, 0)


def test_left_text_starts_where_the_english_started(overlay):
    placed = overlay.place([soft_item("Kısa bir yazı")])[0]
    assert placed.align == "left"
    assert abs(placed.rect.left() - 334) <= 6


def test_turkish_fits_the_place_of_the_english_with_readable_letters(overlay):
    text = ("Önceki konuklar 'cips' adında bir yiyecekten bahsetmişti, ben de denemek istedim... "
            "Eğer elimde 'pa-ta-tes' denen şeyden olsaydı, eminim")
    placed = overlay.place([soft_item(text)])[0]
    assert len(placed.lines) == 2
    assert placed.font.pixelSize() >= 20
    assert placed.rect.height() <= 57 + 30


def test_letters_have_the_same_size_for_texts_of_one_place(overlay):
    sizes = {overlay.place([soft_item(t)])[0].font.pixelSize()
             for t in ("Bizim o... öhöm, az önceki değerli Cüce konuklarımızdan birinin cips adında bir "
                       "yiyecekten bahsettiğini duydum da, denemek istedim.",
                       "kendim için... Eğer pa-ta-tes denen bir şeyim olsaydı kesin yapabilirdim.")}
    assert len(sizes) == 1


def test_new_patch_is_painted_even_when_the_text_stays(overlay):
    overlay.show_items([soft_item("Kısa", number=1)])
    other = np.full((1080, 1920, 3), (10, 10, 200), np.uint8)
    overlay.show_items([soft_item("Kısa", picture=other, number=2)])
    assert pixel(overlay, 1500, 830)[0] > 150


def test_long_text_in_a_small_place_never_covers_the_screen(overlay):
    for box, line in (((1640, 120, 215, 129), 129), ((500, 500, 200, 40), 40), ((900, 300, 60, 20), 20)):
        placed = overlay.place([soft_item("kendim için... Eğer böyle bir şeyim olsaydı " * 4, box, line,
                                          "center")])[0]
        assert placed.rect.height() <= box[3] + 2.6 * max(line, 14)
        assert placed.rect.width() <= max(box[2] * 2.5, 520)
        assert placed.font.pixelSize() <= 0.06 * 1080


def test_words_with_a_hyphen_are_not_torn_apart(overlay):
    text = "önceki konuklar 'cips' adında bir yiyecekten bahsetmişti, ben de denemek istedim Eğer bu 'pa-ta-tes' var"
    for width in range(500, 1300, 40):
        placed = overlay.place([soft_item(text, (334, 799, width, 57))])[0]
        assert any("pa‑ta‑tes" in x for x in placed.lines)


def test_title_in_the_middle_is_centered_and_a_long_single_line_is_not():
    title, talk = (623, 137, 672, 40), (334, 799, 1242, 23)
    assert Slots().place(title, 40, 0.0, [title], 1920)[1] == "center"
    assert Slots().place(talk, 23, 0.0, [talk], 1920)[1] == "left"
    assert Slots().place((100, 300, 500, 30), 30, 0.0, [(100, 300, 500, 30)], 1920)[1] == "left"
