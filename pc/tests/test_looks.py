import numpy as np
import pytest

from altyazitr.looks import (above_box, best_text_color, cover_box, parse_color,
                             sample_background)


def frame(color, size=(200, 600)):
    image = np.zeros((*size, 3), np.uint8)
    image[:] = color
    return image


def test_background_is_taken_from_around_the_text():
    image = frame((90, 40, 20))              # BGR
    image[80:120, 200:400] = (255, 255, 255)  # the text itself
    assert sample_background(image, (200, 80, 200, 40)) == (20, 40, 90)  # RGB


def test_background_ignores_a_few_odd_pixels():
    image = frame((10, 10, 10))
    image[70:80, 200:215] = (0, 0, 255)
    assert sample_background(image, (200, 80, 200, 40)) == (10, 10, 10)


def test_background_works_at_the_picture_edge():
    assert sample_background(frame((5, 6, 7)), (0, 0, 600, 200)) == (7, 6, 5)


@pytest.mark.parametrize("background, expected", [
    ((0, 0, 0), (255, 255, 255)), ((20, 30, 80), (255, 255, 255)),
    ((255, 255, 255), (0, 0, 0)), ((240, 220, 120), (0, 0, 0)),
])
def test_text_color_contrasts_with_background(background, expected):
    assert best_text_color(background) == expected


def test_cover_box_is_larger_than_the_english_on_every_side():
    x, y, w, h = cover_box((200, 800, 600, 40), needed=(300, 30), picture=(0, 0, 1920, 1080))
    assert x < 200 and y < 800 and x + w > 800 and y + h > 840


def test_cover_box_grows_downwards_for_long_turkish():
    small = cover_box((200, 800, 600, 40), needed=(300, 30), picture=(0, 0, 1920, 1080))
    tall = cover_box((200, 800, 600, 40), needed=(300, 120), picture=(0, 0, 1920, 1080))
    assert tall[1] == small[1]
    assert tall[3] >= 120


def test_cover_box_is_pushed_up_at_the_bottom_edge_but_still_covers():
    x, y, w, h = cover_box((200, 1030, 600, 40), needed=(300, 150), picture=(0, 0, 1920, 1080))
    assert y + h <= 1080
    assert y < 1030 and y + h >= 1070


def test_cover_box_stays_inside_the_picture_sideways():
    x, _, w, _ = cover_box((1500, 800, 400, 40), needed=(900, 40), picture=(0, 0, 1920, 1080))
    assert x >= 0 and x + w <= 1920


def test_above_box_sits_over_the_text_with_a_gap():
    x, y, w, h = above_box((200, 800, 600, 40), needed=(300, 50), gap=14,
                           picture=(0, 0, 1920, 1080))
    assert y + h == 800 - 14
    assert x + w / 2 == pytest.approx(500, abs=1)


def test_above_box_never_leaves_the_top():
    _, y, _, _ = above_box((200, 10, 600, 40), needed=(300, 90), gap=14,
                           picture=(0, 0, 1920, 1080))
    assert y >= 0


def test_manual_offset_moves_both_boxes():
    base = above_box((200, 800, 600, 40), (300, 50), 14, (0, 0, 1920, 1080))
    moved = above_box((200, 800, 600, 40), (300, 50), 14, (0, 0, 1920, 1080), offset=(0.1, -0.2))
    assert moved[0] - base[0] == 192 and moved[1] - base[1] == -216


@pytest.mark.parametrize("name, expected", [
    ("siyah", (0, 0, 0)), ("koyu gri", (40, 40, 40)), ("lacivert", (16, 28, 72)),
    ("#ff8000", (255, 128, 0)), ("bozuk", (0, 0, 0)),
])
def test_color_names(name, expected):
    assert parse_color(name) == expected
