"""The opening film: a cursor turns the letters of the name into pictures."""
import io
import wave

import numpy as np
import pytest
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from altyazitr import intro as module
from altyazitr.intro import EXIT, Intro
from altyazitr import intro_logo as logo
from altyazitr.intro_film import Film
from altyazitr.intro_script import CLICKS, KEYS, LENGTH, POPS, STEPS, WORD, part
from altyazitr.intro_sound import make_sound, make_whoosh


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
    made.opened = []
    made.opening.connect(lambda: made.opened.append(1))
    made.resize(960, 540)
    yield made
    made.close()


def exit_in_steps(film):
    film._step()
    film.at = film._left + EXIT + 0.05
    film._step()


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
def test_film_is_short():
    assert 8 < LENGTH < 12


def test_every_step_is_over_before_the_film_is():
    for name, step in STEPS.items():
        assert 0 < step.start < step.end < LENGTH, name


def test_the_word_is_typed_before_it_is_changed():
    assert WORD == "Efelingo" and len(KEYS) == len(WORD)
    assert max(KEYS) < min(CLICKS) and max(CLICKS) < LENGTH and max(POPS) < LENGTH
    changes = ["pad left", "tail", "grow", "line", "by", "cover", "color"]
    starts = [STEPS[name].start for name in changes]
    assert starts == sorted(starts)


def test_a_step_goes_from_nothing_to_everything():
    step = STEPS["grow"]
    assert (part("grow", step.start - 1), part("grow", (step.start + step.end) / 2),
            part("grow", step.end + 1)) == pytest.approx((0, 0.5, 1))


# the letters -----------------------------------------------------------------------
def test_every_letter_stands_on_the_line(app):
    for name, path in logo.letters().items():
        box = path.boundingRect()
        assert abs(box.left()) < 25 and abs(box.right() - logo.WIDTH[name]) < 25, name
        assert box.bottom() < 290 if name == "g" else abs(box.bottom()) < 20, name


def test_the_n_becomes_a_gamepad_without_a_jump(app):
    before = logo.pad(0, 0, 0)
    for step in range(1, 11):
        now = logo.pad(step / 10, step / 10, step / 10)
        assert len(now) == len(before)
        assert max((a - b).manhattanLength() for a, b in zip(before, now)) < 90
        before = now
    xs = [q.x() for q in before]
    assert max(xs) - min(xs) > 740


def test_one_leg_at_a_time(app):
    still, left = logo.pad(0, 0, 0), logo.pad(1, 0, 0)
    foot = 3 * logo.SAMPLES      # of the right leg
    assert (still[foot] - left[foot]).manhattanLength() < 1
    assert (still[0] - left[0]).manhattanLength() > 20


def test_both_words_fit_into_the_bubble(app):
    for text in ("Hi", "Selam"):
        box = logo.word_in_bubble(text).boundingRect()
        corner = (box.width() ** 2 + box.height() ** 2) ** 0.5 / 2
        assert corner < logo.HOLE_RADIUS, text
        assert abs(box.center().x()) < 2 and abs(box.center().y()) < 2


def test_letters_never_touch(app):
    for pad, cover in ((0, 0), (1, 0), (1, 1)):
        starts, begin, end = logo.places(WORD, pad, cover)
        wide = [logo.PAD_WIDTH if c == "n" and pad else logo.WIDTH[c] for c in WORD]
        for n in range(len(WORD) - 1):
            assert starts[n + 1] - (starts[n] + wide[n]) > 30
        assert begin <= 0 < end
    starts, _, _ = logo.places(WORD, 1, 1)
    assert logo.COVER.right() < starts[1] - 20


@pytest.mark.parametrize("w, h", [(1920, 1080), (1366, 768), (2560, 1080), (3840, 2160)])
def test_the_whole_name_is_on_the_screen(app, w, h):
    film = Film()
    place = film.notebook_place(w, h)
    assert 0.05 * w < place.left() and place.top() > 0.1 * h and place.bottom() < 0.75 * h
    image = QImage(w, h, QImage.Format_RGB888)
    painter = QPainter(image)
    film.draw(painter, w, h, LENGTH)
    painter.end()
    data = np.frombuffer(image.constBits(), np.uint8).reshape(h, image.bytesPerLine())[:, :w * 3]
    dark = np.where(data.reshape(h, w, 3).min(axis=2) < 200)
    left, right = dark[1].min(), w - dark[1].max()
    assert abs(left - right) < 0.03 * w                  # in the middle
    assert dark[0].min() > 0.08 * h and dark[0].max() < 0.92 * h


