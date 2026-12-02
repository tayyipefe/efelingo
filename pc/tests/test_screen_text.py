import numpy as np
import pytest

from altyazitr.screen_text import (Block, GridWatch, KnownTexts, ScreenTracker, group_lines,
                                    worth_translating)


def line(text, x, y, w=200, h=24):
    return Block(text, (x, y, w, h))


def texts(blocks):
    return [b.text for b in blocks]


def test_lines_of_one_paragraph_become_one_block():
    blocks = group_lines([line("Find the hidden map", 100, 100), line("inside the old tower.", 100, 130)])
    assert texts(blocks) == ["Find the hidden map inside the old tower."]
    assert blocks[0].box == (100, 100, 200, 54)


def test_centered_lines_become_one_block():
    blocks = group_lines([line("A wireless controller", 100, 100, 400),
                          line("has been disconnected.", 120, 130, 360)])
    assert len(blocks) == 1


def test_spaced_menu_items_stay_apart():
    blocks = group_lines([line("New Game", 100, 100), line("Load Game", 100, 160),
                          line("Options", 100, 220)])
    assert texts(blocks) == ["New Game", "Load Game", "Options"]


def test_tight_menu_items_stay_apart():
    menu = [line("New Game", 100, 100, 130), line("Load Game", 100, 130, 140),
            line("Options", 100, 160, 90), line("Quit", 100, 190, 50)]
    assert len(group_lines(menu)) == 4


def test_columns_stay_apart():
    assert len(group_lines([line("Left side text here", 100, 100),
                            line("Right side text here", 900, 130)])) == 2


def test_different_letter_sizes_stay_apart():
    assert len(group_lines([line("Chapter One begins", 100, 100, 400, 60),
                            line("Press any button to go on.", 100, 168, 300, 24)])) == 2


@pytest.mark.parametrize("text", [
    "Options", "New Game", "Load Game", "Press any button", "Find the hidden map.",
    "Elrond: Something, or someone, has drawn them near.", "Run!",
    "A wireless controller has been disconnected.",
])
def test_english_is_translated(text):
    assert worth_translating(text, [])


@pytest.mark.parametrize("text", [
    "100", "12 / 30", "x3", "a", "0'", "- S•Ste", "Xqzt", "(s14)", "15:42", "+250 XP", "R2",
    "can", "Con", "Topu Sakla", "Uzaktan Oynama baölandl.", "Seçenekler", "Gandalf",
])
def test_numbers_noise_turkish_and_names_are_not(text):
    assert not worth_translating(text, ["Gandalf"])


def test_block_is_ready_after_two_reads():
    tracker = ScreenTracker()
    assert tracker.feed([line("New Game", 100, 100)]) == []
    assert texts(tracker.feed([line("New Game", 100, 100)])) == ["New Game"]


def test_block_keeps_its_first_text_despite_ocr_jitter():
    tracker = ScreenTracker()
    tracker.feed([line("Find the hidden map.", 100, 100)])
    tracker.feed([line("Find the hidden map.", 100, 100)])
    ready = tracker.feed([line("Find the hidclen map.", 101, 100)])
    assert texts(ready) == ["Find the hidden map."]


def test_block_moves_with_the_text():
    tracker = ScreenTracker()
    tracker.feed([line("New Game", 100, 100)])
    tracker.feed([line("New Game", 100, 100)])
    assert tracker.feed([line("New Game", 112, 108)])[0].box[:2] == (112, 108)


def test_one_missed_read_keeps_the_block():
    tracker = ScreenTracker()
    for _ in range(2):
        tracker.feed([line("New Game", 100, 100)])
    assert texts(tracker.feed([])) == ["New Game"]


def test_three_missed_reads_remove_the_block():
    tracker = ScreenTracker()
    for _ in range(2):
        tracker.feed([line("New Game", 100, 100)])
    tracker.feed([])
    tracker.feed([])
    assert tracker.feed([]) == []


