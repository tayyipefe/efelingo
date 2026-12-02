"""The screen loop reading from pictures: real OCR finds the text, a fake engine reads it."""
import time

import cv2
import numpy as np
import pytest
from PySide6.QtCore import Qt

from altyazitr.captions import Caption, Line
from altyazitr.cache import TranslationCache
from altyazitr.overlay import Spot
from altyazitr.screen_text import Block
from altyazitr.settings import GENERAL, complete_profile
from altyazitr.translation import QuotaError, ServerBusyError, TranslationService
from altyazitr.worker import SubtitleWorker, cut_text, differs, rest_after


class Engine:
    def __init__(self, error=None):
        self.error, self.pictures, self.texts = error, [], []

    def read_many(self, pictures):
        self.pictures += pictures
        if self.error:
            raise self.error
        return [("Find the hidden map", "Gizli haritayı bul") for _ in pictures]

    def translate_many(self, texts):
        self.texts += texts
        return ["YAZIDAN" for _ in texts]

    def translate(self, text):
        return "ÇEVRİMDIŞI"


def screen(text="Find the hidden map"):
    picture = np.full((1009, 1920, 3), 40, np.uint8)
    if text:
        cv2.putText(picture, text, (500, 700), cv2.FONT_HERSHEY_DUPLEX, 1.4, (255, 255, 255), 2,
                    cv2.LINE_AA)
    return picture


@pytest.fixture
def make(tmp_path):
    workers, cache = [], TranslationCache(tmp_path / "cache.db")

    def build(engine, offline=None, pictures=True):
        service = TranslationService(engine, offline or Engine(), cache, pictures=pictures)
        worker = SubtitleWorker(service, complete_profile(GENERAL), "PS Remote Play")
        worker.items = []
        worker.screen.connect(lambda items: worker.items.append(items))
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
    return [(i.text, i.offline) for i in worker.items[-1]]


def test_text_is_read_from_its_picture(make):
    engine = Engine()
    worker = make(engine)
    assert watch(worker, screen()) == [("Gizli haritayı bul", False)]
    assert engine.texts == []
    assert len(engine.pictures) == 1


def test_only_a_small_piece_of_the_screen_is_sent(make):
    engine = Engine()
    watch(make(engine), screen())
    sent = cv2.imdecode(np.frombuffer(engine.pictures[0], np.uint8), cv2.IMREAD_COLOR)
    assert sent.shape[0] < 150 and sent.shape[1] < 800


def test_nothing_is_sent_for_a_screen_without_text(make):
    engine = Engine()
    assert watch(make(engine), screen("")) == []
    assert engine.pictures == []


def test_pictures_are_not_sent_when_turned_off(make):
    engine = Engine()
    assert watch(make(engine, pictures=False), screen()) == [("YAZIDAN", False)]
    assert engine.pictures == []


def test_rough_offline_translation_when_google_refuses(make):
    worker = make(Engine(error=QuotaError()))
    assert watch(worker, screen()) == [("ÇEVRİMDIŞI", True)]


def test_box_goes_when_the_text_goes(make):
    worker = make(Engine())
    watch(worker, screen())
    assert watch(worker, screen(""), times=25) == []


def test_text_waiting_for_the_first_answer_is_sent_once(make):
    engine = Engine()
    slow = engine.read_many
    engine.read_many = lambda pictures, *_: (time.sleep(0.6), slow(pictures))[1]
    watch(make(engine), screen(), times=10)
    assert len(engine.pictures) == 1


def subtitle(worker, picture, text="Fmd Che hidden map"):
    shown = []
    worker.translated.connect(lambda *a: shown.append(a[:2]), Qt.DirectConnection)
    worker._picture = picture
    spot = Spot((500 / 1920, 665 / 1009, 480 / 1920, 45 / 1009), (40, 40, 40))
    worker._request(text, spot, time.monotonic(), 50.0)
    worker._pool.shutdown(wait=True)
    return shown


def test_subtitle_mode_reads_the_picture_too(make):
    engine = Engine()
    assert subtitle(make(engine), screen()) == [("Gizli haritayı bul", False)]
    sent = cv2.imdecode(np.frombuffer(engine.pictures[0], np.uint8), cv2.IMREAD_COLOR)
    assert sent.shape[0] < 150 and sent.shape[1] < 800