# the window ------------------------------------------------------------------------
def test_every_step_shows_something_new(film):
    for name, step in STEPS.items():
        before, after = picture(film, step.start - 0.01), picture(film, step.end + 0.01)
        assert np.abs(before.astype(int) - after).max() > 60, name


def test_the_page_is_white_and_the_letters_are_black(film):
    shot = picture(film, 1.3)
    assert shot[270, 20 * 3:60 * 3].min() > 245 and shot.min() < 20
    assert (shot > 240).mean() > 0.8


def test_only_the_notebook_and_the_ink_get_colour(film):
    shot = picture(film, LENGTH - 0.1).astype(int)
    blue = (shot[:, 2::3] - shot[:, 0::3] > 40)
    gold = (shot[:, 0::3] - shot[:, 2::3] > 60)
    assert blue.sum() > 1500 and gold.sum() > 500
    assert np.where(gold)[1].max() < 960 * 0.3           # only the E
    early = picture(film, 1.3).astype(int)
    assert (early[:, 0::3] - early[:, 2::3] > 60).sum() == 0


def test_it_begins_dark(film):
    assert picture(film, 0.0).max() < 12 and picture(film, 0.4).max() > 240


def test_it_starts_with_sound_and_ends_by_itself(film):
    film.start()
    assert film.isVisible() and film.played[0].exists()
    film.at = LENGTH + 0.1
    film._step()
    assert film.opened == [1] and film.ended == [] and film.isVisible()
    exit_in_steps(film)
    assert film.ended == [1] and not film.isVisible()


@pytest.mark.parametrize("leave", [
    lambda film: QTest.keyClick(film, Qt.Key_Escape), lambda film: QTest.keyClick(film, Qt.Key_Space),
    lambda film: QTest.mouseClick(film, Qt.LeftButton)])
def test_a_key_or_a_click_ends_it_once(film, leave):
    film.start()
    film._timer.stop()
    leave(film)
    assert film.opened == [1] and film.ended == []       # the window opens behind the film
    exit_in_steps(film)
    film.finish()
    assert film.opened == [1] and film.ended == [1] and not film.isVisible()


def test_a_second_click_ends_it_at_once(film):
    film.start()
    QTest.mouseClick(film, Qt.LeftButton)
    QTest.mouseClick(film, Qt.LeftButton)
    assert film.ended == [1] and film.opened == [1] and film.played[-1] is None


def test_the_film_becomes_transparent_while_it_leaves(film):
    film.start()
    film._timer.stop()
    film.leave()
    seen = []
    for part in (0.1, 0.5, 0.8, 0.95):
        film._step()
        film.at = film._left + part * EXIT
        film._step()
        seen.append(film.windowOpacity())
    assert seen[0] > 0.98 and seen == sorted(seen, reverse=True) and seen[-1] < 0.2


def way_out(film):
    """A green window; gives back the film's picture at a part of its way out."""
    window = QPixmap(700, 400)
    window.fill(QColor(10, 200, 30))
    film.goal = lambda: (QRect(130, 70, 700, 400).translated(film.geometry().topLeft()), window)
    film.start()
    film._timer.stop()
    film.resize(960, 540)
    film.leave()
    film._step()
    return lambda part: picture(film, film._left + part * EXIT)


def green(shot):
    return ((shot[:, 1::3].astype(int) - shot[:, 0::3] > 60)
            & (shot[:, 1::3].astype(int) - shot[:, 2::3] > 60))


def test_the_window_opens_out_of_the_film_like_a_book(film):
    at = way_out(film)
    closed, half, late = green(at(0.3)).sum(), green(at(0.66)).sum(), green(at(0.99))
    assert closed < half < late.sum()
    rows, columns = np.where(late)
    assert abs(rows.min() - 70) < 6 and abs(columns.min() - 130) < 6
    assert abs(rows.max() - 469) < 6 and abs(columns.max() - 829) < 6


