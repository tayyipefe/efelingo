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


# with the English teacher (Gemini) ------------------------------------------------------------
from altyazitr.lessons import Sense  # noqa: E402
from altyazitr.private import PrivateWords  # noqa: E402
from altyazitr.teacher import Study, TeacherRefused  # noqa: E402


class FakeTeacher:
    def __init__(self, fail: Exception | None = None):
        self.asked, self.fail = [], fail

    def teach(self, lessons):
        self.asked.append([l.english for l in lessons])
        if self.fail:
            raise self.fail
        return [Study("Gemi bizsiz gidiyor.", {"ship": Sense("gemi", "ship", "isim"),
                                               "leaving": Sense("gitmek", "leave", "fiil", "-ing hâli: süren iş")})
                if "ship" in l.keys else None for l in lessons]


def taught(book, teacher, private=(), translate=lambda text: "x"):
    told = []
    meanings = Meanings(book, translate, lambda: told.append(True), teacher=lambda: teacher,
                        private=lambda: PrivateWords(list(private)), run=lambda work: work(), sleep=lambda s: None)
    return meanings, told


def test_with_the_teacher_a_words_line_goes_to_it_and_its_answer_is_kept():
    book, teacher = book_with_ship(), FakeTeacher()
    asked = []
    meanings, told = taught(book, teacher, translate=lambda text: asked.append(text) or "x")
    assert meanings.source() == "teacher"
    meanings.want(["ship", "leaving"])
    assert teacher.asked == [["The ship is leaving."]]
    line = book.lines()[0]
    assert line.checked and line.turkish == "Gemi bizsiz gidiyor."
    assert book.sense(line, "leaving") == Sense("gitmek", "leave", "fiil", "-ing hâli: süren iş")
    assert asked == []                  # the computer was not asked
    assert told and not meanings.teaching


def test_a_line_the_teacher_read_is_not_asked_again():
    book, teacher = book_with_ship(), FakeTeacher()
    meanings, _ = taught(book, teacher)
    meanings.want(["ship"])
    meanings.want(["ship", "leaving"])
    meanings.study(book.lines())
    assert len(teacher.asked) == 1


def test_when_the_teacher_fails_the_computer_looks_the_words_up_and_the_teacher_rests():
    book, teacher = book_with_ship(), FakeTeacher(TeacherRefused(429))
    meanings, _ = taught(book, teacher, translate=lambda text: {"ship.": "Gemi.", "leaving.": "Ayrılma."}[text])
    meanings.want(["ship", "leaving"])
    assert book.meaning("ship") == "gemi"
    assert not book.lines()[0].checked
    assert meanings.source() == "away"
    meanings.want(["ship"])
    assert len(teacher.asked) == 1      # while it rests it is not asked


def test_a_line_with_a_private_name_never_goes_to_the_teacher():
    book, teacher = LessonBook(None), FakeTeacher()
    book.record("Tell Cere the ship is ready.", "Cere'ye gemi hazır de.")
    meanings, _ = taught(book, teacher, private=["Cere"], translate=lambda text: "Gemi.")
    meanings.want(["ship", "ready"])
    meanings.study(book.lines())
    assert teacher.asked == []
    assert book.meaning("ship") == "gemi"


def test_a_line_the_teacher_did_not_understand_is_looked_up_on_the_computer():
    book, teacher = LessonBook(None), FakeTeacher()
    book.record("Trust the force.", "Güce güven.")
    meanings, _ = taught(book, teacher, translate=lambda text: {"trust.": "Güven.", "force.": "Kuvvet."}[text])
    meanings.study(book.lines())
    assert teacher.asked == [["Trust the force."]]
    assert book.meaning("force") == "kuvvet"


def test_without_a_teacher_the_lines_words_are_looked_up_on_the_computer():
    book = book_with_ship()
    meanings, _ = taught(book, None, translate=lambda text: "Gemi.")
    assert meanings.source() == "computer"
    meanings.study(book.lines())
    assert book.meaning("ship") == "gemi"


def test_a_name_made_private_while_its_line_waits_keeps_the_line_from_the_teacher():
    book, teacher = LessonBook(None), FakeTeacher()
    book.record("Tell Cere the ship is ready.", "Cere'ye gemi hazır de.")
    private, later = [], []
    meanings = Meanings(book, lambda text: "Gemi.", lambda: None, teacher=lambda: teacher,
                        private=lambda: PrivateWords(list(private)), run=later.append, sleep=lambda s: None)
    meanings.want(["ship"])
    private.append("Cere")              # made private before the teacher's turn came
    while later:
        later.pop(0)()
    assert teacher.asked == []
    assert book.meaning("ship") == "gemi"