def test_subtitle_mode_falls_back_to_the_ocr_text(make):
    engine = Engine(error=QuotaError())
    assert subtitle(make(engine), screen()) == [("ÇEVRİMDIŞI", True)]


def test_subtitle_mode_shows_nothing_for_turkish(make):
    engine = Engine()
    engine.read_many = lambda pictures, *_: [("Gizli haritayı bul", "")]
    assert subtitle(make(engine), screen()) == []


def test_doubtful_text_does_not_wait_because_of_a_clear_one(make):
    worker, picture = make(Engine()), screen()
    watch(worker, picture)
    cv2.putText(picture, "Xeqt Vrobl", (500, 300), cv2.FONT_HERSHEY_DUPLEX, 1.4, (255, 255, 255),
                2, cv2.LINE_AA)
    assert len(watch(worker, picture, times=6)) == 2


def test_slow_answers_do_not_hold_up_each_other(make):
    engine = Engine()
    fast = engine.read_many
    engine.read_many = lambda pictures, *_: (time.sleep(1.0), fast(pictures))[1]
    worker, started = make(engine), time.monotonic()
    for text in ("Find the hidden map", "Open the old door", "Talk to the king", "Run away now"):
        watch(worker, screen(text), times=2)
    worker._pool.shutdown(wait=True)
    assert time.monotonic() - started < 3.2
    assert len(engine.pictures) == 4


def test_texts_wait_together_when_questions_are_rationed(make):
    engine = Engine()
    worker = make(engine)
    worker._service._budget.ready = lambda urgent=True: False
    picture = screen()
    cv2.putText(picture, "Open the old door", (500, 300), cv2.FONT_HERSHEY_DUPLEX, 1.4,
                (255, 255, 255), 2, cv2.LINE_AA)
    assert watch(worker, picture, times=4) == []
    assert engine.pictures == []
    del worker._service._budget.ready
    assert len(watch(worker, picture, times=4)) == 2
    assert len(engine.pictures) == 2


def test_long_wait_shows_a_rough_translation_until_the_real_one(make):
    engine = Engine()
    worker = make(engine)
    worker._service._budget.ready = lambda urgent=True: False
    assert watch(worker, screen(), times=32) == [("ÇEVRİMDIŞI", True)]
    del worker._service._budget.ready
    assert watch(worker, screen(), times=6) == [("Gizli haritayı bul", False)]


def test_known_word_is_shown_even_when_questions_are_rationed(make):
    worker = make(Engine())
    worker._service._budget.ready = lambda urgent=True: False
    assert watch(worker, screen("New Game"), times=6) == [("Yeni oyun", False)]


def test_misread_text_is_not_translated_roughly_for_a_short_problem(make):
    worker = make(Engine(error=TimeoutError()))
    worker._service._budget.ready = lambda urgent=True: True
    worker._read_screen = lambda picture, band=False: [Block("Ganoalv Fora goodness sake show him Che map",
                                                 (495, 660, 480, 50), line_height=40)]
    assert watch(worker, screen(), times=6) == []


@pytest.mark.parametrize("text, good", [("Collect 12 golden bricks", True), ("• all to the blacksmith", False),
                                        ("70114 to the blacksmith", False), ("Elrond: The map is old", True),
                                        ("Ganoalv Fora goodness sake show Che map", False),
                                        ("guests V nom earlier mention a Cooö called 'chips' and I was "
                                         "curious Co C n cy them", False),
                                        ("I want a map", True), ("JEDI", False),
                                        ("A-SURVIVOR", False), ("DELUXE UPGR", False)])
def test_only_cleanly_read_text_gets_a_rough_translation(make, text, good):
    worker = make(Engine())
    place = caption(Block(text, (0, 0, 100, 30), line_height=30))
    assert worker._may_be_rough(place) is good


def test_cut_picture_has_room_for_letters_ocr_missed():
    piece = cv2.imdecode(np.frombuffer(cut_text(screen(), (500, 660, 300, 40), 40), np.uint8), 1)
    assert piece.shape[1] >= 300 + 2 * 52
    assert piece.shape[0] <= 100


