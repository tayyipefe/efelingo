"""Saved settings and the way back to the first settings."""
import json

import pytest
from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox

from altyazitr.saves import AUTO, Saves
from altyazitr.settings import GENERAL, HOBBIT, Settings
from altyazitr.settings_window import SettingsWindow
from altyazitr.talks import History, Notebook


@pytest.fixture
def settings(tmp_path):
    made = Settings.load(tmp_path / "settings.json")
    made.data.update(gemini_key="secret", private=["My Name"])
    made.open_game("Jedi")
    return made


@pytest.fixture
def saves(tmp_path):
    return Saves(tmp_path / "kayitlar.json")


def names(saves):
    return [s.name for s in saves.all()]


# saving ------------------------------------------------------------------------
def test_save_and_come_back(settings, saves):
    settings.profile.update(scale=1.4, language="tr")
    settings.data["engine"] = "local"
    saves.add("Büyük yazı", settings)
    settings.profile.update(scale=0.8, language="both")
    settings.data["engine"] = "gemini"
    saves.load("Büyük yazı", settings)
    assert (settings.profile["scale"], settings.profile["language"]) == (1.4, "tr")
    assert settings.data["engine"] == "local"


def test_save_brings_its_game_back(settings, saves):
    saves.add("Jedi hali", settings)
    settings.open_game(HOBBIT["game"])
    saves.load("Jedi hali", settings)
    assert settings.profile["game"] == "Jedi"


def test_later_changes_do_not_reach_the_save(settings, saves):
    saves.add("A", settings)
    settings.profile["names"].append("Cal")
    saves.load("A", settings)
    assert settings.profile["names"] == []
    settings.profile["names"].append("Bode")
    saves.load("A", settings)
    assert settings.profile["names"] == []


def test_key_and_hidden_texts_are_never_in_a_save(settings, saves, tmp_path):
    saves.add("A", settings)
    written = (tmp_path / "kayitlar.json").read_text(encoding="utf-8")
    assert "secret" not in written and "My Name" not in written
    settings.data["private"] = ["My Name", "Other"]
    saves.load("A", settings)
    assert settings.data["gemini_key"] == "secret"
    assert settings.data["private"] == ["My Name", "Other"]


def test_games_added_after_the_save_stay(settings, saves):
    saves.add("A", settings)
    settings.open_game("Later Game")
    saves.load("A", settings)
    assert "Later Game" in settings.profile_names


def test_saves_survive_a_restart_newest_first(settings, saves, tmp_path):
    saves.add("A", settings)
    saves.add("B", settings)
    assert names(Saves(tmp_path / "kayitlar.json")) == ["B", "A"]


def test_same_name_replaces(settings, saves):
    saves.add("A", settings)
    settings.profile["scale"] = 1.3
    saves.add("A", settings)
    assert names(saves) == ["A"]
    settings.profile["scale"] = 1.0
    saves.load("A", settings)
    assert settings.profile["scale"] == 1.3


def test_remove(settings, saves, tmp_path):
    saves.add("A", settings)
    saves.remove("A")
    assert names(saves) == [] and names(Saves(tmp_path / "kayitlar.json")) == []


def test_loading_can_be_undone(settings, saves):
    saves.add("A", settings)
    settings.profile["scale"] = 1.5
    saves.load("A", settings)
    saves.load(AUTO, settings)
    assert settings.profile["scale"] == 1.5


@pytest.mark.parametrize("name", ["", "   "])
def test_name_is_needed(settings, saves, name):
    with pytest.raises(ValueError):
        saves.add(name, settings)


@pytest.mark.parametrize("content", ["{broken", "5", '[{"name": 3}]', '[{"name": "x", "data": 4}]',
                                     '[{"name": "x", "data": {"profiles": [1, {}]}}]'])
def test_damaged_file_does_not_stop_the_program(settings, tmp_path, content):
    path = tmp_path / "kayitlar.json"
    path.write_text(content, encoding="utf-8")
    saves = Saves(path)
    for one in saves.all():
        saves.load(one.name, settings)
    assert settings.profile["game"]


# first settings ------------------------------------------------------------------
def test_reset_of_one_game_leaves_the_others(settings):
    settings.profile.update(scale=1.5, language="tr", place="own", names=["Cal"])
    settings.open_game(HOBBIT["game"])
    settings.profile["scale"] = 1.4
    settings.open_game("Jedi")
    settings.reset_game()
    assert (settings.profile["scale"], settings.profile["language"], settings.profile["place"]) == (
        1.0, "both", "up")
    assert settings.profile["mode"] == "full" and settings.profile["region"] == [0, 0, 1, 1]
    assert settings.profile["names"] == ["Cal"]      # words the player wrote stay
    settings.open_game(HOBBIT["game"])
    assert settings.profile["scale"] == 1.4


