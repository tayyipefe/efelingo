"""Talks come whole, stay as long as their English stayed, and none is lost."""
import pytest

from altyazitr.captions import Answer, Line
from altyazitr.screen_text import Block
from altyazitr.speech import (CATCH_UP, FORCED, GONE, PATIENCE, SHORTEST, Conversation,
                              same_reading)

SIZE = (1920, 1080)
ROUND = 0.1


class Game:
    """Feeds a conversation with what stands on the screen and answers what is asked."""

    def __init__(self, answers=True, wait=0.3):
        self.talk, self.now, self.answers, self.wait = Conversation(), 100.0, answers, wait
        self.asked, self.coming, self.seen, self._ids, self._lines = [], [], [], 0, {}

    def line(self, text, y=900, x=None, **more):
        key = (text, y, x)
        if key not in self._lines:
            self._ids += 1
            wide = 16 * len(text)
            left = 960 - wide / 2 if x is None else x
            self._lines[key] = Line(self._ids, Block(text, (left, y, wide, 34), line_height=34),
                                    None, steady=True, **more)
        return self._lines[key]

    def forget(self, *texts):
        self._lines = {k: v for k, v in self._lines.items() if k[0] not in texts}

    def run(self, seconds, *lines):
        end = self.now + seconds
        while self.now < end - 1e-6:
            self.now += ROUND
            now = [self.line(*x) if isinstance(x, tuple) else self.line(x) if isinstance(x, str)
                   else x for x in lines]
            for one in now:
                one.reads += 1
            self.talk.feed(now, self.now, SIZE)
            for speech in self.talk.to_ask(self.now):
                self.asked.append(speech.text)
                self.coming.append((self.now + self.wait, speech, speech.version))
            for at, speech, version in list(self.coming):
                if self.answers and at <= self.now:
                    self.coming.remove((at, speech, version))
                    speech.take(Answer("TR " + speech.text, False, self.now), version)
            shown = self.talk.show(self.now)
            self.seen.append((round(self.now - 100, 2), shown.answer.text if shown else ""))
        return self

    def times(self):
        """(text, from, to) of everything that was shown, in order."""
        found = []
        for at, text in self.seen:
            if text and found and found[-1][0] == text and at - found[-1][2] < 2 * ROUND + 0.01:
                found[-1][2] = at
            elif text:
                found.append([text, at, at])
        return [(t, a, b) for t, a, b in found]

    def texts(self):
        return [t for t, _, _ in self.times()]


A, B = "BODE - We should keep moving, Cal.", "CAL - I know, they are close behind us."


# whole sentences ---------------------------------------------------------------------
def test_nothing_is_shown_before_the_sentence_is_whole():
    game = Game()
    grown = []
    for part in ("BODE - We should", "BODE - We should keep", A):
        line = game.line(part)
        line.ancestors = frozenset(x.id for x in grown)
        grown.append(line)
        game.run(0.2, line)
    game.run(2.0, grown[-1])
    assert game.texts() == ["TR " + A] and game.asked == [A]


def test_lines_being_typed_are_waited_for():
    game = Game()
    line = game.line(A, typed=True)
    game.run(1.5, line)
    assert game.asked == [] and game.texts() == []
    line.typed = False
    game.run(1.0, line)
    assert game.texts() == ["TR " + A]


def test_two_lines_of_one_subtitle_are_one_sentence():
    game = Game().run(2.0, ("BODE - Every time we're here, I have my", 860), ("doubts about this.", 904))
    assert game.asked == ["BODE - Every time we're here, I have my doubts about this."]
    assert len(game.texts()) == 1


def test_speaker_and_sentence_read_apart_are_one():
    game = Game().run(2.0, ("BODE -", 900, 640), ("Let's not keep them waiting.", 900, 780))
    assert game.asked == ["BODE - Let's not keep them waiting."]


def test_second_line_found_a_little_later_is_not_a_second_sentence():
    game = Game().run(0.3, ("doubts about this old place.", 904))
    game.run(2.0, ("BODE - Every time we're here, I have my", 860), ("doubts about this old place.", 904))
    assert game.texts() == ["TR BODE - Every time we're here, I have my doubts about this old place."]