def test_rough_translation_shows_while_google_is_slow(make):
    engine = Engine()
    fast = engine.read_many
    engine.read_many = lambda pictures, *_: (time.sleep(4.5), fast(pictures))[1]
    worker = make(engine)
    assert watch(worker, screen(), times=32) == [("ÇEVRİMDIŞI", True)]
    assert watch(worker, screen(), times=20) == [("Gizli haritayı bul", False)]
    assert len(engine.pictures) == 1


def test_misread_text_is_left_alone_while_gemini_is_paused(make):
    worker = make(Engine(error=ServerBusyError()))
    worker._read_screen = lambda picture, band=False: [Block("Ganoalv Fora goodness sake show him Che map",
                                                 (495, 660, 480, 50), line_height=40)]
    tries = []
    read = worker._read_places
    worker._read_places = lambda *a: (tries.append(1), read(*a))
    watch(worker, screen(), times=25)
    assert len(tries) == 1


def caption(block):
    return Caption((1,), block, [Line(1, block, None)])


def doubtful(worker, name):
    """One place with doubtful text, ready to be asked."""
    place = caption(Block(name, (0, 0, 100, 30), line_height=30, sure=False))
    place.ready_at = 0.0
    return place


def test_empty_answers_make_doubtful_questions_rare(make):
    engine = Engine()
    engine.read_many = lambda pictures, *_: [("", "") for _ in pictures]
    worker, gaps = make(engine), []
    for i in range(7):
        worker._service._budget.ready = lambda urgent=True: True
        worker._read_places([doubtful(worker, f"noi{i}")], [b"x"], worker._service, 0.0, 0.0)
        gaps.append(worker._doubt_gap)
    assert gaps[0] >= 3 and gaps == sorted(gaps) and gaps[-1] == 20


def test_one_real_doubtful_text_makes_questions_normal_again(make):
    worker = make(Engine())
    worker._doubt_gap = 60.0
    worker._read_places([doubtful(worker, "Fmd Che")], [b"x"], worker._service, 0.0, 0.0)
    assert worker._doubt_gap == 0.0


def test_empty_answer_for_clear_text_changes_nothing(make):
    engine = Engine()
    engine.read_many = lambda pictures, *_: [("", "") for _ in pictures]
    worker = make(engine)
    place = caption(Block("Find the map", (0, 0, 100, 30), line_height=30))
    worker._read_places([place], [b"x"], worker._service, 0.0, 0.0)
    assert worker._doubt_gap == 0.0


def test_doubtful_text_is_not_asked_during_the_gap(make):
    engine = Engine()
    worker = make(engine)
    worker._doubt_after = time.monotonic() + 60
    picture = screen("")
    worker._read_screen = lambda p, band=False: [Block("Xeqt Vrobl", (495, 660, 280, 50), line_height=40, sure=False)]
    cv2.putText(picture, "Xeqt Vrobl", (500, 700), cv2.FONT_HERSHEY_DUPLEX, 1.4, (255, 255, 255), 2)
    watch(worker, picture, times=6)
    assert engine.pictures == []
    worker._read_screen = lambda p, band=False: [Block("Xeqt Vrobl", (495, 660, 280, 50), line_height=40, sure=False),
                                     Block("Open the door", (495, 260, 380, 50), line_height=40)]
    picture = picture.copy()
    cv2.putText(picture, "Open the door", (500, 300), cv2.FONT_HERSHEY_DUPLEX, 1.4, (255, 255, 255), 2)
    watch(worker, picture, times=6)
    assert len(engine.pictures) == 2  # it rides along with a clear text


@pytest.mark.parametrize("took, hurry, low, high", [
    (0.02, False, 0.2, 0.26),   # a still picture: the usual pace
    (0.20, False, 0.05, 0.15),  # a talk is on: keep up with it
    (0.50, False, 0.15, 0.50),  # a busy computer gets more air
    (0.10, True, 0.0, 0.05),    # a new clear text: at once
])
def test_rest_between_readings(took, hurry, low, high):
    assert low <= rest_after(took, hurry) <= high


def test_rest_is_longer_when_nothing_was_read_for_a_while():
    assert rest_after(0.05, False, quiet=True) > rest_after(0.05, False)
    assert rest_after(0.1, True, quiet=True) < 0.05