def test_reset_of_the_known_games_brings_their_own_start(settings):
    settings.open_game(HOBBIT["game"])
    settings.profile.update(ocr_fixes=[], names=[], mode="above")
    settings.reset_game()
    assert settings.profile["ocr_fixes"] == HOBBIT["ocr_fixes"] and settings.profile["mode"] == "full"
    settings.open_game(GENERAL["game"])
    settings.profile["mode"] = "above"
    settings.reset_game()
    assert settings.profile["mode"] == GENERAL["mode"]


def test_reset_of_everything(settings):
    settings.profile["scale"] = 1.5
    settings.data.update(engine="offline", read_pictures=False)
    settings.reset_all()
    assert settings.profile["game"] == "Jedi" and settings.profile["scale"] == 1.0
    assert settings.data["engine"] == "gemini" and settings.data["read_pictures"]
    assert settings.data["gemini_key"] == "secret" and settings.data["private"] == ["My Name"]


def test_reset_game_is_not_tied_to_the_constants(settings):
    settings.open_game(HOBBIT["game"])
    settings.reset_game()
    settings.profile["names"].append("Neu")
    assert "Neu" not in HOBBIT["names"]


# the page ------------------------------------------------------------------------
@pytest.fixture
def window(settings, saves, tmp_path):
    QApplication.instance() or QApplication([])
    made = SettingsWindow(settings, Notebook(tmp_path / "d.json"), History(), saves)
    yield made
    made.close()


def rows(page):
    return [page.list.item(i).text() for i in range(page.list.count())]


def test_save_button(window, saves, monkeypatch):
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("Benimki", True))
    window.saves.save.click()
    assert names(saves) == ["Benimki"] and "Benimki" in rows(window.saves)[0]


def test_save_button_asks_before_it_replaces(window, settings, saves, monkeypatch):
    saves.add("Benimki", settings)
    settings.profile["scale"] = 1.4
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("Benimki", True))
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.No)
    window.saves.save.click()
    saves.load("Benimki", settings)
    assert settings.profile["scale"] == 1.0


def test_load_button_shows_the_saved_settings_everywhere(window, settings, saves, qt_signal):
    saves.add("A", settings)
    settings.profile["scale"] = 1.4
    window.reload()
    window.saves.list.setCurrentRow(0)
    started = qt_signal(window.engine_changed)
    window.saves.load.click()
    assert settings.profile["scale"] == 1.0 and started
    assert window.subtitle.scale.value() == 100


@pytest.fixture
def qt_signal():
    def listen(signal):
        calls = []
        signal.connect(lambda *a: calls.append(a))
        return calls
    return listen


def test_remove_button(window, settings, saves, monkeypatch):
    saves.add("A", settings)
    window.reload()
    window.saves.list.setCurrentRow(0)
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    window.saves.remove.click()
    assert names(saves) == []


def test_buttons_need_a_chosen_save(window):
    assert not window.saves.load.isEnabled() and not window.saves.remove.isEnabled()


def test_reset_button_can_be_undone(window, settings, saves, monkeypatch):
    settings.profile["scale"] = 1.4
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    window.saves.reset_game.click()
    assert settings.profile["scale"] == 1.0 and window.subtitle.scale.value() == 100
    saves.load(AUTO, settings)
    assert settings.profile["scale"] == 1.4


def test_reset_button_asks_first(window, settings, monkeypatch):
    settings.profile["scale"] = 1.4
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.No)
    window.saves.reset_game.click()
    window.saves.reset_all.click()
    assert settings.profile["scale"] == 1.4


def test_reset_is_written_to_the_file(window, settings, monkeypatch):
    settings.profile["scale"] = 1.4
    settings.save()
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    window.saves.reset_all.click()
    window.save_now()
    data = json.loads(settings.path.read_text(encoding="utf-8"))
    assert all(p["scale"] == 1.0 for p in data["profiles"])


def test_intro_can_be_switched_off(window, settings, qt_signal):
    assert settings.data["intro"] is True
    window.saves.intro.setChecked(False)
    assert settings.data["intro"] is False
    asked = qt_signal(window.intro_requested)
    window.saves.watch.click()
    assert asked