def test_second_line_found_late_still_belongs_to_a_sentence_that_was_not_asked():
    game = Game()
    first = game.line("BODE - If we can reach the lift before they", 860, typed=True)
    game.run(1.4, first)
    first.typed = False
    game.run(2.0, first, ("we might still make it out of here.", 904))
    assert game.texts() == ["TR BODE - If we can reach the lift before they we might still make it "
                            "out of here."]


def test_an_old_sentence_does_not_come_back_between_two_others():
    game = Game(wait=0.2)
    top = ("I could not help overhearing one of your", 860)
    game.run(2.5, top)
    game.wait = 3.0
    game.run(6.0, top, ("guests mention something called chips.", 904))
    names = [t for t, _, _ in game.times()]
    assert names == ["TR I could not help overhearing one of your",
                     "TR guests mention something called chips."]


def test_a_shown_text_never_changes():
    game = Game().run(1.5, A)
    game.line(A).block = Block("BODE - We shou1d keep m0ving, Cal", game.line(A).block.box, line_height=34)
    game.run(1.5, A)
    assert game.texts() == ["TR " + A] and len(game.asked) == 1


def test_same_sentence_read_again_under_another_number_is_not_shown_twice():
    game = Game().run(1.5, A).run(0.3)
    game.forget(A)
    game.run(1.2, "BODE - We should keep movlng, Cal.").run(4.0)
    assert game.texts() == ["TR " + A]


def test_a_text_that_never_stands_still_is_translated_anyway():
    game = Game()
    line = game.line(A, typed=True)
    game.run(FORCED + 1.0, line)
    assert game.texts() == ["TR " + A]


@pytest.mark.parametrize("one, two, same", [
    ("CAL - We met them over there.", "CAL - We lost them over there.", False),
    ("CAL - We met them over there.", "CAL - We rnet thern over there.", True),
    ("BODE - Let's not keep them waiting.", "Let's not keep them waiting.", True),
    ("Let's not keep them", "BODE - Let's not keep them waiting.", True),
    ("CAL - Go left at the gate!", "CAL - Go right at the gate!", False),
    ("CAL - Copy that.", "BODE - Copy that.", False),
    ("CAL - I can see two of them.", "CAL - I can see five of them.", False)])
def test_two_readings_or_two_sentences(one, two, same):
    assert same_reading(one, two) is same and same_reading(two, one) is same


# how long ------------------------------------------------------------------------------
@pytest.mark.parametrize("seconds", [1.5, 3.0, 5.0])
def test_turkish_stays_as_long_as_the_english_did(seconds):
    game = Game().run(seconds, A).run(0.1, B).run(3.0, B).run(8.0)
    text, start, end = game.times()[0]
    assert text == "TR " + A and end - start == pytest.approx(seconds, abs=0.35)


def test_new_english_does_not_close_the_turkish():
    game = Game().run(2.0, A).run(0.2, B)
    assert game.seen[-1][1] == "TR " + A


def test_turkish_follow_each_other_in_order_without_overlapping():
    game = Game().run(2.0, A).run(2.0, B).run(1.5, "CAL - Good.").run(8.0)
    assert game.texts() == ["TR " + A, "TR " + B, "TR CAL - Good."]
    times = game.times()
    assert all(one[2] < two[1] for one, two in zip(times, times[1:]))


def test_turkish_stays_while_the_english_stays():
    game = Game().run(9.0, A)
    assert game.seen[-1][1] == "TR " + A


def test_turkish_goes_after_its_time_when_nothing_follows():
    game = Game().run(2.0, A).run(6.0)
    assert game.seen[-1][1] == ""


def test_short_english_can_still_be_read():
    game = Game().run(0.5, "BODE - Behind you, Cal, look out!").run(5.0)
    text, start, end = game.times()[0]
    assert end - start >= SHORTEST - ROUND


def test_delay_does_not_grow_in_a_normal_conversation():
    game = Game(wait=0.8)
    for what in ("bridge", "river", "village", "engine", "captain", "window", "mountain", "droid",
                 "signal", "garden"):
        game.run(2.2, f"CAL - Look at the {what} over there.")
        game.run(0.2)
    game.run(5.0)
    times = game.times()
    assert len(times) == 10
    assert times[-1][1] - 9 * 2.4 < 2.5


