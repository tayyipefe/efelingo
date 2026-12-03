"""Talks in the whole program: real OCR, a fake engine, the queue of sentences on the screen."""
import time

import cv2
import numpy as np
import pytest

from altyazitr.cache import TranslationCache
from altyazitr.private import PrivateWords
from altyazitr.settings import GENERAL, complete_profile
from altyazitr.translation import QuotaError, TranslationService
from altyazitr.worker import SubtitleWorker

ONE, TWO = "We should find the hidden map.", "They are close behind us now."


class Engine:
    def __init__(self, wait=0.2, error=None):
        self.wait, self.error, self.pictures, self.asked = wait, error, [], []

    def read_many(self, pictures):
        self.pictures += pictures
        time.sleep(self.wait)
        if self.error:
            raise self.error
        self.asked.append(len(pictures))
        return [(f"line {len(self.asked)}", f"cümle {len(self.asked)}") for _ in pictures]

    def translate_many(self, texts):
        return ["YAZIDAN" for _ in texts]

    def translate(self, text):
        return "ÇEVRİMDIŞI bir cümle" if text == ONE else "ÇEVRİMDIŞI başka cümle"


def screen(*rows):
    picture = np.full((1080, 1920, 3), 40, np.uint8)
    for number, text in enumerate(rows):
        (wide, _), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_DUPLEX, 1.4, 2)
        cv2.putText(picture, text, ((1920 - wide) // 2, 860 + 56 * number),
                    cv2.FONT_HERSHEY_DUPLEX, 1.4, (255, 255, 255), 2, cv2.LINE_AA)
    return picture


@pytest.fixture
def make(tmp_path):
    workers, cache = [], TranslationCache(tmp_path / "cache.db")

    def build(engine=None, private=None, **changes):
        engine = engine or Engine()
        service = TranslationService(engine, engine, cache, pictures=True, private=private)
        worker = SubtitleWorker(service, complete_profile({**GENERAL, **changes}), "x")
        worker.engine, worker.seen, worker.told = engine, [], []
        worker.screen.connect(lambda items: worker.seen.append((time.monotonic(), items)))
        worker.talked.connect(lambda *what: worker.told.append(what))
        workers.append(worker)
        return worker
    yield build
    for worker in workers:
        worker.stop()
    cache.close()


def watch(worker, seconds, *rows):
    picture, end = screen(*rows), time.monotonic() + seconds
    while time.monotonic() < end:
        worker._watch_screen(picture)
        time.sleep(0.08)
    return worker.seen[-1][1]


def texts(worker):
    found = []
    for _, items in worker.seen:
        for item in items:
            if not found or found[-1] != item.text:
                found.append(item.text)
    return found


def test_new_english_does_not_close_the_turkish(make):
    worker = make()
    watch(worker, 2.5, ONE)
    first = watch(worker, 0.3, TWO)
    assert [i.text for i in first] == ["cümle 1"]
    watch(worker, 2.5, TWO)
    watch(worker, 3.0)
    assert texts(worker) == ["cümle 1", "cümle 2"]


def test_turkish_of_an_english_that_is_gone_stays_its_time(make):
    worker = make()
    watch(worker, 2.0, ONE)
    watch(worker, 4.5)
    times = [at for at, items in worker.seen if items]
    assert 1.6 <= times[-1] - times[0] <= 3.6
    assert worker.seen[-1][1] == []


def test_english_that_was_seen_shortly_is_translated_too(make):
    worker = make()
    watch(worker, 0.45, ONE)
    watch(worker, 4.0)
    assert texts(worker) == ["cümle 1"]


def test_two_lines_are_asked_and_shown_together(make):
    worker = make()
    watch(worker, 2.5, "Every time we are here, I have my", "doubts about this old place.")
    assert worker.engine.asked == [1]
    assert texts(worker) == ["cümle 1"]


def test_nothing_is_lost_when_google_refuses(make):
    worker = make(Engine(error=QuotaError("dolu", seconds=600.0)))
    watch(worker, 2.0, ONE)
    watch(worker, 2.0, TWO)
    watch(worker, 3.5)
    assert texts(worker) == ["ÇEVRİMDIŞI bir cümle", "ÇEVRİMDIŞI başka cümle"]


def test_slow_google_gets_help_and_the_text_does_not_change_afterwards(make):
    worker = make(Engine(wait=3.5))
    watch(worker, 5.5, ONE)
    assert texts(worker) == ["ÇEVRİMDIŞI bir cümle"]


def test_only_the_text_is_sent(make):
    worker = make()
    watch(worker, 1.5, ONE)
    sent = cv2.imdecode(np.frombuffer(worker.engine.pictures[0], np.uint8), 1)
    assert sent.shape[0] < 110 and sent.shape[1] < 1200


def test_a_private_name_is_never_sent(make):
    worker = make(private=PrivateWords(["Gandalf"]))
    watch(worker, 2.5, "Gandalf should find the hidden map.")
    assert worker.engine.pictures == [] and texts(worker) == []


def test_a_talk_is_told_once(make):
    worker = make()
    watch(worker, 2.5, ONE)
    assert len(worker.told) == 1 and worker.told[0][2] == "cümle 1"


def test_turkish_only_covers_the_english(make):
    worker = make(language="tr")
    item = watch(worker, 2.0, ONE)[0]
    assert not item.beside and item.patch is not None


def test_the_turkish_goes_on_while_nothing_is_read(make):
    """The time of a sentence also ends between two readings."""
    worker = make()
    watch(worker, 1.6, ONE)
    worker._newer_picture = lambda: screen()
    watch(worker, 0.8)
    assert worker.seen[-1][1] != []
    worker._running = True
    worker._rest(4.0)
    assert worker.seen[-1][1] == []


def test_what_is_shown_is_told_to_the_television(make):
    worker, said = make(), []
    worker.said.connect(lambda *what: said.append(what))
    watch(worker, 2.0, ONE)
    watch(worker, 3.5)
    english, turkish, box = said[0]
    assert (english, turkish) == ("line 1", "cümle 1")
    assert 0.75 < box[1] < 0.85 and 0.2 < box[0] < 0.5
    assert said[1] == ("", "", None) and len(said) == 2


def test_only_the_talk_is_marked_as_one(make):
    """The television writes the talk itself; everything else comes as a picture."""
    worker = make()
    watch(worker, 2.0, ONE)
    shown = [i for _, items in worker.seen for i in items]
    assert shown and all(i.talk for i in shown if i.text.startswith("cümle"))
