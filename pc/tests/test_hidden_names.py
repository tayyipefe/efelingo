"""Texts the player does not want to send to Google."""
import time

import cv2
import numpy as np
import pytest

from altyazitr.cache import TranslationCache
from altyazitr.ocr import read_lines
from altyazitr.private import PrivateWords, paint_over
from altyazitr.settings import GENERAL, complete_profile
from altyazitr.translation import TranslationService
from altyazitr.worker import SubtitleWorker

NAME = "Ahmet Can Yilmaz"


@pytest.mark.parametrize("text", [
    NAME, "AHMET CAN YILMAZ", "Welcome back, Ahmet Can Yilmaz!", "Ahrnet Can Yi1maz",
    "Ahmet Can Yilmoz [*]", "Online: Ahmet", "yilmaz joined"])
def test_names_are_found_also_when_misread(text):
    assert PrivateWords([NAME]).found_in(text)


@pytest.mark.parametrize("text", [
    "You can open the door.", "We made it home.", "Command, we need more men", "Friends online",
    ""])
def test_game_texts_are_not_taken_for_names(text):
    assert not PrivateWords([NAME]).found_in(text)


def test_short_names_must_match_exactly():
    words = PrivateWords(["Efe", "kartal34"])
    assert words.found_in("efe is online") and words.found_in("karta134")
    assert not words.found_in("the effect") and not words.found_in("Eve is here")


def test_empty_entries_hide_nothing():
    assert not PrivateWords(["", "  ", "."]).found_in("anything at all.")


def test_painted_pieces_hold_nothing_of_the_name():
    picture = np.full((100, 400, 3), 30, np.uint8)
    picture[40:60, 100:300] = 250
    result = paint_over(picture, [(100, 40, 200, 20)])
    assert result.max() < 60 and picture.max() == 250


class Engine:
    def __init__(self):
        self.pictures = []

    def read_many(self, pictures, context=()):
        self.pictures += pictures
        return [("Something", "Bir şey") for _ in pictures]

    def translate_many(self, texts):
        self.pictures += texts
        return ["YAZI" for _ in texts]

    def translate(self, text, context=()):
        self.pictures.append(text)
        return "YAZI"


@pytest.fixture
def service(tmp_path):
    cache, engine = TranslationCache(tmp_path / "cache.db"), Engine()
    made = TranslationService(engine, Engine(), cache, pictures=True,
                              private=PrivateWords([NAME]))
    made.engine = engine
    yield made
    cache.close()


@pytest.fixture
def worker(service):
    worker = SubtitleWorker(service, complete_profile(GENERAL), "x")
    yield worker
    worker.stop()


def screen(*texts):
    picture = np.full((1009, 1920, 3), 40, np.uint8)
    for text, at in texts:
        cv2.putText(picture, text, at, cv2.FONT_HERSHEY_DUPLEX, 1.4, (255, 255, 255), 2,
                    cv2.LINE_AA)
    return picture


def watch(worker, picture, times=8):
    for _ in range(times):
        worker._watch_screen(picture)
        time.sleep(0.1)


def test_a_private_name_is_never_sent(worker, service):
    watch(worker, screen((NAME, (300, 300))))
    assert service.engine.pictures == []


def test_other_texts_are_still_sent(worker, service):
    watch(worker, screen((NAME, (300, 300)), ("Find the hidden map", (500, 800))))
    assert len(service.engine.pictures) == 1


def test_name_beside_another_text_is_painted_over_in_its_cut(worker, service):
    watch(worker, screen(("Find the hidden map now", (300, 500)), (NAME, (300, 552)),
                         ("and bring it back to us", (300, 604))))
    assert service.engine.pictures
    for sent in service.engine.pictures:
        picture = cv2.imdecode(np.frombuffer(sent, np.uint8), cv2.IMREAD_COLOR)
        text = " ".join(x.text for x in read_lines(picture, 2.0))
        assert "Yilmaz" not in text and "Ahmet" not in text


def test_the_service_itself_refuses_private_texts(service):
    assert service.read_many([b"p"], [NAME])[0].text == ""
    assert service.translate("Hello " + NAME).text == ""
    assert service.translate_many(["Hello " + NAME])[0].text == ""
    assert service.engine.pictures == []
