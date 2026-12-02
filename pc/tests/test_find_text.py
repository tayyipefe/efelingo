"""Finding text on the picture: box places, merged readings, thin bright strokes."""
import math

import cv2
import numpy as np
import pytest

from altyazitr.ocr import (OcrLine, find_segments, join_pieces, level_box, light_strokes,
                           merge_segments)


def test_box_of_level_text_is_unchanged():
    assert level_box((10, 20, 100, 30), 0.0, (1000, 500)) == (10, 20, 100, 30)


def test_box_read_at_an_angle_goes_back_to_its_place():
    # measured on the game: "Select" is at 1139,188 (144x27) but came back shifted by 12 degrees
    x, y, w, h = level_box((1144, 85, 144, 51), 12.0, (1536, 270))
    assert abs(x + w / 2 - 1211) < 4 and abs(y + h / 2 - 202) < 4
    assert abs(w - 144) < 12 and abs(h - 27) < 10


def test_steep_angle_never_gives_an_empty_box():
    for angle in (-45.0, 40.0, 44.9, 80.0):
        assert min(level_box((100, 100, 80, 20), angle, (800, 600))[2:]) > 0


def line(text, x, width, y=100, height=24):
    return OcrLine(text, x, y, width, height)


def test_whole_line_wins_over_its_pieces():
    pieces = [line("For goodness", 100, 200), line("the map", 600, 100)]
    whole = [line("For goodness sake show him the map", 100, 600)]
    assert merge_segments(pieces, whole) == whole
    assert merge_segments(whole, pieces) == whole


def test_better_english_wins_at_the_same_place():
    assert merge_segments([line("select,", 100, 144)], [line("SeLecC", 101, 144)])[0].text == "select,"


def test_texts_at_different_places_are_all_kept():
    found = merge_segments([line("Back", 100, 100)], [line("Select", 900, 140)])
    assert sorted(x.text for x in found) == ["Back", "Select"]


def test_two_readings_of_nothing():
    assert merge_segments([], []) == []


def scene(seed=3):
    """A busy colourful background, like a game level."""
    rng = np.random.default_rng(seed)
    small = rng.integers(0, 150, (14, 40, 3), dtype=np.uint8)
    return cv2.resize(small, (1200, 420), interpolation=cv2.INTER_CUBIC)


def write(picture, text, at, color=(255, 255, 255), scale=1.2):
    cv2.putText(picture, text, at, cv2.FONT_HERSHEY_DUPLEX, scale, color, 2, cv2.LINE_AA)
    return picture


def test_strokes_show_the_text_and_hide_wide_shapes():
    picture = np.zeros((300, 600, 3), np.uint8)
    picture[40:200, 350:560] = 230          # a wide bright wall
    write(picture, "Select", (30, 120))
    result = light_strokes(picture)
    assert result[60:130, 30:180].min() < 60            # letters became dark
    assert result[90:150, 420:500].min() > 200          # the wall is gone


def test_text_is_found_on_a_busy_scene_at_the_right_place():
    found = find_segments(write(scene(), "Select a weapon", (700, 300)), 2.0)
    best = next(x for x in found if "weapon" in x.text.lower())
    assert abs(best.x - 700) < 12 and 255 < best.y < 285


def test_end_of_a_sentence_in_the_same_row_is_joined_even_over_unread_words():
    empty = np.zeros((300, 1600), np.uint8)
    left = OcrLine("STORMTROOPER - Command, we need more men", 100, 100, 700, 30)
    joined = join_pieces([left, OcrLine("upper level!", 930, 101, 200, 29)], empty)
    assert [x.text for x in joined] == ["STORMTROOPER - Command, we need more men upper level!"]


@pytest.mark.parametrize("left, right", [("REST", "SKILLS"), ("Back", "Select"), ("Open the old door", "Select"),
                                         ("OPEN THE OLD DOOR", "leave")])
def test_labels_in_one_row_stay_apart(left, right):
    empty = np.zeros((300, 1600), np.uint8)
    assert len(join_pieces([OcrLine(left, 100, 100, 300, 30), OcrLine(right, 520, 100, 120, 30)], empty)) == 2
