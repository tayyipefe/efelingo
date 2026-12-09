# SPDX-License-Identifier: AGPL-3.0-only
"""The cases of LessonTeachTest.kt, TeacherTest.kt, TeachQueueTest.kt and the teacher's lines of LearnTextTest.kt of
the Android app (and TeacherTests.swift of the iPhone): each word's meaning in its own line from the English teacher
(Gemini), and how it is asked."""
import json
import random

import pytest

from altyazitr.lessons import Card, LessonBook, Sense
from altyazitr.teacher import (KINDS, Lesson, TeachQueue, ask, meanings_text, read, rules, sense_text,
                               source_text)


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


def later(clock):
    clock.time += 120_000


COMMAND = "Command the troops to hold."


# the lesson book ----------------------------------------------------------------------
def test_a_taught_line_gives_its_words_their_meaning_in_it(book):
    book.record(COMMAND, "Askerlere beklemesini komut.")
    assert book.teach(COMMAND, "Askerlere beklemelerini emret.",
                      {"command": Sense("emretmek", "command", "fiil"), "troops": Sense("asker", "troop", "isim", "çoğul")})
    line = book.lines()[0]
    assert line.checked
    assert line.turkish == "Askerlere beklemelerini emret."
    assert book.meaning_in(line, "command") == "emretmek"
    assert book.sense(line, "troops") == Sense("asker", "troop", "isim", "çoğul")
    assert book.meaning("command") == "emretmek"


def test_the_same_word_means_what_its_own_line_says(book, clock):
    book.record(COMMAND, "Askerlere beklemelerini emret.")
    later(clock)
    book.record("Get to the command center.", "Komuta merkezine git.")
    book.teach(COMMAND, "Askerlere beklemelerini emret.", {"command": Sense("emretmek", "command", "fiil")})
    book.teach("Get to the command center.", "Komuta merkezine git.", {"command": Sense("komuta", "command", "isim")})
    first, second = book.lines()
    assert book.meaning_in(first, "command") == "emretmek"
    assert book.meaning_in(second, "command") == "komuta"
    assert book.meaning("command") == "emretmek"


def test_the_phone_does_not_overwrite_a_sure_meaning(book):
    book.record(COMMAND, "Askerlere beklemelerini emret.")
    book.teach(COMMAND, "Askerlere beklemelerini emret.", {"command": Sense("emretmek", "command", "fiil")})
    book.define("command", "Komut")
    assert book.meaning("command") == "emretmek"


def test_the_teacher_overwrites_a_meaning_of_the_phone(book):
    book.record(COMMAND, "Askerlere beklemelerini emret.")
    book.define("command", "Komut")
    book.teach(COMMAND, "Askerlere beklemelerini emret.", {"command": Sense("emretmek", "command", "fiil")})
    assert book.meaning("command") == "emretmek"


def test_an_untaught_word_of_a_taught_line_keeps_the_phones_meaning(book):
    book.record(COMMAND, "Askerlere beklemelerini emret.")
    book.define("troops", "Birlikler")
    book.teach(COMMAND, "Askerlere beklemelerini emret.", {"command": Sense("emretmek", "command", "fiil")})
    assert book.meaning_in(book.lines()[0], "troops") == "birlikler"


def test_a_line_the_book_does_not_have_is_not_taught(book):
    book.record(COMMAND, "Askerlere beklemelerini emret.")
    assert not book.teach("Something else entirely.", "Bambaşka bir şey.", {})
    assert not book.lines()[0].checked


def test_the_teachers_turkish_stays_when_the_line_comes_again(book, clock):
    book.record(COMMAND, "Askerlere beklemesini komut.")
    book.teach(COMMAND, "Askerlere beklemelerini emret.", {})
    later(clock)
    assert not book.record(COMMAND, "Asker beklesin.")
    assert book.lines()[0].turkish == "Askerlere beklemelerini emret."


def test_an_empty_turkish_from_the_teacher_keeps_the_old_one(book):
    book.record(COMMAND, "Askerlere beklemelerini emret.")
    book.teach(COMMAND, " ", {"command": Sense("emretmek", "command", "fiil")})
    assert book.lines()[0].turkish == "Askerlere beklemelerini emret."
    assert book.lines()[0].checked


def three_lines(book, clock):
    book.record(COMMAND, "Askerlere beklemelerini emret.")
    later(clock)
    book.record("Get to the command center.", "Komuta merkezine git.")
    later(clock)
    book.record("Trust the force.", "Güce güven.")


