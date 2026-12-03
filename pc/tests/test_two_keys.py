"""The keys Ctrl+Alt+F and Ctrl+Alt+R in the whole program."""
import pytest
from PySide6.QtWidgets import QApplication

from altyazitr import app as module
from altyazitr.full_overlay import Item
from altyazitr.settings import Settings
from altyazitr.window_finder import Rect

ITEM = Item("Yeni Oyun", (0.1, 0.1, 0.2, 0.04), (20, 20, 20), 0.04, False)


class Worker:
    def __init__(self):
        self.pressed, self.sees_game = 0, True

    def toggle_whole(self):
        self.pressed += 1


@pytest.fixture
def program(tmp_path, monkeypatch):
    qt, keys = QApplication.instance() or QApplication([]), {}
    monkeypatch.setattr(module, "APP_DIR", tmp_path)
    monkeypatch.setattr(module, "Hotkeys", lambda app, actions: keys.update(actions) or type(
        "H", (), {"close": lambda self: None})())
    settings = Settings.load(tmp_path / "settings.json")
    monkeypatch.setattr(module.Settings, "load", classmethod(lambda cls: settings))
    made = module.AltyaziApp(qt, show_in_capture=True)
    made.tray.hide()
    made.keys = keys
    yield made
    made._status_timer.stop()
    made.page.close()
    made.card.close()
    made._cache.close()
    made.window.close()


def labels(menu):
    out = []
    for action in menu.actions():
        out += [action.text()] + (labels(action.menu()) if action.menu() else [])
    return out


def test_both_keys_are_there_next_to_the_old_ones(program):
    assert set(program.keys) == {"T", "M", "H", "L", "K", "F", "R"}


def test_both_stand_in_the_menu(program):
    texts = labels(program._menu)
    assert any("Ctrl+Alt+F" in t for t in texts) and any("Ctrl+Alt+R" in t for t in texts)


def test_every_key_is_explained_in_the_window(program):
    from PySide6.QtWidgets import QLabel
    shown = {w.text() for w in program.window.subtitle.findChildren(QLabel)}
    assert {f"Ctrl+Alt+{letter}" for letter in program.keys} <= shown


def test_f_asks_the_worker(program):
    program._worker = Worker()
    program.keys["F"]()
    assert program._worker.pressed == 1
    program._worker = None
    program.keys["F"]()          # the program is still starting
    assert program.card.isVisible() and program.card.words


def test_whole_screen_is_drawn_and_goes_away(program):
    program.page.follow(Rect(0, 0, 1280, 720))
    program.show_whole([ITEM])
    assert program.page.items == [ITEM] and program.page.isVisible()
    program.show_whole(None)
    assert program.page.items == []


def test_note_goes_when_the_turkish_comes(program):
    program.page.follow(Rect(0, 0, 1280, 720))
    program.card.say("Ekran çevriliyor")
    program.show_whole([])
    assert program.card.isVisible()          # nothing came yet
    program.show_whole([ITEM])
    assert not program.card.isVisible()


def test_last_talk_stays_when_the_turkish_of_the_screen_comes(program):
    program.history.add("1", "Hello", "Selam")
    program.keys["R"]()
    program.show_whole([ITEM])
    assert program.card.isVisible()


def test_r_shows_the_last_talk(program):
    program.history.add("1", "Hello", "Selam")
    program.history.add("2", "Where is the map?", "Harita nerede?")
    program.keys["R"]()
    assert program.card.talk.turkish == "Harita nerede?"
    program.keys["R"]()
    assert program.card.talk.turkish == "Selam"


def test_hidden_subtitles_hide_the_screen_too(program):
    program.keys["H"]()
    assert program.page._hidden
    program.keys["H"]()
    assert not program.page._hidden


def test_new_look_is_used_at_once(program):
    program.settings.profile["style"] = "box"
    program._apply_look()
    assert program.page._profile["style"] == "box"