def test_first_there_is_a_closed_blue_notebook(film):
    shot = way_out(film)(0.34).astype(int)
    blue = (shot[:, 2::3] - shot[:, 0::3] > 25) & (shot[:, 2::3] > 60)
    rows, columns = np.where(blue)
    assert blue.sum() > 20000
    assert abs(columns.mean() - 480) < 60 and abs(rows.mean() - 270) < 40


def test_the_hint_is_gone_once_it_leaves(film):
    film.start()
    film._timer.stop()
    film.resize(960, 540)
    before = picture(film, 5.0)[-40:, 2400:].min()
    film.leave()
    assert before < 200 and picture(film, film._left or film.at)[-40:, 2400:].min() > 240


def test_the_notebook_of_the_name_is_the_one_that_opens(film):
    """At first it stands where it stood in the name, nothing jumps."""
    window = QPixmap(700, 400)
    window.fill(QColor(10, 200, 30))
    film.goal = lambda: (QRect(130, 70, 700, 400).translated(film.geometry().topLeft()), window)
    film.start()
    film._timer.stop()
    film.resize(960, 540)
    last = picture(film, LENGTH - 0.02).astype(int)[:480]
    film.leave()
    film._step()
    first = picture(film, film._left + 0.005 * EXIT).astype(int)[:480]
    assert np.abs(last - first).mean() < 0.6


def test_it_can_be_left_before_there_is_a_notebook(film):
    window = QPixmap(700, 400)
    window.fill(QColor(10, 200, 30))
    film.goal = lambda: (QRect(130, 70, 700, 400).translated(film.geometry().topLeft()), window)
    film.start()
    film._timer.stop()
    film.resize(960, 540)
    film.at = 2.0
    film.leave()
    film._step()
    shots = [picture(film, film._left + part * EXIT) for part in (0.05, 0.3, 0.6, 0.99)]
    assert green(shots[-1]).sum() > 200_000 and green(shots[0]).sum() == 0


def test_preparations_come_before_the_first_sound(film):
    order = []
    film.start(prepare=lambda: order.append(len(film.played)))
    QTest.qWait(250)
    assert order == [0] and len(film.played) == 1 and film.isVisible()


def test_a_preparation_that_fails_does_not_stop_the_film(film):
    def broken():
        raise RuntimeError
    film.start(prepare=broken)
    QTest.qWait(250)
    assert len(film.played) == 1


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


def test_the_way_out_has_a_short_soft_sound():
    with wave.open(io.BytesIO(make_whoosh())) as sound:
        assert 0.8 < sound.getnframes() / sound.getframerate() <= EXIT + 0.1
        data = np.frombuffer(sound.readframes(sound.getnframes()), np.int16)
    assert 0.1 < np.abs(data).max() / 32767 <= 0.45


# in the program ------------------------------------------------------------------------
class Program:
    def __init__(self, on=True, key="x"):
        self.calls = []
        self.settings = type("S", (), {"data": {"intro": on}, "gemini_key": key})()

    def start(self):
        self.calls.append("start")

    def open_settings(self):
        self.calls.append("window")

    def play_intro(self, then, prepare=None):
        self.calls.append("film")
        if prepare:
            prepare()
        self.calls.append("end")
        then()


@pytest.mark.parametrize("on, arguments, calls", [
    (True, [], ["film", "start", "end", "window"]), (False, [], ["start", "window"]),
    (True, ["--quiet"], ["start"])])
def test_program_opens_with_the_film(on, arguments, calls):
    from altyazitr.app import begin
    program = Program(on)
    begin(program, arguments)
    assert program.calls == calls


def test_question_for_the_key_waits_until_the_film_is_over():
    from altyazitr.app import begin
    program = Program(True, key="")
    begin(program, [])
    assert program.calls == ["film", "end", "start", "window"]


def test_the_offline_engine_is_loaded_after_gemini(monkeypatch):
    """Both load the same library; at the same time one of them failed now and then."""
    from types import SimpleNamespace

    from altyazitr import app as program
    order = []

    class Now:
        def __init__(self, target, daemon):
            self.start = target
    monkeypatch.setattr(program, "threading", SimpleNamespace(Thread=Now))
    program.AltyaziApp.start(SimpleNamespace(
        settings=SimpleNamespace(gemini_key="x"), _start_worker=lambda: order.append("gemini"),
        _prepare_offline=lambda: order.append("offline")))
    assert order == ["gemini", "offline"]