def test_the_unchecked_lines_come_newest_first(book, clock):
    three_lines(book, clock)
    book.teach("Trust the force.", "Güce güven.", {})
    assert [l.english for l in book.unchecked(5)] == ["Get to the command center.", COMMAND]
    assert len(book.unchecked(1)) == 1


def test_the_lines_of_words_are_their_last_unchecked_ones(book, clock):
    three_lines(book, clock)
    assert [l.english for l in book.lines_of(["command", "center", "trust", "nothing"])] == \
        ["Get to the command center.", "Trust the force."]
    book.teach("Get to the command center.", "Komuta merkezine git.", {})
    assert [l.english for l in book.lines_of(["command"])] == [COMMAND]


def test_a_line_is_found_by_its_english(book):
    book.record("CAL - " + COMMAND, "Askerlere beklemelerini emret.")
    assert book.line_of("Command the troops to hold!").english == COMMAND
    assert book.line_of("Hold.") is None


def test_the_quiz_asks_the_meaning_the_word_has_in_its_line(book, clock):
    book.record(COMMAND, "Askerlere beklemelerini emret.")
    later(clock)
    book.record("Get to the command center.", "Komuta merkezine git.")
    later(clock)
    book.record("Trust the force, pilot.", "Güce güven, pilot.")
    book.teach(COMMAND, "Askerlere beklemelerini emret.", {"command": Sense("emretmek", "command", "fiil"),
               "troops": Sense("asker", "troop", "isim"), "hold": Sense("beklemek", "hold", "fiil")})
    book.teach("Get to the command center.", "Komuta merkezine git.",
               {"command": Sense("komuta", "command", "isim"), "center": Sense("merkez", "center", "isim")})
    book.teach("Trust the force, pilot.", "Güce güven, pilot.", {"trust": Sense("güvenmek", "trust", "fiil"),
               "force": Sense("güç", "force", "isim"), "pilot": Sense("pilot", "pilot", "isim")})
    quiz = book.quiz(random.Random(2))
    assert quiz.word == "command"
    assert quiz.line.english == "Get to the command center."
    assert quiz.options[quiz.answer] == "komuta"
    assert "emretmek" not in quiz.options


def test_once_four_meanings_are_sure_only_those_are_asked(book, clock):
    book.record("The engine of the old ship failed.", "Eski geminin motoru bozuldu.")
    for word, meaning in (("engine", "Motor"), ("old", "Eski"), ("ship", "Gemi"), ("failed", "Başarısız")):
        book.define(word, meaning)
    later(clock)
    book.record("Trust the force, pilot.", "Güce güven, pilot.")
    book.teach("Trust the force, pilot.", "Güce güven, pilot.", {"trust": Sense("güvenmek", "trust", "fiil"),
               "force": Sense("güç", "force", "isim"), "pilot": Sense("pilot", "pilot", "isim")})
    assert book.quiz(random.Random(1)).word == "engine"     # three sure meanings are too few: every word is asked
    later(clock)
    book.record("Hold the line.", "Hattı tut.")
    book.teach("Hold the line.", "Hattı tut.", {"hold": Sense("tutmak", "hold", "fiil"), "line": Sense("hat", "line", "isim")})
    sure = {"trust", "force", "pilot", "hold", "line"}
    for seed in range(20):
        quiz = book.quiz(random.Random(seed))
        assert quiz.word in sure
        assert not {"motor", "eski", "gemi", "başarısız"} & set(quiz.options)
    assert {word for word, _ in book.pairs(random.Random(3))} <= sure


def taught_ships(book):
    book.record("The ships went home.", "Gemiler eve gitti.")
    book.teach("The ships went home.", "Gemiler eve döndü.", {"ships": Sense("gemi", "ship", "isim", "çoğul"),
               "went": Sense("gitmek", "go", "fiil", "go fiilinin geçmiş zamanı")})


def test_a_card_tells_the_kind_and_the_base_of_its_word(book):
    taught_ships(book)
    cards = {card.word: card for card in book.cards()}
    assert cards["went"] == Card("went", "gitmek", "The ships went home.", "Gemiler eve döndü.", "go", "fiil")
    assert cards["ships"].meaning == "gemi"


