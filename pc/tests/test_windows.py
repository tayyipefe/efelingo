import numpy as np
import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from altyazitr.area_picker import AreaPicker
from altyazitr.settings import PRESET_REGIONS, Settings
from altyazitr.settings_window import SettingsWindow


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


@pytest.fixture
def picker(app):
    window = AreaPicker(np.zeros((540, 960, 3), np.uint8), [0.1, 0.75, 0.9, 0.96])
    window.resize(960, 540)
    window.show()
    yield window
    window.close()


def drag(widget, start, end):
    QTest.mousePress(widget, Qt.LeftButton, pos=QPoint(*start))
    QTest.mouseMove(widget, QPoint(*end))
    QTest.mouseRelease(widget, Qt.LeftButton, pos=QPoint(*end))


def test_drawn_area_is_saved_as_ratios(picker):
    saved = []
    picker.picked.connect(saved.append)
    drag(picker, (96, 270), (864, 486))
    QTest.keyClick(picker, Qt.Key_Return)
    assert saved[0] == pytest.approx([0.1, 0.5, 0.9, 0.9], abs=0.01)


def test_area_drawn_backwards_is_turned_around(picker):
    saved = []
    picker.picked.connect(saved.append)
    drag(picker, (864, 486), (96, 270))
    QTest.keyClick(picker, Qt.Key_Return)
    assert saved[0] == pytest.approx([0.1, 0.5, 0.9, 0.9], abs=0.01)


def test_tiny_area_is_ignored(picker):
    saved = []
    picker.picked.connect(saved.append)
    drag(picker, (100, 100), (103, 102))
    QTest.keyClick(picker, Qt.Key_Return)
    assert saved[0] == pytest.approx([0.1, 0.75, 0.9, 0.96])


def test_escape_saves_nothing(picker):
    saved = []
    picker.picked.connect(saved.append)
    drag(picker, (96, 270), (864, 486))
    QTest.keyClick(picker, Qt.Key_Escape)
    assert saved == []


@pytest.fixture
def window(app, tmp_path):
    settings = Settings.load(tmp_path / "settings.json")
    settings.select_profile("LEGO The Hobbit")
    win = SettingsWindow(settings)
    yield win
    win.close()


def test_every_look_option_changes_the_profile(window):
    window.mode.setCurrentIndex(window.mode.findData("cover"))
    window.opacity.setValue(35)
    window.font_size.setValue(44)
    window.background.setCurrentIndex(window.background.findData("lacivert"))
    window.outline.setChecked(False)
    window.gap.setValue(25)
    profile = window.settings.profile
    assert (profile["mode"], profile["opacity"], profile["font_size"], profile["background"],
            profile["outline"], profile["gap"]) == ("cover", 0.35, 44, "lacivert", False, 25)


def test_change_is_announced_and_kept_on_disk(window):
    seen = []
    window.look_changed.connect(lambda: seen.append(1))
    window.font_size.setValue(41)
    assert seen
    window.save_now()
    assert Settings.load(window.settings.path).profile["font_size"] == 41


def test_switching_the_profile_loads_its_values(window):
    window.font_size.setValue(44)
    window.settings.add_profile("Oyun B")
    window.reload_profiles()
    assert window.font_size.value() == 30
    window.profile_box.setCurrentText("LEGO The Hobbit")
    assert window.font_size.value() == 44
    assert window.settings.profile["game"] == "LEGO The Hobbit"


def test_preset_area_is_applied(window):
    window.preset.setCurrentText("Alt sol")
    window.use_preset.click()
    assert window.settings.profile["region"] == PRESET_REGIONS["Alt sol"]


def test_preset_lists_are_not_shared_between_profiles(window):
    window.preset.setCurrentText("Alt sol")
    window.use_preset.click()
    window.settings.profile["region"][0] = 0.4
    assert PRESET_REGIONS["Alt sol"][0] == 0.02


def test_names_are_read_line_by_line(window):
    window.names.setPlainText("Jin Sakai\n\n  Yuna \n")
    assert window.settings.profile["names"] == ["Jin Sakai", "Yuna"]


def test_position_reset(window):
    window.settings.profile["offset"] = [0.2, 0.1]
    window.reset_offset.click()
    assert window.settings.profile["offset"] == [0.0, 0.0]


def test_key_is_never_shown_as_text(window):
    window.settings.data["gemini_key"] = "gizli-anahtar"
    window.reload()
    from PySide6.QtWidgets import QLabel, QLineEdit, QPlainTextEdit
    texts = [w.text() for w in window.findChildren(QLabel)]
    texts += [w.text() for w in window.findChildren(QLineEdit)]
    texts += [w.toPlainText() for w in window.findChildren(QPlainTextEdit)]
    assert not any("gizli-anahtar" in t for t in texts)


def test_reading_from_pictures_can_be_turned_off(window):
    seen = []
    window.engine_changed.connect(lambda: seen.append(1))
    assert window.pictures.isChecked()
    window.pictures.click()
    assert window.settings.data["read_pictures"] is False
    QTest.qWait(1300)
    assert seen


def test_picture_option_is_grey_without_gemini(window):
    window.engine.setCurrentIndex(window.engine.findData("offline"))
    assert not window.pictures.isEnabled()
    window.engine.setCurrentIndex(window.engine.findData("gemini"))
    assert window.pictures.isEnabled()


def test_option_shows_the_saved_choice(app, tmp_path):
    settings = Settings.load(tmp_path / "settings.json")
    settings.data["read_pictures"] = False
    win = SettingsWindow(settings)
    assert not win.pictures.isChecked()
    win.close()
