"""Ctrl+Alt+F in the running loop: only the capture and the window are made up."""
import time

import numpy as np
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from test_once import MENU, Engine, menu

from altyazitr import worker as worker_module
from altyazitr.cache import TranslationCache
from altyazitr.settings import GENERAL, complete_profile
from altyazitr.translation import TranslationService
from altyazitr.window_finder import GameWindow, Rect
from altyazitr.worker import SubtitleWorker

GAME = Rect(0, 0, 1920, 1080)
WANTED = sorted(f"TR {text}" for text in MENU)


class Game:
    """What is on the made up screen."""
    picture, in_view = menu(), True

    class Capture:
        closed = False

        def __init__(self, **_):
            pass

        def wait_frame(self):
            return Game.picture

        latest = wait_frame

        def stop(self):
            pass


@pytest.fixture
def play(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    Game.picture, Game.in_view = menu(), True
    monkeypatch.setattr(worker_module, "ScreenCapture", Game.Capture)
    monkeypatch.setattr(worker_module, "find_game_window", lambda title: GameWindow(1, "x", GAME, GAME))
    monkeypatch.setattr(worker_module, "is_in_view", lambda window: Game.in_view)
    cache, workers = TranslationCache(tmp_path / "cache.db"), []

    def start(**changes):
        engine = Engine()
        worker = SubtitleWorker(TranslationService(engine, engine, cache),
                                complete_profile({**GENERAL, **changes}), "x")
        worker.engine, worker.shown, worker.lines, worker.usual = engine, [], [], []
        worker.whole.connect(worker.shown.append, Qt.DirectConnection)
        worker.translated.connect(lambda text, *_: worker.lines.append(text), Qt.DirectConnection)
        worker.screen.connect(worker.usual.append, Qt.DirectConnection)
        workers.append(worker)
        worker.start()
        return worker
    yield start
    for worker in workers:
        worker.stop()
    cache.close()
    app.processEvents()


def wait(what, seconds=10.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if what():
            return True
        time.sleep(0.03)
    return False


def shown(worker):
    return bool(worker.shown and worker.shown[-1]
                and sorted(i.text for i in worker.shown[-1]) == WANTED)


@pytest.mark.parametrize("mode", ["full", "above"])
def test_key_shows_and_hides_the_whole_screen(play, mode):
    worker = play(mode=mode, region=[0.1, 0.8, 0.9, 1.0])
    time.sleep(0.6)
    worker.toggle_whole()
    assert wait(lambda: shown(worker))
    worker.toggle_whole()
    assert wait(lambda: worker.shown[-1] is None, 2)


def test_usual_texts_wait_meanwhile(play):
    worker = play(mode="full")
    time.sleep(0.4)
    worker.toggle_whole()
    assert wait(lambda: shown(worker))
    worker.usual.clear()
    time.sleep(1.0)
    assert not any(worker.usual)
    worker.toggle_whole()
    assert wait(lambda: any(worker.usual))      # and they come back


def test_it_works_while_paused_and_rests_again_afterwards(play):
    worker = play(mode="full")
    worker.paused = True
    time.sleep(0.5)
    worker.toggle_whole()
    assert wait(lambda: shown(worker))
    worker.toggle_whole()
    assert wait(lambda: worker.shown[-1] is None, 2)
    worker.usual.clear()
    time.sleep(0.8)
    assert not any(worker.usual)


def test_it_goes_away_with_the_screen(play):
    worker = play(mode="above")
    time.sleep(0.4)
    worker.toggle_whole()
    assert wait(lambda: shown(worker))
    Game.picture = np.full((1080, 1920, 3), 60, np.uint8)
    assert wait(lambda: worker.shown[-1] is None, 4)


def test_it_goes_away_when_another_window_covers_the_game(play):
    worker = play(mode="above")
    time.sleep(0.4)
    worker.toggle_whole()
    assert wait(lambda: shown(worker))
    Game.in_view = False
    assert wait(lambda: worker.shown[-1] is None, 2)


def test_key_on_the_desktop_does_not_wait_for_the_game(play):
    Game.in_view = False
    worker = play(mode="above")
    worker.toggle_whole()
    time.sleep(0.8)
    Game.in_view = True
    time.sleep(1.2)
    assert worker.shown == []


def test_subtitle_that_is_still_there_comes_back(play):
    Game.picture = menu(("Where is the hidden map?",), left=620)
    worker = play(mode="above", region=[0.1, 0.05, 0.9, 0.4])
    assert wait(lambda: worker.lines)
    worker.toggle_whole()
    assert wait(lambda: worker.shown and worker.shown[-1])
    worker.lines.clear()
    worker.toggle_whole()
    assert wait(lambda: worker.lines)
