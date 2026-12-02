"""Which texts show both languages, which wait and which are left alone."""
import time

import cv2
import numpy as np
import pytest

from altyazitr.cache import TranslationCache
from altyazitr.settings import GENERAL, complete_profile
from altyazitr.translation import TranslationService
from altyazitr.worker import SubtitleWorker


class Engine:
    def __init__(self):
        self.pictures = []

    def read_many(self, pictures):
        self.pictures += pictures
        return [("Find the hidden map.", "Gizli haritayı bul.") for _ in pictures]

    def translate_many(self, texts):
        return ["YAZIDAN" for _ in texts]

    def translate(self, text):
        return "ÇEVRİMDIŞI"


def screen(text="Find the hidden map.", at=(560, 800)):
    picture = np.full((1080, 1920, 3), 40, np.uint8)
    if text:
        cv2.putText(picture, text, at, cv2.FONT_HERSHEY_DUPLEX, 1.4, (255, 255, 255), 2,
                    cv2.LINE_AA)
    return picture


TALK, MENU = screen(), screen("Find the hidden map", (100, 200))


@pytest.fixture
def make(tmp_path):
    workers, cache = [], TranslationCache(tmp_path / "cache.db")

    def build(**changes):
        engine = Engine()
        service = TranslationService(engine, engine, cache, pictures=True)
        worker = SubtitleWorker(service, complete_profile({**GENERAL, **changes}), "x")
        worker.engine, worker.items, worker.told = engine, [], []
        worker.screen.connect(lambda items: worker.items.append(items))
        worker.talked.connect(lambda *what: worker.told.append(what))
        workers.append(worker)
        return worker
    yield build
    for worker in workers:
        worker.stop()
    cache.close()


def watch(worker, picture, times=8):
    for _ in range(times):
        worker._watch_screen(picture)
        time.sleep(0.1)
    return worker.items[-1]


def test_a_talk_keeps_its_english(make):
    item = watch(make(), TALK)[0]
    assert item.beside and item.text == "Gizli haritayı bul." and item.scene is not None


def test_only_turkish_works_as_before(make):
    item = watch(make(language="tr"), TALK)[0]
    assert not item.beside and item.patch is not None


def test_menus_stay_turkish(make):
    item = watch(make(), MENU)[0]
    assert not item.beside and item.patch is not None


def test_menus_in_both_languages_when_wanted(make):
    item = watch(make(menus="both"), MENU)[0]
    assert item.beside and item.patch is not None


def test_menus_left_in_english_are_not_even_asked(make):
    worker = make(menus="en")
    assert watch(worker, MENU) == [] and worker.engine.pictures == []


def test_talks_are_asked_while_menus_stay_english(make):
    assert watch(make(menus="en"), TALK)[0].beside


def test_filled_boxes_can_stand_beside_too(make):
    item = watch(make(style="box"), TALK)[0]
    assert item.beside and item.patch is None


def test_english_first_waits(make):
    worker = make(language="english_first", first_wait=3.0)
    assert watch(worker, TALK) == []
    time.sleep(2.2)
    assert watch(worker, TALK, 3)[0].beside


def test_short_talk_gets_its_turkish_when_the_english_goes(make):
    worker = make(language="english_first", first_wait=9.0)
    assert watch(worker, TALK) == []
    seen = []
    for _ in range(12):
        worker._watch_screen(screen(""))
        seen += [i.text for i in worker.items[-1]]
        time.sleep(0.1)
    assert "Gizli haritayı bul." in seen


def test_english_first_does_not_slow_menus_down(make):
    assert watch(make(language="english_first", first_wait=9.0), MENU)


def test_turkish_at_the_own_place_gets_the_scene_from_there(make):
    item = watch(make(place="own", own_place=[0.5, 0.06]), TALK)[0]
    assert item.scene_box[1] < 0.06 < item.scene_box[1] + item.scene_box[3]


def test_a_name_above_the_talk_is_not_covered(make):
    picture = screen()
    cv2.putText(picture, "BODE", (860, 745), cv2.FONT_HERSHEY_DUPLEX, 1.2, (255, 255, 255), 2,
                cv2.LINE_AA)
    worker = make()
    items = [i for i in watch(worker, picture, 12) if i.beside]
    assert items and min(i.box[1] for i in items) * 1080 < 725


def test_talks_are_told_once_with_both_languages(make):
    worker = make()
    watch(worker, TALK)
    assert [t[1:] for t in worker.told] == [("Find the hidden map.", "Gizli haritayı bul.")]


def test_menus_are_not_told(make):
    worker = make()
    watch(worker, MENU)
    assert worker.told == []
