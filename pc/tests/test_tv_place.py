"""Where the Turkish stands on the television: chosen on the laptop, for every game apart."""
import time

import pytest
from PySide6.QtWidgets import QApplication

from altyazitr import tv_control, tv_link
from altyazitr.saves import Saves
from altyazitr.settings import Settings
from altyazitr.settings_window import SettingsWindow
from altyazitr.talks import History, Notebook
from altyazitr.tv_control import TvControl, tv_spot

BOX = (0.3, 0.85, 0.4, 0.05)


@pytest.fixture(autouse=True, scope="module")
def app():
    yield QApplication.instance() or QApplication([])


@pytest.fixture
def settings(tmp_path):
    made = Settings.load(tmp_path / "settings.json")
    made.data["tv"].update(address="192.168.1.20", code="4321", send=True)
    return made


@pytest.fixture
def sent(monkeypatch):
    bodies = []

    def post(address, port, path, body, timeout=2.5):
        bodies.append(body)
        return {"ok": True}
    monkeypatch.setattr(tv_link, "post", post)
    monkeypatch.setattr(tv_control, "post", post)
    return bodies


@pytest.fixture
def control(settings, sent):
    made = TvControl(settings, lambda texts: texts, lambda: None)
    made.apply()
    yield made
    made.close()


@pytest.fixture
def window(settings, tmp_path):
    made = SettingsWindow(settings, Notebook(tmp_path / "d.json"), History(), Saves(tmp_path / "k.json"))
    yield made
    made.close()


def until(test, seconds=3.0):
    end = time.monotonic() + seconds
    while not test():
        assert time.monotonic() < end, "took too long"
        QApplication.processEvents()
        time.sleep(0.02)


def test_a_new_game_stands_under_the_english(settings):
    assert tv_spot(settings.profile) == ("below", 0.0)


@pytest.mark.parametrize("kind, value, spot", [
    ("below", 100, ("below", 0.15)), ("above", -100, ("above", -0.15)), ("below", 0, ("below", 0.0)),
    ("fixed", -100, ("fixed", 0.0)), ("fixed", 100, ("fixed", 1.0)), ("fixed", 0, ("fixed", 0.5))])
def test_the_ruler_is_turned_into_a_place(settings, kind, value, spot):
    settings.profile["tv_place"] = kind
    settings.profile["tv_moves"][kind] = value
    seen = tv_spot(settings.profile)
    assert seen[0] == spot[0] and seen[1] == pytest.approx(spot[1])


def test_the_place_goes_along_with_every_subtitle(settings, control, sent):
    settings.profile["tv_place"] = "above"
    settings.profile["tv_moves"]["above"] = -20
    control.show("Run!", "Koş!", BOX)
    until(lambda: sent)
    assert sent[-1]["place"] == "above" and sent[-1]["move"] == pytest.approx(-0.03)
    assert sent[-1]["turkish"] == "Koş!" and sent[-1]["box"] == list(BOX)


def test_every_game_has_its_own_place(settings):
    settings.open_game("Jedi")
    settings.profile["tv_place"] = "fixed"
    settings.profile["tv_moves"]["fixed"] = 40
    settings.open_game("LEGO The Hobbit")
    assert tv_spot(settings.profile) == ("below", 0.0)
    settings.open_game("Jedi")
    assert tv_spot(settings.profile)[0] == "fixed"


def test_moving_shows_a_sample_which_goes_away(settings, control, sent):
    control.sample_ms = 150
    control.sample()
    until(lambda: sent)
    assert sent[-1]["turkish"] and not sent[-1]["hide"] and sent[-1]["place"] == "below"
    until(lambda: sent[-1]["hide"])


def test_the_sample_stands_where_the_last_english_was(control, sent):
    control.show("Run!", "Koş!", BOX)
    until(lambda: sent)
    control.show("", "", None)
    until(lambda: sent[-1]["hide"])
    control.sample()
    until(lambda: not sent[-1]["hide"])
    assert sent[-1]["box"] == list(BOX)


def test_a_real_subtitle_moves_instead_of_a_sample(settings, control, sent):
    control.show("Run!", "Koş!", BOX)
    until(lambda: sent)
    settings.profile["tv_moves"]["below"] = 50
    control.sample()
    until(lambda: len(sent) == 2)
    assert sent[-1]["turkish"] == "Koş!" and sent[-1]["move"] == pytest.approx(0.075)


def test_the_end_of_a_sample_never_hides_a_real_subtitle(control, sent):
    control.sample_ms = 150
    control.sample()
    until(lambda: sent)
    control.show("Run!", "Koş!", BOX)
    end = time.monotonic() + 0.6
    while time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(0.02)
    assert sent[-1]["turkish"] == "Koş!" and not sent[-1]["hide"]


def test_a_sample_without_a_television_says_what_to_do(settings, control, sent):
    told = []
    control.told.connect(told.append)
    settings.data["tv"]["send"] = False
    control.apply()
    control.sample()
    assert "gönder" in told[-1] and not sent


# the page ------------------------------------------------------------------------
def test_the_page_keeps_the_place_of_the_open_game(settings, window):
    page, moved = window.tv, []
    page.moved.connect(lambda: moved.append(True))
    page.stand.button("fixed").click()
    page.move_ruler.setValue(30)
    assert settings.profile["tv_place"] == "fixed" and settings.profile["tv_moves"]["fixed"] == 30
    assert settings.profile["tv_moves"]["below"] == 0      # every choice keeps its own
    assert moved
    page.stand.button("below").click()
    assert page.move_ruler.value() == 0


def test_the_page_shows_the_place_of_the_game_that_is_opened(settings, window):
    settings.profile["tv_place"] = "above"
    settings.profile["tv_moves"]["above"] = -40
    window.tv.reload()
    assert window.tv.stand.value() == "above" and window.tv.move_ruler.value() == -40


def test_reading_the_settings_sends_nothing(settings, window):
    moved = []
    window.tv.moved.connect(lambda: moved.append(True))
    settings.profile["tv_place"] = "above"
    window.tv.reload()
    assert moved == []


def test_the_button_asks_for_a_sample(window):
    moved = []
    window.tv.moved.connect(lambda: moved.append(True))
    window.tv.look.click()
    assert moved


def test_opening_another_game_shows_its_place(settings, window):
    settings.open_game("Jedi")
    settings.profile["tv_place"] = "fixed"
    window._game_opened()
    assert window.tv.stand.value() == "fixed"
    settings.open_game("LEGO The Hobbit")
    window._game_opened()
    assert window.tv.stand.value() == "below"