def test_screen_without_english_becomes_quiet_and_english_ends_it(make):
    worker = make(Engine())
    watch(worker, screen(), times=2)
    assert worker.is_quiet(time.monotonic()) is False
    worker._read_screen = lambda p, band=False: [Block("Xeqt Vrobl", (9, 9, 280, 50), line_height=40, sure=False)]
    watch(worker, screen(""), times=2)
    assert worker.is_quiet(time.monotonic() + 10) is True
    worker._read_screen = lambda p, band=False: [Block("Open the door", (9, 9, 280, 50), line_height=40)]
    watch(worker, screen("Open the door"), times=2)
    assert worker.is_quiet(time.monotonic() + 1) is False


def test_image_library_does_not_wake_every_core():
    assert cv2.getNumThreads() <= 2


def test_answer_is_put_on_the_screen_at_once(make):
    engine = Engine()
    fast = engine.read_many
    engine.read_many = lambda pictures, *_: (time.sleep(0.8), fast(pictures))[1]
    worker = make(engine)
    shown = []
    worker.screen.connect(lambda items: shown.append([i.text for i in items]), Qt.DirectConnection)
    watch(worker, screen(), times=3)
    shown.clear()
    end = time.monotonic() + 2
    while time.monotonic() < end and not worker.wake.is_set():
        time.sleep(0.01)                   # nothing is read in the meantime
    worker.show_answers()
    assert shown[-1] == ["Gizli haritayı bul"]


def test_second_look_does_not_read_the_screen_again(make):
    worker, reads = make(Engine()), []
    read = worker._read_screen
    worker._read_screen = lambda p, band=False: (reads.append(1), read(p, band))[1]
    worker._watch_screen(screen())
    other = screen()
    other[100:300, 100:300] = 90           # the picture moved on
    worker._watch_screen(other)
    assert len(reads) == 1
    other[100:300, 100:300] = 160
    worker._watch_screen(other.copy())
    assert len(reads) == 2



def test_cut_picture_leaves_out_the_next_line():
    picture = np.zeros((400, 900, 3), np.uint8)
    picture[100:123, 100:800] = 200      # the line
    picture[132:155, 100:800] = (0, 0, 255)  # the next line, nine pixels below
    piece = cv2.imdecode(np.frombuffer(cut_text(picture, (100, 100, 700, 23), 23), np.uint8), 1)
    red = (piece[:, :, 2].astype(int) - piece[:, :, 0] > 120).any(axis=1).sum()
    assert red <= 4


def test_misread_text_gets_no_rough_translation_even_in_a_long_break(make):
    worker = make(Engine(error=QuotaError("dolu", seconds=600.0)))
    worker._read_screen = lambda picture, band=False: [Block("Ganoalv Fora goodness sake show him Che map",
                                                 (495, 660, 480, 50), line_height=40)]
    assert watch(worker, screen(), times=8) == []


def test_rough_translation_that_changes_nothing_is_not_shown(make):
    class Same(Engine):
        def translate(self, text):
            return text.upper()
    worker = make(Engine(error=QuotaError("dolu", seconds=600.0)), Same())
    assert watch(worker, screen(), times=8) == []


@pytest.mark.parametrize("turkish, english, good", [
    ("MAİN TARGET", "MAIN OBJECTIVE", False), ("ACTİVATE PHOTO MODU", "ACTIVATE PHOTO MODE", False),
    ("HOLOMAP HAKKINDA SHOW", "SHOW ON HOLOMAP", False), ("YENİ YOL", "NEW PATHWAY", True),
    ("Cal ve Bode ekibin yanına gidiyor", "Cal and Bode head to join the crew", True),
    ("Teşekkürler Bode.", "Thanks Bode.", True), ("KAPAT", "CLOSE", True), ("", "CLOSE", False)])
def test_half_translated_text_is_not_shown(turkish, english, good):
    assert differs(turkish, english) is good


def test_doubtful_word_of_the_pack_is_shown_even_without_gemini(make):
    worker = make(Engine(error=QuotaError("dolu", seconds=600.0)))
    worker._service._pack.add_many([("DATABANK", "VERİ BANKASI")])
    worker._read_screen = lambda p, band=False: [Block("DATABANK", (495, 660, 320, 50), line_height=40, sure=False)]
    assert watch(worker, screen("DATABANK"), times=6) == [("VERİ BANKASI", False)]


