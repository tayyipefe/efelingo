import numpy as np
import pytest

from altyazitr.text_logic import (ChangeDetector, SubtitleTracker, apply_ocr_fixes,
                                  compose_subtitle, fix_speaker, split_speaker)


def test_wrapped_lines_become_one_sentence():
    assert compose_subtitle(["Our business is no", "concern of Elves."]) == \
        "Our business is no concern of Elves."


@pytest.mark.parametrize("line", ["Select", "Skip", "0'", "FOREST", "12 / 30", "a"])
def test_button_labels_and_numbers_are_not_subtitles(line):
    assert compose_subtitle([line]) == ""


def test_single_word_sentence_is_a_subtitle():
    assert compose_subtitle(["Run!"]) == "Run!"


def test_button_label_next_to_subtitle_is_dropped():
    assert compose_subtitle(["Show him the map!", "Skip"]) == "Show him the map!"


def test_speaker_is_separated_from_text():
    assert split_speaker("Elrond: Strange, for Orcs.") == ("Elrond", "Strange, for Orcs.")


def test_text_without_speaker_is_kept_whole():
    assert split_speaker("For goodness sake!") == (None, "For goodness sake!")


def test_colon_inside_a_long_sentence_is_not_a_speaker():
    text = "I will tell you this one thing only: run."
    assert split_speaker(text) == (None, text)


def test_ocr_fixes_are_applied_in_order():
    rules = [["ö", "d"], [r"\bChe\b", "the"], ["rz", "r"]]
    assert apply_ocr_fixes("Forz gooöness, show Che map!", rules) == \
        "For goodness, show the map!"


def test_broken_rule_is_ignored():
    assert apply_ocr_fixes("text", [["(", "x"], ["text", "ok"]]) == "ok"


def test_speaker_name_is_matched_to_known_names():
    assert fix_speaker("Gandalv: Show him.", ["Gandalf", "Thorin"]) == "Gandalf: Show him."


def test_unknown_speaker_is_left_alone():
    assert fix_speaker("Guard: Halt!", ["Gandalf", "Thorin"]) == "Guard: Halt!"


def test_subtitle_is_emitted_after_two_equal_reads():
    tracker = SubtitleTracker()
    assert tracker.feed("Show him the map!") is None
    assert tracker.feed("Show him the map!") == ("show", "Show him the map!")


def test_same_subtitle_is_emitted_once():
    tracker = SubtitleTracker()
    for _ in range(2):
        tracker.feed("Show him the map!")
    assert tracker.feed("Show him the map!") is None


def test_small_ocr_jitter_does_not_emit_again():
    tracker = SubtitleTracker()
    for _ in range(2):
        tracker.feed("Something, or someone, has drawn them near.")
    assert tracker.feed("Something, or someone, has drawn thern near.") is None
    assert tracker.feed("Something, or someone, has drawn thern near.") is None


def test_text_that_is_still_being_typed_is_not_emitted():
    tracker = SubtitleTracker()
    full = "Something, or someone, has drawn them near."
    events = [tracker.feed(full[:n]) for n in range(20, len(full), 3)]
    assert events == [None] * len(events)
    tracker.feed(full)
    assert tracker.feed(full) == ("show", full)


def test_line_that_continues_after_a_pause_is_emitted_again():
    tracker = SubtitleTracker()
    for _ in range(2):
        tracker.feed("Something, or someone, has drawn")
    tracker.feed("Something, or someone, has drawn them near.")
    assert tracker.feed("Something, or someone, has drawn them near.") == \
        ("show", "Something, or someone, has drawn them near.")


def test_subtitle_hides_after_two_empty_reads():
    tracker = SubtitleTracker()
    for _ in range(2):
        tracker.feed("Show him the map!")
    assert tracker.feed("") is None
    assert tracker.feed("") == ("hide", "")
    assert tracker.feed("") is None


def test_one_empty_read_does_not_hide():
    tracker = SubtitleTracker()
    for _ in range(2):
        tracker.feed("Show him the map!")
    tracker.feed("")
    assert tracker.feed("Show him the map!") is None


def test_same_line_shown_again_after_hiding_is_emitted_again():
    tracker = SubtitleTracker()
    for text in ("Run now!", "Run now!", "", ""):
        tracker.feed(text)
    tracker.feed("Run now!")
    assert tracker.feed("Run now!") == ("show", "Run now!")


def test_identical_frames_are_unchanged():
    detector = ChangeDetector()
    frame = np.zeros((100, 400, 3), np.uint8)
    assert detector.changed(frame) is True
    assert detector.changed(frame.copy()) is False


def test_one_new_word_counts_as_change():
    detector = ChangeDetector()
    frame = np.zeros((100, 400, 3), np.uint8)
    detector.changed(frame)
    after = frame.copy()
    after[40:60, 200:240] = 255
    assert detector.changed(after) is True


def test_faint_noise_is_not_a_change():
    detector = ChangeDetector()
    frame = np.full((100, 400, 3), 100, np.uint8)
    detector.changed(frame)
    assert detector.changed(frame + 2) is False


def test_resized_frame_counts_as_change():
    detector = ChangeDetector()
    detector.changed(np.zeros((100, 400, 3), np.uint8))
    assert detector.changed(np.zeros((50, 200, 3), np.uint8)) is True
