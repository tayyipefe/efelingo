"""The opening film: a studio sign, the credits, the star and the name of the program."""
import io
import wave

import numpy as np
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from altyazitr import intro as module
from altyazitr.intro import Intro
from altyazitr.intro_script import CREDITS, LENGTH, SCENES, credit_place, scene_at
from altyazitr.intro_sound import make_sound


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


@pytest.fixture
def film(app, tmp_path, monkeypatch):
    played = []
    monkeypatch.setattr(module, "play", lambda path: played.append(path))
    monkeypatch.setattr(module, "silence", lambda: played.append(None))
    made = Intro(tmp_path)
    made.played = played
    made.ended = []
    made.finished.connect(lambda: made.ended.append(1))
    made.resize(960, 540)
    yield made
    made.close()


def picture(film, at):
    film.at = at
    image = QImage(film.size(), QImage.Format_RGB888)
    image.fill(Qt.black)
    painter = QPainter(image)
    film.draw(painter, image.width(), image.height())
    painter.end()
    return np.frombuffer(image.constBits(), np.uint8).reshape(
        image.height(), image.bytesPerLine())[:, :image.width() * 3].copy()


# what is shown when --------------------------------------------------------------
def test_everybody_who_made_it_is_efe():
    assert len(CREDITS) >= 8
    assert {name for _, name, _ in CREDITS} == {"EFE"}
    assert {"YÖNETMEN", "SENARYO", "YAZILIM", "ÇEVİRİ"} <= {role for role, _, _ in CREDITS}


def test_scenes_follow_each_other_without_a_hole():
    assert SCENES[0].start == 0
    for one, two in zip(SCENES, SCENES[1:]):
        assert two.start == pytest.approx(one.start + one.length)
    assert LENGTH == pytest.approx(SCENES[-1].start + SCENES[-1].length)


def test_film_is_short():
    assert 10 < LENGTH < 16


def test_order_is_studio_credits_star_title():
    kinds = list(dict.fromkeys(s.kind for s in SCENES))
    assert kinds == ["studio", "credit", "star", "title"]
    assert SCENES[-1].name == "EFELINGO"


def test_scene_at_a_moment():
    assert scene_at(0.1)[0].kind == "studio"
    scene, part = scene_at(SCENES[3].start + SCENES[3].length / 2)
    assert scene is SCENES[3] and part == pytest.approx(0.5)
    assert scene_at(LENGTH + 5)[0] is SCENES[-1]


def test_name_stands_beside_the_job():
    for number in range(len(CREDITS)):
        role, name, y = credit_place(number, role_width=500, name_width=520, w=1920, h=1080)
        assert role + 250 < name - 260                       # job left, EFE right, no touching
        assert 0 < role - 250 and name + 260 < 1920          # both on the screen
        assert 1080 * 0.25 < y < 1080 * 0.75


def test_credits_change_their_place():
    places = [credit_place(n, 400, 500, 1920, 1080) for n in range(4)]
    assert all(one != two for one, two in zip(places, places[1:]))


# the window ------------------------------------------------------------------------
def test_every_scene_shows_something(film):
    for scene in SCENES:
        assert picture(film, scene.start + scene.length * 0.5).max() > 150, scene


def test_film_moves(film):
    for scene in SCENES:
        a = picture(film, scene.start + scene.length * 0.3)
        b = picture(film, scene.start + scene.length * 0.6)
        assert np.abs(a.astype(int) - b).max() > 30, scene


def test_it_starts_with_sound_and_ends_by_itself(film):
    film.start()
    assert film.isVisible() and film.played[0].exists()
    film.at = LENGTH + 0.1
    film._step()
    assert film.ended == [1] and not film.isVisible() and film.played[-1] is None


@pytest.mark.parametrize("leave", [
    lambda film: QTest.keyClick(film, Qt.Key_Escape), lambda film: QTest.keyClick(film, Qt.Key_Space),
    lambda film: QTest.mouseClick(film, Qt.LeftButton)])
def test_a_key_or_a_click_ends_it_once(film, leave):
    film.start()
    leave(film)
    film.finish()
    assert film.ended == [1] and not film.isVisible() and film.played[-1] is None


def test_without_sound_the_film_still_plays(film, monkeypatch):
    def broken(*_):
        raise OSError
    monkeypatch.setattr(module, "make_sound", broken)
    film.start()
    assert film.isVisible() and film.played == []


def test_the_sound_file_is_made_once(film, tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(module, "make_sound", lambda: calls.append(1) or b"RIFF")
    film.start()
    Intro(tmp_path).start()
    assert calls == [1]


# the sound ---------------------------------------------------------------------------
def test_sound_is_as_long_as_the_film_and_not_too_loud():
    with wave.open(io.BytesIO(make_sound())) as sound:
        rate, frames = sound.getframerate(), sound.getnframes()
        data = np.frombuffer(sound.readframes(frames), np.int16)
    assert frames / rate == pytest.approx(LENGTH, abs=0.5)
    assert 0.2 < np.abs(data).max() / 32767 <= 0.6
    second = data[rate:2 * rate].astype(float)
    assert np.sqrt((second ** 2).mean()) > 200       # something is heard from the start


# in the program ------------------------------------------------------------------------
class Program:
    def __init__(self, on=True):
        self.calls = []
        self.settings = type("S", (), {"data": {"intro": on}})()

    def start(self):
        self.calls.append("start")

    def open_settings(self):
        self.calls.append("window")

    def play_intro(self, then):
        self.calls.append("film")
        then()


@pytest.mark.parametrize("on, arguments, calls", [
    (True, [], ["film", "start", "window"]), (False, [], ["start", "window"]),
    (True, ["--quiet"], ["start"])])
def test_program_opens_with_the_film(on, arguments, calls):
    from altyazitr.app import begin
    program = Program(on)
    begin(program, arguments)
    assert program.calls == calls
