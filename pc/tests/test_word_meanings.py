# SPDX-License-Identifier: AGPL-3.0-only
"""The Turkish of the words of the lesson book, from the translator inside the computer."""
import threading

from altyazitr.lessons import LessonBook
from altyazitr.word_meanings import Meanings, clean_meaning


def test_a_word_said_again_and_again_is_said_once():
    assert clean_meaning("köprü köprü köprü köprü") == "köprü"
    assert clean_meaning("Köprü.") == "Köprü"


def test_a_long_answer_keeps_its_first_three_words():
    assert clean_meaning("bir iki üç dört beş") == "bir iki üç"


def book_with_ship() -> LessonBook:
    book = LessonBook(None)
    book.record("The ship is leaving.", "Gemi gidiyor.")
    return book


def test_each_word_is_asked_alone_with_a_full_stop_and_kept_in_the_book():
    asked = []

    def translate(text: str) -> str:
        asked.append(text)
        return {"ship.": "Gemi.", "leaving.": "ayrıl ayrıl."}[text]

    book, told = book_with_ship(), []
    Meanings(book, translate, lambda: told.append(True)).look_up(["ship", "leaving"])
    assert asked == ["ship.", "leaving."]
    assert (book.meaning("ship"), book.meaning("leaving")) == ("gemi", "ayrıl")
    assert told


def test_a_word_the_translator_fails_on_is_asked_again_later():
    def broken(text: str) -> str:
        raise RuntimeError("no model")

    book = book_with_ship()
    meanings = Meanings(book, broken, lambda: None)
    meanings.look_up(["ship"])
    assert book.meaning("ship") is None
    assert book.missing(["ship"]) == ["ship"]
    assert meanings.waiting(["ship"]) == ["ship"]


def test_after_a_failure_the_words_still_in_line_are_asked_again_later():
    book = LessonBook(None)
    for n in range(25):                   # more words than one turn of the thread asks
        book.record(f"Remember blo{chr(97 + n)}k carefully.", f"Hatırla {n}.")
    words = book.undefined(100)
    assert len(words) == 27

    def broken(text: str) -> str:
        raise RuntimeError("no model")

    meanings = Meanings(book, broken, lambda: None)
    meanings.want(words)
    for _ in range(300):
        if not meanings.busy():
            break
        threading.Event().wait(0.01)
    assert meanings.waiting(words) == words


def test_words_already_known_or_waiting_are_not_asked_twice():
    book = book_with_ship()
    book.define("ship", "gemi")
    meanings = Meanings(book, lambda text: "x", lambda: None)
    assert meanings.waiting(["ship", "leaving"]) == ["leaving"]
    assert meanings.waiting(["leaving"]) == []
