# SPDX-License-Identifier: AGPL-3.0-only
"""The lesson book, the progress and the meanings together, as the Öğren page uses them."""
import threading
from datetime import datetime

from altyazitr.learning import Learning

NOON = int(datetime(2026, 12, 8, 12, 0).timestamp() * 1000)


def learning_with_words(tmp_path, translate=lambda text: "x") -> Learning:
    learning = Learning(tmp_path, translate, clock=lambda: NOON)
    book = learning.book
    book.record("Stay close to the ship.", "Gemiye yakın dur.")
    book.record("Trust the force.", "Güce güven.")
    for word, meaning in (("stay", "kal"), ("close", "yakın"), ("ship", "gemi"), ("trust", "güven"),
                          ("force", "güç")):
        book.define(word, meaning)
    return learning


def wait(learning: Learning) -> None:
    for _ in range(300):
        if not learning.meanings.busy():
            return
        threading.Event().wait(0.01)


def test_reaching_the_daily_goal_is_cheered_once(tmp_path):
    learning = learning_with_words(tmp_path)
    learning.progress.goal = 5
    said = [learning.answer(word, True) for word in ("stay", "close", "ship", "trust", "force", "ship")]
    assert said == [None, None, None, None, "Günlük hedef tamam! Seri: 1 gün.", None]


def test_a_word_answered_right_three_times_counts_as_learned_this_week(tmp_path):
    learning = learning_with_words(tmp_path)
    for _ in range(3):
        learning.answer("ship", True)
    assert learning.progress.week().learned == 1
    assert learning.progress.today().xp == 30


def test_a_line_of_the_game_is_kept_and_its_words_are_looked_up(tmp_path):
    asked = []
    learning = Learning(tmp_path, lambda text: asked.append(text) or "Gemi.", clock=lambda: NOON)
    told = []
    learning.changed.connect(lambda: told.append(True))
    learning.record("The ship is leaving.", "Gemi gidiyor.", "Jedi")
    wait(learning)
    assert learning.book.lines()[0].game == "Jedi"
    assert "ship." in asked
    assert learning.book.meaning("ship") == "gemi"
    assert told


def test_both_stay_on_the_computer_between_runs_and_clearing_empties_both(tmp_path):
    learning = learning_with_words(tmp_path)
    learning.answer("ship", True)
    again = Learning(tmp_path, lambda text: "x", clock=lambda: NOON)
    assert (again.book.tally().lines, again.progress.today().xp) == (2, 10)
    again.clear()
    assert (again.book.tally().lines, again.progress.today().xp) == (0, 0)
    assert Learning(tmp_path, lambda text: "x", clock=lambda: NOON).book.tally().lines == 0
