"""Ctrl+Alt+F: the whole screen in Turkish once."""
import time

import cv2
import numpy as np
import pytest
from PySide6.QtCore import Qt

from altyazitr import worker as worker_module
from altyazitr.cache import TranslationCache
from altyazitr.once import (CHECKS, LONGEST, OnceView, alignment, even_heights, parts,
                            room_for)
from altyazitr.private import PrivateWords
from altyazitr.screen_text import Block
from altyazitr.settings import GENERAL, complete_profile
from altyazitr.translation import TranslationService
from altyazitr.worker import SubtitleWorker

MENU = ("Start a new adventure", "Load the last game", "Change the options")
FIRST, SECOND, THIRD = MENU


class Engine:
    def __init__(self):
        self.asked, self.read = [], []

    def translate_many(self, texts):
        self.asked.append(list(texts))
        return [f"TR {text}" for text in texts]

    def read_many(self, pictures, context=()):
        self.read.append(len(pictures))
        return [("", "") for _ in pictures]

    def translate(self, text, context=()):
        return f"TR {text}"


def menu(rows=MENU, left=300, color=40, seed=None):
    if seed is None:
        picture = np.full((1080, 1920, 3), color, np.uint8)
    else:
        small = np.random.default_rng(seed).integers(20, 90, (9, 16, 3), dtype=np.uint8)
        picture = cv2.resize(small, (1920, 1080), interpolation=cv2.INTER_CUBIC)
    for number, text in enumerate(rows):
        cv2.putText(picture, text, (left, 200 + 160 * number), cv2.FONT_HERSHEY_DUPLEX, 1.5,
                    (255, 255, 255), 2, cv2.LINE_AA)
    return picture


@pytest.fixture
def make(tmp_path):
    workers, cache = [], TranslationCache(tmp_path / "cache.db")

    def build(private=None, pictures=False, **changes):
        engine = Engine()
        service = TranslationService(engine, engine, cache, pictures=pictures, private=private)
        worker = SubtitleWorker(service, complete_profile({**GENERAL, **changes}), "x")
        worker.engine, worker.shown, worker.notes = engine, [], []
        worker.whole.connect(worker.shown.append, Qt.DirectConnection)
        worker.whole_told.connect(worker.notes.append, Qt.DirectConnection)
        workers.append(worker)
        return worker
    yield build
    for worker in workers:
        worker.stop()
    cache.close()


def press(worker, picture):
    worker.toggle_whole()
    return worker.whole_step(picture, time.monotonic())


