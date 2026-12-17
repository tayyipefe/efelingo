# SPDX-License-Identifier: AGPL-3.0-only
from altyazitr.talk_context import MOST_CHARS, MOST_LINES, TalkContext, with_context


def test_only_the_newest_lines_are_kept():
    context = TalkContext()
    for n in range(MOST_LINES + 3):
        context.add(f"This is line number {n}.")
    assert context.lines() == [f"This is line number {n}." for n in range(3, MOST_LINES + 3)]


def test_a_line_said_again_is_kept_once():
    context = TalkContext()
    context.add("We need to find the boat.")
    context.add("Where is it?")
    context.add("We need to  find the boat!")
    assert context.lines() == ["Where is it?", "We need to  find the boat!"]


def test_the_line_being_translated_is_not_its_own_context():
    context = TalkContext()
    context.add("Where is it?")
    context.add("We need to find the boat.")
    assert context.lines(leaving=["We need to find the boat."]) == ["Where is it?"]


def test_noise_and_single_words_are_not_context():
    context = TalkContext()
    for noise in ("", "  ", "OK", "[X]", "~~ ## ~~", "12/40"):
        context.add(noise)
    assert context.lines() == []


def test_the_context_has_a_size_limit():
    context = TalkContext()
    for n in range(MOST_LINES):
        context.add(f"Line {n} " + "word " * 80)
    assert sum(len(line) for line in context.lines()) <= MOST_CHARS
    assert context.lines()           # the newest still fits


def test_a_new_game_starts_without_context():
    context = TalkContext()
    context.add("We need to find the boat.")
    context.clear()
    assert context.lines() == []


def test_the_question_names_the_context_and_the_line_apart():
    question = with_context("Where is it?", ["We need to find the boat."])
    assert question.endswith("Çevrilecek satır:\nWhere is it?")
    assert "- We need to find the boat." in question and "çevirme" in question
    assert with_context("Where is it?", []) == "Where is it?"


def test_a_line_that_grew_replaces_its_beginning():
    context = TalkContext()
    context.add("We need to")
    context.add("We need to find the boat.")
    assert context.lines() == ["We need to find the boat."]
