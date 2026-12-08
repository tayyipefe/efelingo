# SPDX-License-Identifier: AGPL-3.0-only
"""The cases of ProgressTest.kt, DrillTest.kt, ReminderTest.kt and LearnTextTest.kt of the Android app: the daily
streak, goal and points, the turns of the exercises, the evening reminder and what the Öğren page says."""
from datetime import timezone

import pytest

from altyazitr.progress import (CARD, LISTEN, MATCH, Progress, Today, Week, day_of, drill_kind, evening_reminder,
                                next_at, reminder_text, today_text, week_text)

DAY = 86_400_000
HOUR = 3_600_000
MIDNIGHT = 20_000 * DAY


class Clock:
    def __init__(self):
        self.time = MIDNIGHT + 10 * HOUR       # ten in the morning

    def __call__(self) -> int:
        return self.time


@pytest.fixture
def clock():
    return Clock()


def progress(clock, path=None) -> Progress:
    return Progress(path, clock, timezone.utc)


def right_answers(p: Progress, n: int) -> None:
    for _ in range(n):
        p.answered(True)


def test_a_right_answer_gives_ten_points_and_a_wrong_one_none(clock):
    p = progress(clock)
    p.answered(True)
    p.answered(False)
    assert (p.today().xp, p.today().right) == (10, 1)


def test_the_streak_starts_when_the_daily_goal_is_reached(clock):
    p = progress(clock)
    p.goal = 5
    right_answers(p, 4)
    assert p.today().streak == 0 and not p.goal_met_today()
    right_answers(p, 1)
    assert p.today().streak == 1 and p.goal_met_today()


def test_days_in_a_row_grow_the_streak_and_yesterdays_still_counts_this_morning(clock):
    p = progress(clock)
    p.goal = 5
    right_answers(p, 5)
    clock.time += DAY
    assert p.today().streak == 1             # not lost before today is over
    right_answers(p, 5)
    assert p.today().streak == 2


def test_a_missed_day_without_a_freeze_ends_the_streak(clock):
    p = progress(clock)
    p.goal = 5
    right_answers(p, 5)
    clock.time += 2 * DAY
    assert p.today().streak == 0
    right_answers(p, 5)
    assert (p.today().streak, p.today().best) == (1, 1)


def test_seven_days_earn_a_freeze_that_saves_one_missed_day(clock):
    p = progress(clock)
    p.goal = 5
    for _ in range(7):
        right_answers(p, 5)
        clock.time += DAY
    assert p.today().freezes == 1
    clock.time += DAY                            # one day missed
    assert p.today().streak == 7
    right_answers(p, 5)
    assert (p.today().streak, p.today().freezes) == (8, 0)


def test_no_more_than_two_freezes_are_kept(clock):
    p = progress(clock)
    p.goal = 5
    for _ in range(28):
        right_answers(p, 5)
        clock.time += DAY
    assert p.today().freezes == 2


def test_the_week_sums_the_last_seven_days(clock):
    p = progress(clock)
    p.goal = 5
    right_answers(p, 5)
    p.answered(True, learned=True)
    clock.time += 3 * DAY
    p.answered(False)
    clock.time += 10 * DAY
    right_answers(p, 2)
    assert p.week() == Week(right=2, xp=20, learned=0, days=0)
    clock.time -= 10 * DAY
    assert p.week() == Week(right=6, xp=60, learned=1, days=1)


def test_only_the_goals_of_five_ten_and_twenty_are_taken(clock):
    p = progress(clock)
    assert p.goal == 10
    p.goal = 7
    assert p.goal == 10
    p.goal = 20
    assert p.goal == 20


def test_everything_is_kept_in_the_file(clock, tmp_path):
    file = tmp_path / "progress.json"
    p = progress(clock, file)
    p.goal = 5
    right_answers(p, 5)
    again = progress(clock, file)
    assert (again.goal, again.today().streak, again.today().xp) == (5, 1, 50)