def finish(worker, picture, wanted=3, seconds=8.0):
    """Waits until that many texts are shown."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        worker.whole_step(picture, time.monotonic())
        if worker.shown and worker.shown[-1] is not None and len(worker.shown[-1]) >= wanted:
            return worker.shown[-1]
        time.sleep(0.03)
    raise AssertionError(f"nothing came: {worker.shown}, {worker.notes}")


# the key ------------------------------------------------------------------------------
def test_nothing_happens_without_the_key(make):
    worker = make()
    assert not worker.whole_step(menu(), time.monotonic())
    assert worker.shown == [] and worker.engine.asked == []


def test_key_translates_the_whole_screen_in_every_mode(make):
    for mode in ("full", "above", "cover"):
        worker = make(mode=mode, region=[0.1, 0.8, 0.9, 1.0])     # the menu is outside of it
        assert press(worker, menu())
        items = finish(worker, menu())
        assert sorted(i.text for i in items) == sorted(f"TR {t}" for t in MENU)


def test_turkish_stands_where_the_english_is(make):
    worker = make()
    press(worker, menu())
    first = min(finish(worker, menu()), key=lambda i: i.box[1])
    x, y, w, h = first.box
    assert abs(x * 1920 - 300) < 20 and abs((y + h) * 1080 - 200) < 30


def test_english_is_wiped_away_in_the_soft_style(make):
    worker = make(style="soft")
    press(worker, menu())
    assert all(i.patch is not None and i.patch_box is not None for i in finish(worker, menu()))


def test_second_press_ends_it(make):
    worker = make()
    press(worker, menu())
    finish(worker, menu())
    assert not press(worker, menu())
    assert worker.shown[-1] is None
    assert not worker.whole_step(menu(), time.monotonic())


def test_answer_after_the_end_is_not_shown(make):
    worker = make()
    press(worker, menu())
    press(worker, menu())
    time.sleep(0.5)
    assert worker.shown[-1] is None


def test_player_is_told_when_there_is_no_english(make):
    worker = make()
    assert not press(worker, menu(rows=()))
    assert len(worker.notes) == 1 and "yok" in worker.notes[0]
    assert worker.shown[-1:] in ([], [None])


def test_player_sees_that_it_works(make):
    worker = make()
    press(worker, menu())
    assert worker.notes and "çevriliyor" in worker.notes[0].lower()


def test_it_works_while_the_translation_rests(make):
    worker = make()
    worker.paused = True
    press(worker, menu())
    assert finish(worker, menu())


def test_another_engine_or_game_ends_it(make):
    worker = make()
    press(worker, menu())
    finish(worker, menu())
    worker.configure(worker._service, worker._profile)
    assert not worker.whole_step(menu(), time.monotonic())
    assert worker.shown[-1] is None


def test_a_game_that_goes_away_ends_it(make):
    worker = make()
    press(worker, menu())
    finish(worker, menu())
    worker.end_whole()
    assert worker.shown[-1] is None


def test_key_without_a_game_is_answered(make, monkeypatch):
    worker = make()
    monkeypatch.setattr(worker_module, "find_game_window", lambda title: None)
    worker.toggle_whole()
    worker.no_game_for_whole()
    assert "oyun" in worker.notes[-1].lower()
    assert not worker.whole_step(menu(), time.monotonic())


# what is sent ---------------------------------------------------------------------------
def test_only_texts_are_asked_never_the_picture(make):
    worker = make(pictures=True)
    press(worker, menu())
    finish(worker, menu())
    assert worker.engine.read == []
    assert sorted(t for part in worker.engine.asked for t in part) == sorted(MENU)


def test_private_names_are_not_asked(make):
    worker = make(private=PrivateWords(["Galadriel"]))
    rows = ("Start a new adventure", "Play as Galadriel", "Change the options")
    press(worker, menu(rows))
    finish(worker, menu(rows), wanted=2)
    assert not any("Galadriel" in t for part in worker.engine.asked for t in part)


# how long it stays ------------------------------------------------------------------------
BLOCKS = [Block(t, (300, 160 + 160 * n, w, 50), line_height=45.0)
          for n, (t, w) in enumerate(zip(MENU, (520, 440, 460)))]


def test_it_stays_while_the_screen_is_the_same():
    view = OnceView(BLOCKS, menu(), 0.0)
    for now in range(1, 10):
        assert not view.look(menu(), now)
    assert not view.over(10.0) and view.here == {0, 1, 2}


def test_it_stays_over_a_moving_background():
    view = OnceView(BLOCKS, menu(seed=1), 0.0)
    for now in range(1, 10):
        view.look(menu(seed=now + 1), now)
    assert view.here == {0, 1, 2}


def test_it_ends_when_the_screen_changes():
    view = OnceView(BLOCKS, menu(), 0.0)
    other = menu(("Something else is here", "Quite another page now"), left=340)
    for now in range(CHECKS):
        assert not view.over(now)
        view.look(other, now)
    assert view.over(CHECKS)


def test_one_wrong_look_does_not_end_it():
    view = OnceView(BLOCKS, menu(), 0.0)
    view.look(menu(rows=()), 1.0)
    view.look(menu(), 2.0)
    view.look(menu(rows=()), 3.0)
    assert not view.over(3.0) and view.here == {0, 1, 2}


def test_only_the_turkish_of_what_went_away_goes():
    view = OnceView(BLOCKS, menu(), 0.0)
    changed = menu((FIRST, SECOND))
    results = [view.look(changed, now) for now in range(1, CHECKS + 2)]
    assert results.count(True) == 1
    assert view.here == {0, 1} and not view.over(5.0)


def test_another_size_of_the_picture_ends_it():
    view = OnceView(BLOCKS, menu(), 0.0)
    view.look(menu()[:720], 1.0)
    assert view.over(1.0)


def test_it_does_not_stay_forever():
    view = OnceView(BLOCKS, menu(), 100.0)
    assert not view.over(100.0 + LONGEST - 1) and view.over(100.0 + LONGEST + 1)


# order and places ---------------------------------------------------------------------------
def test_gemini_gets_many_at_once_and_the_own_computer_few():
    texts = list(range(45))
    assert [len(p) for p in parts(texts, True)] == [20, 20, 5]
    assert max(len(p) for p in parts(texts, False)) <= 3
    assert [x for p in parts(texts, False) for x in p] == texts


def test_labels_under_each_other_start_at_the_same_place():
    assert alignment(BLOCKS[0], BLOCKS) == "left"
    alone = Block("Press any button", (800, 900, 300, 40), line_height=40.0)
    assert alignment(alone, [*BLOCKS, alone]) == "center"
    middle = [Block("a", (900 - w / 2, y, w, 40), line_height=40.0)
              for w, y in ((300, 100), (420, 180), (240, 260))]
    assert alignment(middle[0], middle) == "center"


def test_a_long_text_starts_at_the_left():
    page = Block("a b c", (300, 300, 900, 240), line_height=40.0)
    assert alignment(page, [page]) == "left"


def test_labels_of_nearly_one_length_start_at_the_left_too():
    column = [Block("a", (300, 100 + 90 * n, w, 34), line_height=34.0)
              for n, w in enumerate((360, 341, 338, 352, 355))]
    assert {alignment(b, column) for b in column} == {"left"}


def test_letters_of_one_list_have_one_size():
    """A line without g, p or y is read as a lower one."""
    heights = (32.0, 41.3, 43.3, 33.0)
    column = [Block("a", (300, 100 + 90 * n, 400, h), line_height=h)
              for n, h in enumerate(heights)]
    title = Block("QUEST LOG", (300, 20, 400, 70), line_height=70.0)
    even = even_heights([*column, title])
    assert len({b.line_height for b in even[:4]}) == 1 and 33 <= even[0].line_height <= 42
    assert even[4].line_height == 70.0
    assert [b.box for b in even] == [b.box for b in [*column, title]]


def test_turkish_may_be_wider_where_nothing_stands():
    one = Block("a", (300, 100, 300, 36), line_height=36.0)
    under = Block("b", (300, 200, 320, 36), line_height=36.0)
    beside = Block("c", (760, 104, 300, 36), line_height=36.0)
    assert room_for(one, [one, under], "left", 1920) == (300, 100, 480, 36)
    x, y, w, h = room_for(one, [one, under, beside], "left", 1920)
    assert x == 300 and 300 < x + w < 760 - 20
    x, y, w, h = room_for(one, [one], "center", 1920)
    assert abs(x + w / 2 - 450) < 1 and w > 400


def test_wider_place_stays_on_the_picture():
    last = Block("a", (1700, 100, 200, 36), line_height=36.0)
    x, y, w, h = room_for(last, [last], "left", 1920)
    assert x == 1700 and x + w <= 1920
    first = Block("a", (20, 100, 400, 36), line_height=36.0)
    x, y, w, h = room_for(first, [first], "center", 1920)
    assert x >= 0 and abs(x + w / 2 - 220) < 1


def test_long_text_keeps_its_width():
    page = Block("a b c", (300, 300, 900, 240), line_height=40.0)
    assert room_for(page, [page], "left", 1920) == page.box