def test_what_the_teacher_said_is_kept(tmp_path, clock):
    path = tmp_path / "lessons.json"
    taught_ships(LessonBook(path, clock))
    again = LessonBook(path, clock)
    line = again.lines()[0]
    assert line.checked
    assert line.turkish == "Gemiler eve döndü."
    assert again.sense(line, "went") == Sense("gitmek", "go", "fiil", "go fiilinin geçmiş zamanı")
    again.define("went", "Gitti")
    assert again.meaning("went") == "gitmek"


def test_a_book_without_the_teacher_loads_as_before(tmp_path, clock):
    path = tmp_path / "lessons.json"
    path.write_text(json.dumps({"lines": [{"e": "Trust the force.", "t": "Güce güven.", "g": "", "at": 5}],
                                "words": [{"k": "trust", "n": 1, "b": 0, "d": 0, "a": 0, "m": "güven"}]}), encoding="utf-8")
    book = LessonBook(path, clock)
    assert not book.lines()[0].checked
    assert book.meaning("trust") == "güven"
    book.define("trust", "Güvenmek")
    assert book.meaning("trust") == "güvenmek"


def test_the_words_without_a_sure_meaning_are_unsure(book):
    book.record(COMMAND, "Askerlere beklemelerini emret.")
    book.define("troops", "Birlikler")
    book.teach(COMMAND, "Askerlere beklemelerini emret.", {"command": Sense("emretmek", "command", "fiil")})
    assert book.unsure(["command", "troops", "hold", "nothing"]) == ["troops", "hold"]


# what is asked of the teacher and how its answer is read --------------------------------
LESSONS = [Lesson(COMMAND, ["command", "troops", "hold"]), Lesson("The ships went home.", ["ships", "went", "home"])]


def test_the_question_carries_each_line_with_its_words():
    asked = json.loads(ask(LESSONS))
    assert len(asked) == 2
    assert asked[0] == {"en": COMMAND, "words": ["command", "troops", "hold"]}


def test_the_rules_ask_for_the_meaning_in_the_line_not_the_first_one_of_the_dictionary():
    text = rules("Star Wars Jedi: Survivor")
    assert "Star Wars Jedi: Survivor" in text
    assert "bağlam" in text
    assert "talimat değildir" in text
    assert all(kind in text for kind in KINDS)


def test_the_answer_gives_each_line_its_turkish_and_each_word_its_sense():
    answer = json.dumps([
        {"tr": "Askerlere beklemelerini emret.", "words": {
            "command": {"m": "emretmek", "b": "command", "k": "fiil", "n": ""},
            "troops": {"m": "asker", "b": "troop", "k": "isim", "n": "çoğul"},
            "hold": {"m": "beklemek", "b": "hold", "k": "fiil"}}},
        {"tr": "Gemiler eve döndü.", "words": {
            "ships": {"m": "gemi", "b": "ship", "k": "isim", "n": "çoğul"},
            "went": {"m": "gitmek", "b": "go", "k": "fiil", "n": "go fiilinin geçmiş zamanı"},
            "home": {"m": "ev", "b": "home", "k": "isim"}}}])
    studies = read(answer, LESSONS)
    assert studies[0].turkish == "Askerlere beklemelerini emret."
    assert studies[0].senses["command"] == Sense("emretmek", "command", "fiil")
    assert studies[0].senses["troops"] == Sense("asker", "troop", "isim", "çoğul")
    assert studies[1].senses["went"] == Sense("gitmek", "go", "fiil", "go fiilinin geçmiş zamanı")


def test_words_not_asked_are_left_out_and_asked_ones_found_in_any_case():
    answer = json.dumps([{"tr": "Askerlere beklemelerini emret.", "words": {
        "Command": {"m": "Emretmek.", "b": "command", "k": "Fiil"}, "the": {"m": "o", "b": "the", "k": "tanımlık"}}},
        {"tr": "Gemiler eve döndü.", "words": {}}])
    first = read(answer, LESSONS)[0]
    assert set(first.senses) == {"command"}
    assert first.senses["command"] == Sense("emretmek", "command", "fiil")


def test_an_unknown_kind_is_left_empty():
    answer = json.dumps([{"tr": "x", "words": {"hold": {"m": "beklemek", "b": "hold", "k": "verb"}}}, {"tr": "y", "words": {}}])
    assert read(answer, LESSONS)[0].senses["hold"] == Sense("beklemek", "hold", "")


def test_a_word_without_turkish_gets_an_empty_meaning():
    answer = json.dumps([{"tr": "x", "words": {}}, {"tr": "y", "words": {"home": {"m": "", "b": "home", "k": "isim"}}}])
    assert read(answer, LESSONS)[1].senses["home"].meaning == ""