def test_clearing_starts_again(clock):
    p = progress(clock)
    p.goal = 5
    right_answers(p, 5)
    p.clear()
    assert (p.today().streak, p.today().xp) == (0, 0)


def test_a_broken_file_starts_again_instead_of_stopping_the_program(clock, tmp_path):
    file = tmp_path / "progress.json"
    file.write_text("{not json", encoding="utf-8")
    assert progress(clock, file).today().streak == 0


# the turns of the exercises

def test_the_kinds_take_turns():
    assert [drill_kind(n, True, True) for n in range(8)] == [CARD, CARD, LISTEN, MATCH] * 2


def test_without_an_english_voice_there_is_no_listening():
    assert [drill_kind(n, False, True) for n in range(4)] == [CARD, CARD, CARD, MATCH]


def test_with_too_few_words_there_is_no_matching():
    assert [drill_kind(n, True, False) for n in range(4)] == [CARD, CARD, LISTEN, CARD]


# the evening reminder

def test_it_rings_at_eight_this_evening_or_tomorrow_when_that_has_passed():
    assert next_at(MIDNIGHT + 10 * HOUR, timezone.utc) == MIDNIGHT + 20 * HOUR
    assert next_at(MIDNIGHT + 21 * HOUR, timezone.utc) == MIDNIGHT + DAY + 20 * HOUR


def test_nothing_is_said_when_todays_goal_is_met():
    assert reminder_text(Today(right=10, goal=10, streak=3, best=3, freezes=0, xp=100)) is None


def test_a_streak_to_keep_is_named():
    text = reminder_text(Today(right=2, goal=10, streak=3, best=5, freezes=0, xp=20))
    assert "3 günlük" in text and "8 kelime" in text


def test_without_a_streak_it_invites_to_start_one():
    assert "5 kelime" in reminder_text(Today(right=0, goal=5, streak=0, best=0, freezes=0, xp=0))


# The computer says it itself while the program runs: once an evening, from eight on.

def test_the_computer_reminds_once_from_eight_in_the_evening():
    open_goal = Today(right=2, goal=10, streak=3, best=3, freezes=0, xp=20)
    today = day_of(MIDNIGHT, timezone.utc)
    assert evening_reminder(MIDNIGHT + 19 * HOUR, open_goal, None, timezone.utc) is None
    assert evening_reminder(MIDNIGHT + 20 * HOUR, open_goal, None, timezone.utc) == reminder_text(open_goal)
    assert evening_reminder(MIDNIGHT + 22 * HOUR, open_goal, today, timezone.utc) is None
    met = Today(right=10, goal=10, streak=4, best=4, freezes=0, xp=100)
    assert evening_reminder(MIDNIGHT + 21 * HOUR, met, None, timezone.utc) is None


# what the Öğren page says

def test_today_tells_the_streak_the_goal_and_the_points():
    assert today_text(Today(right=4, goal=10, streak=3, best=5, freezes=0, xp=40)) == \
        "Seri: 3 gün (en iyisi 5). Bugün 4 / 10 doğru, 40 puan."


def test_a_met_goal_and_freezes_are_said():
    assert today_text(Today(right=10, goal=10, streak=7, best=7, freezes=1, xp=100)) == \
        "Seri: 7 gün. Bugünkü hedef tamam: 10 / 10 doğru, 100 puan. Seri koruyucu: 1."


def test_without_a_streak_it_says_how_to_start_one():
    assert today_text(Today(right=0, goal=5, streak=0, best=0, freezes=0, xp=0)) == \
        "Seri yok. Kelime sına'da günde 5 doğru yap, seri başlasın."


def test_the_week_tells_new_and_learned_words_and_points():
    assert week_text(Week(right=42, xp=420, learned=6, days=3), 34) == \
        "Bu hafta: oyunda 34 yeni kelime gördün, 6 kelime öğrendin, 420 puan topladın."
