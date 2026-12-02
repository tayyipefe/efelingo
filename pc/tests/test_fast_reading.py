"""Reading a talk quickly: steady pictures, the subtitle band, a second closer look, early questions."""
import time

import cv2
import numpy as np
import pytest

from altyazitr.buttons import find_icons
from altyazitr.cache import TranslationCache
from altyazitr.ocr import OcrLine, find_segments
from altyazitr.reading import reread, steady_picture
from altyazitr.screen_text import Block, reads_clean
from altyazitr.settings import GENERAL, complete_profile
from altyazitr.translation import TranslationService
from altyazitr.worker import SubtitleWorker

LINE = "Stay close to me and watch the bridge"


def street(seed):
    """Bright, busy scenery that moves from picture to picture."""
    rng = np.random.default_rng(seed)
    small = rng.integers(60, 255, (54, 96, 3), dtype=np.uint8)
    return cv2.resize(small, (1920, 1080), interpolation=cv2.INTER_CUBIC)


def write(picture, text=LINE, at=(560, 960), scale=1.1):
    picture = picture.copy()
    cv2.putText(picture, text, (at[0] + 2, at[1] + 2), cv2.FONT_HERSHEY_DUPLEX, scale, (20, 20, 20), 2, cv2.LINE_AA)
    cv2.putText(picture, text, at, cv2.FONT_HERSHEY_DUPLEX, scale, (250, 250, 250), 2, cv2.LINE_AA)
    return picture


def test_scenery_disappears_from_the_steady_picture():
    frames = [write(street(s)) for s in range(3)]
    steady = steady_picture(frames)
    letters = write(np.zeros((1080, 1920, 3), np.uint8))[:, :, 0] > 240
    around = ~(cv2.dilate(letters.astype(np.uint8), np.ones((9, 9))) > 0)
    assert steady[letters].mean() > 225
    assert steady[around].mean() < 0.75 * np.mean([f[around].mean() for f in frames])


def test_one_picture_or_different_sizes_give_the_newest():
    one = street(1)
    assert steady_picture([one]) is one
    assert steady_picture([one[:500], one]) is one


def test_text_is_read_better_with_the_steady_picture():
    frames = [write(street(s)) for s in range(40, 43)]
    words = LINE.lower().split()

    def found(lines):
        text = " ".join(x.text.lower() for x in lines)
        return sum(w in text for w in words)
    assert found(find_segments(frames[-1], 1.5, steady_picture(frames))) >= len(words) - 1


def test_closer_look_repairs_a_misread_line():
    frames = [write(street(s)) for s in range(50, 53)]
    block = Block("Sfay clcse ta mc anb wafch tne brlbge", (555, 925, 720, 45), line_height=36, sure=True)
    text = reread(frames[-1], steady_picture(frames), [block])
    assert reads_clean(text) and "bridge" in text


def test_closer_look_keeps_a_clean_text():
    block = Block(LINE, (555, 925, 720, 45), line_height=36)
    assert reread(street(1), street(1), [block]) == LINE


def test_word_i_is_never_a_button():
    picture = street(9)
    words = (("CAL", (100.0, 500.0, 60.0, 26.0)), ("-", (170.0, 510.0, 14.0, 6.0)), ("I", (196.0, 500.0, 6.0, 26.0)),
             ("have", (214.0, 500.0, 70.0, 26.0)), ("it", (296.0, 500.0, 20.0, 26.0)))
    text, boxes = find_icons(picture, OcrLine("CAL - I have it", 100, 500, 216, 26, words))
    assert "I have" in text


def test_article_a_in_a_sentence_is_never_a_button():
    picture = street(9)
    words = (("It", (100.0, 500.0, 24.0, 26.0)), ("is", (140.0, 500.0, 20.0, 26.0)), ("a", (174.0, 506.0, 16.0, 20.0)),
             ("trap", (204.0, 500.0, 60.0, 26.0)))
    assert find_icons(picture, OcrLine("It is a trap", 100, 500, 164, 26, words))[0] == "It is a trap"


# the subtitle band -----------------------------------------------------------
class Engine:
    def read_many(self, pictures):
        return [(LINE, "Yanımda kal") for _ in pictures]

    def translate(self, text):
        return ""