# nothing is lost ---------------------------------------------------------------------------
def test_english_that_goes_before_it_was_asked_is_translated():
    game = Game().run(0.3, A).run(5.0)
    assert game.texts() == ["TR " + A]


def test_every_sentence_of_a_fast_talk_is_shown():
    game = Game(wait=1.5)
    said = [f"CAL - We {word} them over there." for word in
            ("met", "lost", "heard", "found", "warned", "followed")]
    for text in said:
        game.run(1.0, text)
    game.run(20.0)
    assert game.texts() == ["TR " + t for t in said]


def test_a_long_queue_is_shown_faster_but_whole():
    game = Game(answers=False)
    said = [f"CAL - We {word} them over there." for word in ("met", "lost", "heard")]
    for text in said:
        game.run(4.0, text)
    game.answers = True
    game.run(20.0)
    assert game.texts() == ["TR " + t for t in said]
    first = game.times()[0]
    assert first[2] - first[1] < 4.0 and CATCH_UP < 12


def test_a_talk_without_any_answer_does_not_hold_up_the_rest_for_ever():
    game = Game(answers=False).run(2.0, A)
    stuck = list(game.coming)
    game.coming.clear()
    game.answers = True
    game.run(2.0, B).run(PATIENCE + 4.0)
    assert stuck and game.texts() == ["TR " + B]


def test_empty_answer_is_skipped():
    game = Game(answers=False).run(1.0, A)
    _, speech, version = game.coming.pop()
    speech.take(Answer("", False, game.now), version)
    game.answers = True
    game.run(2.0, B).run(2.0)
    assert game.texts() == ["TR " + B]


def test_overdue_talks_are_named_once_for_every_step():
    game = Game(answers=False).run(1.0, A)
    speech = game.coming[0][1]
    assert game.talk.overdue(game.now + 2.0) == [speech]
    assert speech.help == 1 and game.talk.overdue(game.now + 2.1) == []
    assert game.talk.overdue(game.now + 6.0) == [speech] and speech.help == 2
    assert game.talk.overdue(game.now + 9.0) == []


# several lines, rolling, places -----------------------------------------------------------
def test_rolling_lines_are_shown_one_after_another():
    game = Game().run(2.5, ("I could not help overhearing one of your", 860))
    game.run(2.5, ("I could not help overhearing one of your", 860), ("guests mention something called chips.", 904))
    game.run(6.0)
    assert game.texts() == ["TR I could not help overhearing one of your",
                            "TR guests mention something called chips."]


def test_menus_are_no_talk():
    game = Game()
    line = game.line("Find the hidden map", 120, 100)
    assert game.talk.feed([line], 1.0, SIZE) == set()
    assert game.talk.feed([game.line(A)], 1.1, SIZE) == {game.line(A).id}


def test_noise_seen_once_is_no_talk():
    game = Game()
    line = game.line("id o- xq vv bl.", 900)
    line.block = Block(line.block.text, line.block.box, line_height=34, sure=False)
    game.run(0.1, line).run(3.0)
    assert game.asked == []


def test_english_first_waits_for_the_turkish():
    talk = Game(wait=0.1)
    talk.talk.first_wait = 2.0
    talk.run(1.8, A)
    assert talk.texts() == []
    talk.run(1.0, A)
    assert talk.texts() == ["TR " + A]


def test_lost_for_a_moment_is_not_gone():
    game = Game().run(1.0, A).run(GONE - 0.2).run(2.0, A)
    assert game.texts() == ["TR " + A] and game.seen[-1][1]


def test_time_counts_from_the_first_look_at_the_line():
    """A line that was first taken for a menu text was on the screen all the same."""
    game = Game()
    line = game.line(A)
    line.first_at = game.now - 1.5
    game.run(1.0, line)
    assert game.talk.on_screen()[0].born == pytest.approx(game.now - 2.5)


def test_busy_until_everything_was_shown():
    game = Game().run(1.0, A)
    assert game.talk.busy
    game.run(6.0)
    assert not game.talk.busy
