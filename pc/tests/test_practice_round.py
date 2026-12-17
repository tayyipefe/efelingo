# SPDX-License-Identifier: AGPL-3.0-only
"""Kısa pratik's round of five, as on the phones."""
from altyazitr.practice_round import TEACHER_ON, Round, practice_text


def test_a_round_is_five_exercises():
    r = Round()
    for _ in range(4):
        r.finish()
    assert not r.over
    r.finish()
    assert r.over


def test_the_counter_shows_the_exercise_on_the_screen():
    r = Round()
    assert r.shown(waiting=True) == "1 / 5"
    r.finish()
    assert r.shown(waiting=False) == "1 / 5"
    assert r.shown(waiting=True) == "2 / 5"


def test_the_counter_never_goes_past_the_end():
    r = Round()
    for _ in range(7):
        r.finish()
    assert r.shown(waiting=True) == "5 / 5" and r.finished == 5


def test_right_answers_after_the_end_are_not_counted():
    r = Round()
    r.right_answer()
    for _ in range(5):
        r.finish()
    r.right_answer()
    assert r.summary() == "5 / 5 tamam. Bu turda 1 doğru."


def test_one_more_round_starts_from_the_first():
    r = Round()
    for _ in range(5):
        r.right_answer()
        r.finish()
    r.again()
    assert not r.over and r.right == 0 and r.shown(waiting=True) == "1 / 5"


def test_practice_says_the_round_and_the_words_learned():
    assert practice_text(0) == "5 soru, kelime sına"
    assert practice_text(12) == "5 soru, kelime sına; 12 kelime öğrenildi"


def test_the_teacher_is_said_with_what_leaves_the_computer():
    assert "Google" in TEACHER_ON