@pytest.fixture
def worker(tmp_path):
    cache = TranslationCache(tmp_path / "c.db")
    w = SubtitleWorker(TranslationService(Engine(), Engine(), cache, pictures=True), complete_profile(GENERAL), "x")
    w.items = []
    w.screen.connect(lambda items: w.items.append(items))
    yield w
    w.stop()
    cache.close()


def test_the_lower_part_is_read_in_every_round_and_the_rest_now_and_then(worker):
    areas, read = [], worker._read_screen
    worker._read_screen = lambda p, band=False: (areas.append(band), read(p, band))[1]
    for i in range(8):
        worker._second_look = False
        worker._watch_screen(street(i))
    assert areas[0] is False and areas.count(True) >= 4 and areas.count(False) >= 2


def test_reading_the_band_is_faster_and_finds_the_subtitle(worker):
    picture = write(np.full((1080, 1920, 3), 40, np.uint8))
    cv2.putText(picture, "Main Objective", (200, 200), cv2.FONT_HERSHEY_DUPLEX, 1.2, (250, 250, 250), 2, cv2.LINE_AA)
    worker._read_screen(picture)
    started = time.perf_counter()
    everything = worker._read_screen(picture)
    whole = time.perf_counter() - started
    started = time.perf_counter()
    band = worker._read_screen(picture, True)
    assert time.perf_counter() - started < 0.8 * whole
    assert [b.text for b in band] == [LINE] and len(everything) == 2
    assert abs(band[0].box[1] - [b for b in everything if b.text == LINE][0].box[1]) < 4


def test_text_outside_the_band_is_kept_while_only_the_band_is_read(worker):
    picture = np.full((1080, 1920, 3), 40, np.uint8)
    cv2.putText(picture, "Find the old tower", (200, 200), cv2.FONT_HERSHEY_DUPLEX, 1.2, (250, 250, 250), 2, cv2.LINE_AA)
    for i in range(12):
        other = picture.copy()
        other[900:1000, 100:400] = 40 + 15 * (i % 5)
        worker._watch_screen(other)
        time.sleep(0.05)
    assert [i.text for i in worker.items[-1]] == ["Yanımda kal"]


# early questions -------------------------------------------------------------
class Local:
    ready, free = True, True

    def __init__(self):
        self.texts = []

    def translate(self, text):
        self.texts.append(text)
        time.sleep(0.2)
        return "TR"

    def read(self, picture):
        return ""

    def wake(self):
        pass


@pytest.fixture
def early(tmp_path):
    cache = TranslationCache(tmp_path / "c.db")
    local = Local()
    yield TranslationService(None, Engine(), cache, "x", pictures=True, local=local), local
    cache.close()


def test_clean_text_is_translated_before_it_is_asked(early):
    service, local = early
    service.prefetch("Stay close to me!")
    time.sleep(0.35)
    started = time.perf_counter()
    assert service.read_many([b"p"], ["Stay close to me!"])[0].text == "TR"
    assert time.perf_counter() - started < 0.1 and local.texts == ["Stay close to me!"]


def test_question_waits_for_the_one_that_is_already_running(early):
    service, local = early
    service.prefetch("Stay close to me!")
    assert service.read_many([b"p"], ["Stay close to me!"])[0].text == "TR"
    assert local.texts == ["Stay close to me!"]


@pytest.mark.parametrize("text", ["Sfay clcse ta mc", "R2", "Uzaktan Oynama bağlandı."])
def test_unclear_text_is_not_translated_early(early, text):
    service, local = early
    service.prefetch(text)
    time.sleep(0.1)
    assert local.texts == []


def test_no_early_questions_while_gemini_answers(tmp_path):
    cache, local = TranslationCache(tmp_path / "c.db"), Local()
    TranslationService(Engine(), Engine(), cache, "x", pictures=True, local=local).prefetch("Stay close to me!")
    time.sleep(0.1)
    assert local.texts == []
    cache.close()


def test_text_above_the_band_is_found_when_the_picture_stands_still(worker):
    picture = np.full((1080, 1920, 3), 40, np.uint8)
    worker._watch_screen(picture)
    other = picture.copy()
    cv2.putText(other, "Find the old tower", (200, 200), cv2.FONT_HERSHEY_DUPLEX, 1.2, (250, 250, 250), 2, cv2.LINE_AA)
    for _ in range(6):
        worker._watch_screen(other)
        time.sleep(0.05)
    assert [i.text for i in worker.items[-1]] == ["Yanımda kal"]