def test_pack_is_not_searched_again_for_the_same_reading(make):
    worker, asked = make(Engine(error=QuotaError("dolu", seconds=600.0))), []
    known = worker._service.known
    worker._service.known = lambda text: (asked.append(text), known(text))[1]
    worker._read_screen = lambda p, band=False: [Block("Xeqt Vrobl", (495, 660, 320, 50), line_height=40, sure=False)]
    watch(worker, screen("Xeqt Vrobl"), times=10)
    assert len(asked) <= 3


class LocalModel:
    ready, free = True, True

    def __init__(self):
        self.texts = []

    def read(self, picture):
        return "Find the hidden map"

    def translate(self, text):
        self.texts.append(text)
        time.sleep(0.15)
        return "TR " + text

    def wake(self):
        pass


def test_local_model_answers_each_text_on_its_own_as_soon_as_it_can(make):
    worker = make(Engine(error=QuotaError("dolu", seconds=600.0)))
    worker._service._local = LocalModel()
    worker._service._paused_until = 10 ** 9
    picture = screen("Find the hidden map")
    cv2.putText(picture, "Open the old door", (500, 300), cv2.FONT_HERSHEY_DUPLEX, 1.4, (255, 255, 255),
                2, cv2.LINE_AA)
    sizes, read = [], worker._read_places
    worker._read_places = lambda places, *a: (sizes.append(len(places)), read(places, *a))
    shown = watch(worker, picture, times=14)
    assert sorted(t for t, _ in shown) == ["TR Find the hidden map", "TR Open the old door"]
    assert sizes[-2:] == [1, 1]


def test_lower_text_is_translated_first_by_the_local_model(make):
    worker = make(Engine(error=QuotaError("dolu", seconds=600.0)))
    local = worker._service._local = LocalModel()
    worker._service._paused_until = 10 ** 9
    picture = screen("Find the hidden map")
    cv2.putText(picture, "Open the old door", (500, 300), cv2.FONT_HERSHEY_DUPLEX, 1.4, (255, 255, 255),
                2, cv2.LINE_AA)
    watch(worker, picture, times=14)
    assert local.texts[0] == "Find the hidden map"


def test_local_answer_for_a_misread_text_is_corrected(make):
    worker = make(Engine(error=QuotaError("dolu", seconds=600.0)))
    local = worker._service._local = LocalModel()
    worker._service._paused_until = 10 ** 9
    texts = ["Find the bidden trap"] * 2 + ["Find the hidden map"] * 30
    worker._read_screen = lambda p, band=False: [Block(texts.pop(0), (495, 660, 480, 50), line_height=40)]
    picture = screen()
    for i in range(16):
        other = picture.copy()
        other[100:200, 100:300] = 40 + 12 * (i % 4)
        watch(worker, other, times=1)
    assert [i.text for i in worker.items[-1]] == ["TR Find the hidden map"]


class QuickModel(LocalModel):
    def translate(self, text):
        time.sleep(0.15)
        return "Haritayı bulalım"


class SlowGemini(Engine):
    def __init__(self, seconds):
        super().__init__()
        self.seconds = seconds

    def read_many(self, pictures):
        time.sleep(self.seconds)
        return [("Find the hidden map", "Gizli haritayı bul") for _ in pictures]


def test_local_model_fills_in_while_gemini_is_slow(make):
    worker = make(SlowGemini(2.5))
    worker._service._local = QuickModel()
    assert watch(worker, screen(), times=14) == [("Haritayı bulalım", False)]


def test_gemini_answer_that_comes_soon_replaces_it(make):
    worker = make(SlowGemini(1.6))
    worker._service._local = QuickModel()
    assert watch(worker, screen(), times=22) == [("Gizli haritayı bul", False)]


def test_text_does_not_change_while_it_is_being_read(make):
    worker = make(SlowGemini(3.2))
    worker._service._local = QuickModel()
    assert watch(worker, screen(), times=40) == [("Haritayı bulalım", False)]
    assert worker._service._pack.find("Find the hidden map") == "Gizli haritayı bul"  # learned for later


def test_local_answers_about_itself_do_not_reach_the_screen(make):
    class Chatty(LocalModel):
        def translate(self, text):
            return ""
    worker = make(Engine(error=QuotaError("dolu", seconds=600.0)))
    worker._service._local, worker._service._paused_until = Chatty(), 10 ** 9
    assert all("Üzgünüm" not in t for t, _ in watch(worker, screen(), times=10))