def test_replaced_text_is_not_kept_under_the_new_one():
    tracker = ScreenTracker()
    for _ in range(2):
        tracker.feed([line("New Game", 100, 100)])
    for _ in range(2):
        ready = tracker.feed([line("Load Checkpoint", 100, 100)])
    assert texts(ready) == ["Load Checkpoint"]


def test_same_text_in_two_places_gives_two_blocks():
    tracker = ScreenTracker()
    pair = [line("Select", 100, 100), line("Select", 900, 700)]
    tracker.feed(pair)
    assert len(tracker.feed(pair)) == 2


def test_still_picture_needs_no_new_reading():
    watch = GridWatch()
    picture = np.zeros((540, 960, 3), np.uint8)
    assert watch.changed(picture) is True
    assert watch.changed(picture.copy()) is False


def test_change_in_one_corner_is_noticed():
    watch = GridWatch()
    picture = np.zeros((540, 960, 3), np.uint8)
    watch.changed(picture)
    after = picture.copy()
    after[500:530, 900:950] = 255
    assert watch.changed(after) is True


def test_noisy_reading_of_the_same_place_is_the_same_block():
    tracker = ScreenTracker()
    tracker.feed([line("I was in one ov Chose council meetings earlier", 100, 100, 900)])
    ready = tracker.feed([line("I was-in one o V Chose •council meetinqs earlier", 102, 100, 898)])
    assert len(ready) == 1


def test_text_still_being_typed_is_not_ready():
    tracker = ScreenTracker()
    full = "Could you help me find the way home?"
    for n in range(5, len(full), 4):
        assert tracker.feed([line(full[:n], 100, 100, n * 12)]) == []
    tracker.feed([line(full, 100, 100, len(full) * 12)])
    assert texts(tracker.feed([line(full, 100, 100, len(full) * 12)])) == [full]


def test_line_that_goes_on_later_is_updated():
    tracker = ScreenTracker()
    for _ in range(2):
        tracker.feed([line("Could you help me", 100, 100, 200)])
    full = "Could you help me find the way home?"
    for _ in range(2):
        ready = tracker.feed([line(full, 100, 100, 430)])
    assert texts(ready) == [full]


def test_similar_reading_reuses_the_translation():
    known = KnownTexts()
    known.put("I was in one of those council meetings earlier", "TR")
    assert known.get("I was-in one o those council meetinqs earlier") == "TR"


def test_different_text_is_not_reused():
    known = KnownTexts()
    known.put("Load the last checkpoint", "TR")
    assert known.get("Load the first checkpoint now") is None


def test_longer_text_is_not_reused():
    known = KnownTexts()
    known.put("Could you help me", "TR")
    assert known.get("Could you help me find it?") is None


@pytest.mark.parametrize("old, new", [("New Game", "New Game+"), ("Level 12 reached", "Level 13 reached"),
                                      ("Turn left", "Turn lift"), ("Open the door", "Open the doom")])
def test_short_or_numbered_texts_must_match_exactly(old, new):
    known = KnownTexts()
    known.put(old, "TR")
    assert known.get(new) is None


def test_old_entries_are_forgotten():
    known = KnownTexts(limit=2)
    for text in ("One small step", "Two small steps", "Three small steps"):
        known.put(text, text)
    assert known.get("One small step") is None
    assert known.get("Three small steps") == "Three small steps"


@pytest.mark.parametrize("above, below", [
    ("I was there. Really?", "And then it happened"), ("a hem,", "MOther LIne"),
    ("xx yy.", "Zz Qq")])
def test_long_lines_under_each_other_belong_together_whatever_ocr_read(above, below):
    blocks = group_lines([line(above, 100, 100, 700), line(below, 100, 132, 720)])
    assert len(blocks) == 1


def test_short_menu_items_still_stay_apart():
    blocks = group_lines([line("Continue.", 100, 100, 150), line("Options", 100, 130, 120)])
    assert len(blocks) == 2


def test_long_lines_far_apart_stay_apart():
    assert len(group_lines([line("One long line here", 100, 100, 700),
                            line("Another one here", 100, 180, 700)])) == 2