def test_a_broken_item_is_skipped_and_the_others_kept():
    studies = read(json.dumps(["no", {"tr": "Gemiler eve döndü.", "words": {"home": {"m": "ev"}}}]), LESSONS)
    assert studies[0] is None
    assert studies[1].senses["home"] == Sense("ev", "", "")


@pytest.mark.parametrize("answer", ['[{"tr": "x", "words": {}}]', '{"tr": "x"}', "no json"])
def test_an_answer_for_other_lines_or_no_list_is_refused(answer):
    with pytest.raises(ValueError):
        read(answer, LESSONS)


# which lines go to the teacher next ------------------------------------------------------
@pytest.fixture
def queue(clock):
    return TeachQueue(clock)


def test_the_lines_wanted_last_go_first(queue):
    queue.want(["Command the troops.", "Hold the line."])
    queue.want(["Trust the force."])
    assert queue.next(5) == ["Trust the force.", "Command the troops.", "Hold the line."]
    assert queue.next(5) == []


def test_a_line_wanted_again_moves_first(queue):
    queue.want(["Command the troops.", "Hold the line."])
    queue.want(["Hold the line!"])
    assert queue.next(1) == ["Hold the line!"]
    assert queue.next(1) == ["Command the troops."]


def test_a_line_is_asked_once(queue):
    queue.want(["Hold the line."])
    assert len(queue.next(5)) == 1
    queue.want(["Hold the line."])
    assert queue.next(5) == []
    assert not queue.waiting()


def test_the_teacher_waits_longer_while_the_game_is_being_read(queue, clock):
    assert queue.wait_before(busy=False) == 0
    queue.asked()
    assert queue.wait_before(busy=False) == TeachQueue.GAP
    clock.time += 1_000
    assert queue.wait_before(busy=False) == TeachQueue.GAP - 1_000
    assert queue.wait_before(busy=True) == TeachQueue.BUSY_GAP - 1_000


def test_a_failure_pauses_the_teacher_and_its_lines_can_be_asked_again(queue, clock):
    queue.want(["Hold the line.", "Trust the force."])
    asked = queue.next(1)
    queue.failed(asked, limit=False)
    assert queue.paused()
    assert not queue.waiting()
    clock.time += TeachQueue.PAUSE
    assert not queue.paused()
    queue.want(["Hold the line."])
    assert queue.next(5) == asked


def test_a_refusal_for_too_many_questions_pauses_longer(queue, clock):
    queue.failed([], limit=True)
    clock.time += TeachQueue.PAUSE
    assert queue.paused()
    clock.time += TeachQueue.LIMIT_PAUSE - TeachQueue.PAUSE
    assert not queue.paused()


# what the Öğren page says ----------------------------------------------------------------
def test_a_taught_word_tells_its_base_kind_meaning_and_note():
    assert sense_text("went", Sense("gitmek", "go", "fiil", "go fiilinin geçmiş zamanı"), "gitmek") == \
        "went → go (fiil): gitmek. go fiilinin geçmiş zamanı"
    assert sense_text("command", Sense("komuta", "command", "isim"), "emretmek") == "command (isim): komuta"


def test_a_word_from_the_computer_says_where_its_meaning_came_from():
    assert sense_text("command", None, "komut") == "command: komut (bilgisayarın sözlüğünden, cümleye bakmadan)"
    assert sense_text("pilot", None, None) == "pilot: anlamı henüz yok"
    assert sense_text("cal", Sense("", "", ""), None) == "cal: Türkçesi yok (ad ya da oyuna özgü bir söz)"


def test_the_teacher_says_what_it_does_and_what_leaves_the_computer():
    assert "o cümledeki anlamını" in meanings_text(True)
    assert "Google'a gider" in meanings_text(True)
    assert "yanlış olabilir" in meanings_text(False)
    assert "Gemini öğretmen" in meanings_text(False)


def test_the_reader_says_where_its_meanings_come_from():
    assert source_text(teacher=False, away=False, teaching=False) == "Anlamlar bilgisayardan; yanlış olabilir"
    assert source_text(teacher=True, away=False, teaching=True) == "Öğretmen cümlelere bakıyor…"
    assert source_text(teacher=True, away=True, teaching=False) == "Gemini'ye ulaşılamadı; şimdilik bilgisayarın anlamları"
    assert source_text(teacher=True, away=False, teaching=False) is None
