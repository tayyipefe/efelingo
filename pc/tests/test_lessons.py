# SPDX-License-Identifier: AGPL-3.0-only
"""The cases of LessonBookTest.kt and AnkiFileTest.kt of the Android app (and LessonBookTests.swift of the
iPhone): the game's lines and their words, kept on this computer to learn English from, and the file Anki reads."""
import random

import pytest

from altyazitr.lessons import Card, LessonBook, Tally, anki_file


class Clock:
    def __init__(self):
        self.time = 1_000_000

    def __call__(self) -> int:
        return self.time


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def book(clock):
    return LessonBook(None, clock)


def five_words(book: LessonBook) -> LessonBook:
    book.record("Stay close to the ship.", "Gemiye yakın dur.")
    book.record("Trust the force.", "Güce güven.")
    book.record("Find the hidden tomb.", "Gizli mezarı bul.")
    for word, meaning in (("stay", "kal"), ("close", "yakın"), ("ship", "gemi"), ("trust", "güven"),
                          ("force", "güç"), ("find", "bul"), ("hidden", "gizli"), ("tomb", "mezar")):
        book.define(word, meaning)
    return book


def test_the_cards_are_the_words_with_a_meaning_and_a_line_to_show_them(book):
    book.record("The ship is leaving without us.", "Gemi bizsiz gidiyor.")
    book.define("ship", "Gemi")
    book.define("leaving", "leaving")
    assert book.cards() == [Card("ship", "gemi", "The ship is leaving without us.", "Gemi bizsiz gidiyor.")]
    assert book.known() == 1


def test_a_line_is_kept_without_its_speaker(book):
    assert book.record("CAL - I have a bad feeling about this.", "CAL: İçimde kötü bir his var.")
    assert [line.english for line in book.lines()] == ["I have a bad feeling about this."]
    assert [line.turkish for line in book.lines()] == ["İçimde kötü bir his var."]


def test_the_same_line_twice_is_kept_once(book):
    assert book.record("Stay close to me.", "Yanımdan ayrılma.")
    assert not book.record("stay close to me", "Yanımdan ayrılma")
    assert len(book.lines()) == 1
    assert dict(book.frequent(5))["close"] == 1


def test_a_newer_turkish_of_the_same_line_takes_the_place_of_the_old_one(book):
    assert book.record("Stay close to the ship.", "Gemiye yakın.")
    assert book.record("Stay close to the ship.", "Gemiye yakın dur.")
    assert [line.turkish for line in book.lines()] == ["Gemiye yakın dur."]
    assert dict(book.frequent(5))["ship"] == 1


def test_a_line_that_grew_takes_the_place_of_its_start(book, clock):
    assert book.record("Stay close to the", "Yakın dur")
    clock.time += 2_000
    assert book.record("Stay close to the ship.", "Gemiye yakın dur.")
    assert [(line.english, line.turkish) for line in book.lines()] == [("Stay close to the ship.", "Gemiye yakın dur.")]
    assert dict(book.frequent(5))["close"] == 1 and dict(book.frequent(5))["ship"] == 1
    assert not book.record("Stay close to the", "Yakın dur")      # the start read once more is not kept again


def test_another_line_with_the_same_start_much_later_is_kept_on_its_own(book, clock):
    book.record("Stay close to the", "Yakın dur")
    clock.time += 5 * 60_000
    book.record("Stay close to the ship.", "Gemiye yakın dur.")
    assert len(book.lines()) == 2


def test_a_line_without_words_to_learn_or_without_turkish_is_not_kept(book):
    assert not book.record("", "")
    assert not book.record("Oh, okay, yes.", "Ah, tamam, evet.")
    assert not book.record("Stay close to me.", "")
    assert book.lines() == []


def test_little_words_and_names_are_not_words_to_learn():
    assert LessonBook.keys("Stay close to me, Merrin. I don't trust Kaz.") == ["stay", "close", "trust"]


def test_a_shouted_line_still_has_words():
    assert LessonBook.keys("STAY CLOSE TO ME!") == ["stay", "close"]


def test_a_curly_apostrophe_is_an_apostrophe():
    assert LessonBook.keys("We’re leaving.") == ["leaving"]


def test_every_word_of_the_line_is_shown_in_order():
    words = LessonBook.tokens("Stay close, Merrin.")
    assert [w.text for w in words] == ["Stay", "close", "Merrin"]
    assert [w.key for w in words] == ["stay", "close", None]


def test_new_words_leave_out_the_most_common_ones():
    assert LessonBook.fresh("I have a bad feeling about this.") == ["feeling"]


def test_the_last_line_shows_four_words_the_less_common_first():
    assert LessonBook.last_words("I have a bad feeling about this tomb.") == ["feeling", "tomb", "bad", "about"]


def test_the_most_heard_words_leave_out_the_common_ones(book):
    book.record("I have a bad feeling.", "Kötü bir his var.")
    book.record("A bad feeling again.", "Yine kötü bir his.")
    book.record("Find the tomb.", "Mezarı bul.")
    assert [word for word, _ in book.frequent_fresh(2)] == ["feeling", "tomb"]


def test_the_oldest_lines_go_when_the_book_is_full(book):
    for n in range(LessonBook.MOST_LINES + 5):
        book.record(f"Remember number word{n} carefully.", f"Sayı {n}")
    assert len(book.lines()) == LessonBook.MOST_LINES
    assert book.lines()[0].english == "Remember number word5 carefully."


def test_the_book_stays_on_the_computer_between_runs(clock, tmp_path):
    file = tmp_path / "lessons.json"
    first = LessonBook(file, clock)
    first.record("Stay close to me.", "Yanımdan ayrılma.")
    first.define("close", "Yakın.")
    first.answer("close", True)
    again = LessonBook(file, clock)
    assert [line.english for line in again.lines()] == ["Stay close to me."]
    assert again.meaning("close") == "yakın"
    assert again.box("close") == 1


