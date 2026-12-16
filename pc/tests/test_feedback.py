# SPDX-License-Identifier: AGPL-3.0-only
import json

import pytest

from altyazitr.feedback import BETTER, SAME, WORSE, FeedbackBook, MOST


def rate(book, score, english="We need to find the boat.", turkish="Tekneyi bulmalıyız.", game="Jedi"):
    book.rate(english=english, turkish=turkish, engine="Gemini", game=game, score=score,
              read_ms=40.0, answer_s=0.8)


def test_a_rating_belongs_to_its_line(tmp_path):
    book = FeedbackBook(tmp_path / "geri-bildirim.json")
    rate(book, WORSE)
    rate(book, BETTER, english="Where is it?", turkish="Nerede?")
    assert book.score_of("Jedi", "We need to find the boat.", "Tekneyi bulmalıyız.") == WORSE
    assert book.score_of("Jedi", "Where is it?", "Nerede?") == BETTER
    assert book.score_of("Jedi", "Where is it?", "Nerededir?") is None      # another translation


def test_rating_the_same_line_again_changes_its_score(tmp_path):
    book = FeedbackBook(tmp_path / "geri-bildirim.json")
    rate(book, WORSE)
    rate(book, SAME)
    assert len(book.all()) == 1 and book.all()[0]["puan"] == SAME


def test_ratings_stay_after_a_new_start(tmp_path):
    path = tmp_path / "geri-bildirim.json"
    rate(FeedbackBook(path), BETTER)
    again = FeedbackBook(path)
    assert again.score_of("Jedi", "We need to find the boat.", "Tekneyi bulmalıyız.") == BETTER
    kept = again.all()[0]
    assert kept["motor"] == "Gemini" and kept["oyun"] == "Jedi" and kept["okuma_ms"] == 40.0 and "tarih" in kept


def test_ratings_can_be_deleted(tmp_path):
    path = tmp_path / "geri-bildirim.json"
    book = FeedbackBook(path)
    rate(book, WORSE)
    book.clear()
    assert book.all() == [] and FeedbackBook(path).all() == []


def test_a_broken_file_is_put_aside_and_does_not_stop_the_program(tmp_path):
    path = tmp_path / "geri-bildirim.json"
    path.write_text("{bozuk", encoding="utf-8")
    book = FeedbackBook(path)
    assert book.all() == []
    rate(book, SAME)
    assert FeedbackBook(path).all()[0]["puan"] == SAME
    assert list(tmp_path.glob("geri-bildirim.json.bozuk*"))


@pytest.mark.parametrize("data", [[], {"surum": 1}, {"surum": 1, "kayitlar": "x"},
                                  {"surum": 1, "kayitlar": [{"kaynak": 3}, "x", None]}])
def test_a_strange_file_gives_what_is_usable(tmp_path, data):
    path = tmp_path / "geri-bildirim.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    assert FeedbackBook(path).all() == []


def test_a_newer_file_is_not_written_over(tmp_path):
    path = tmp_path / "geri-bildirim.json"
    path.write_text(json.dumps({"surum": 99, "kayitlar": []}), encoding="utf-8")
    book = FeedbackBook(path)
    rate(book, SAME)
    assert json.loads(path.read_text(encoding="utf-8"))["surum"] == 99


def test_only_the_newest_ratings_are_kept(tmp_path):
    book = FeedbackBook(tmp_path / "geri-bildirim.json")
    for n in range(MOST + 5):
        rate(book, SAME, english=f"Line {n}", turkish=f"Satır {n}")
    assert len(book.all()) == MOST and book.all()[-1]["kaynak"] == f"Line {MOST + 4}"


def test_an_unknown_score_is_refused(tmp_path):
    with pytest.raises(ValueError):
        rate(FeedbackBook(tmp_path / "geri-bildirim.json"), "harika")


def test_a_book_without_a_file_keeps_ratings_in_memory():
    book = FeedbackBook(None)
    rate(book, WORSE)
    assert book.all()[0]["puan"] == WORSE