def test_a_word_the_translator_keeps_as_it_is_has_no_meaning(book):
    book.record("Open the airlock.", "Hava kilidini aç.")
    book.define("airlock", "Airlock")
    assert book.meaning("airlock") is None
    assert "airlock" not in book.undefined(10)


def test_words_without_meaning_come_most_seen_first(book):
    book.record("Stay close.", "Yakın dur.")
    book.record("Come close.", "Yaklaş.")
    assert book.undefined(10)[0] == "close"
    book.define("close", "yakın")
    assert "close" not in book.undefined(10)


def test_only_words_not_yet_asked_of_the_translator_are_missing(book):
    book.record("Stay close to the ship.", "Gemiye yakın dur.")
    book.define("ship", "gemi")
    book.define("stay", "Stay")
    assert book.missing(["stay", "close", "ship", "elsewhere"]) == ["close"]


def test_a_right_answer_waits_longer_each_time_and_a_wrong_one_comes_back_now(book, clock):
    book.record("Stay close.", "Yakın dur.")
    book.answer("close", True)
    assert (book.box("close"), book.due("close")) == (1, clock.time + LessonBook.WAITS[1])
    book.answer("close", True)
    assert (book.box("close"), book.due("close")) == (2, clock.time + LessonBook.WAITS[2])
    book.answer("close", False)
    assert (book.box("close"), book.due("close")) == (0, clock.time)


def test_an_answer_tells_when_the_word_is_just_learned(book):
    five_words(book)
    assert [book.answer("ship", True) for _ in range(4)] == [False, False, True, False]
    assert not book.answer("tomb", False)


def test_the_quiz_asks_a_word_with_three_other_meanings(book):
    quiz = five_words(book).quiz(random.Random(7))
    assert len(quiz.options) == 4 and len(set(quiz.options)) == 4
    assert quiz.options[quiz.answer] == book.meaning(quiz.word)
    assert quiz.word in LessonBook.keys(quiz.line.english)


def test_no_quiz_or_matching_with_fewer_than_four_meanings(book):
    book.record("Trust the force.", "Güce güven.")
    book.define("trust", "güven")
    book.define("force", "güç")
    assert book.quiz(random.Random(1)) is None
    assert book.pairs(random.Random(1)) is None


def test_a_word_answered_wrong_is_asked_first(book):
    five_words(book)
    for word in ("stay", "close", "ship", "force", "find", "hidden", "tomb"):
        book.answer(word, True)
    book.answer("trust", False)
    assert book.quiz(random.Random(3)).word == "trust"


def test_the_word_just_asked_is_not_asked_again_at_once(book):
    five_words(book)
    book.answer("trust", False)
    quiz = book.quiz(random.Random(3), avoid={"trust"})
    assert quiz is not None and quiz.word != "trust"


def test_among_new_words_the_most_seen_is_asked_first(book):
    five_words(book)
    book.record("Get to the ship now.", "Hemen gemiye git.")
    assert book.quiz(random.Random(5)).word == "ship"


def test_matching_takes_five_words_with_different_meanings_the_weak_ones_first(book):
    five_words(book)
    for word in ("stay", "close", "ship", "force", "find", "hidden", "tomb"):
        book.answer(word, True)
    book.answer("trust", False)
    pairs = book.pairs(random.Random(4))
    assert len(pairs) == 5
    assert len({meaning for _, meaning in pairs}) == 5
    assert ("trust", "güven") in pairs
    assert all(book.meaning(word) == meaning for word, meaning in pairs)


def test_the_new_words_of_the_week_are_the_ones_first_heard_since_then(book, clock):
    book.record("Stay close to the ship.", "Gemiye yakın dur.")
    since = clock.time + 1
    clock.time += 5_000
    book.record("Trust the ship.", "Gemiye güven.")
    assert book.new_words(since) == 1          # trust; ship was heard before
    assert book.new_words(0) == 4


def test_the_tally_counts_lines_words_and_learned_words(book):
    five_words(book)
    for _ in range(3):
        book.answer("ship", True)
    assert book.tally() == Tally(lines=3, words=8, learned=1)


def test_clearing_empties_the_book_and_its_file(clock, tmp_path):
    file = tmp_path / "lessons.json"
    book = LessonBook(file, clock)
    book.record("Stay close to me.", "Yanımdan ayrılma.")
    book.clear()
    assert book.lines() == []
    assert not file.exists()
    assert LessonBook(file, clock).tally().lines == 0


def test_a_broken_file_starts_an_empty_book(clock, tmp_path):
    file = tmp_path / "lessons.json"
    file.write_text("{not json", encoding="utf-8")
    assert LessonBook(file, clock).tally() == Tally(0, 0, 0)


def test_the_file_tells_anki_how_to_read_it():
    lines = anki_file([Card("leaving", "ayrılmak", "The ship is leaving without us.", "Gemi bizsiz gidiyor.")]).split("\n")
    assert lines[:4] == ["#separator:tab", "#html:true", "#deck:Efelingo", "#tags:efelingo"]
    assert lines[4] == "leaving\tayrılmak<br><i>The ship is leaving without us.</i><br>Gemi bizsiz gidiyor."


def test_marks_and_tabs_in_the_texts_do_not_break_the_file():
    line = anki_file([Card("a<b", "x\ty", "Tom & Jerry\nrun", "")]).split("\n")[4]
    assert line == "a&lt;b\tx y<br><i>Tom &amp; Jerry run</i>"


def test_a_word_without_an_example_has_only_its_meaning():
    assert anki_file([Card("ship", "gemi", "", "")]).split("\n")[4] == "ship\tgemi"
