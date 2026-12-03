"""The program is called Efelingo wherever the player sees its name."""
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from altyazitr import app as module
from altyazitr.saves import Saves
from altyazitr.settings import APP_NAME, Settings
from altyazitr.settings_window import SettingsWindow
from altyazitr.talks import History, Notebook

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


def test_name():
    assert APP_NAME == "Efelingo"


def test_old_name_is_nowhere_on_the_screen():
    for path in (ROOT / "pc" / "altyazitr").glob("*.py"):
        assert "Altyazı TR" not in path.read_text(encoding="utf-8"), path.name


def test_window_and_start_file_have_the_name(app, tmp_path):
    window = SettingsWindow(Settings.load(tmp_path / "s.json"), Notebook(tmp_path / "d.json"),
                            History(), Saves(tmp_path / "k.json"))
    assert window.windowTitle() == "Efelingo"
    window.close()
    assert [p.name for p in ROOT.glob("*.bat")] == ["Efelingo Baslat.bat"]


def test_settings_stay_where_they_were():
    assert module.APP_DIR.name == "AltyaziTR"      # the key and the settings are there


def test_icon_is_drawn(app):
    assert not module.make_icon().pixmap(32, 32).isNull()


def test_the_icon_is_a_blue_notebook_in_every_size(app):
    from altyazitr import app as module
    for size in (16, 32, 64, 256):
        picture = module.make_icon().pixmap(size, size).toImage()
        color = picture.pixelColor(picture.width() * 8 // 10, picture.height() * 8 // 10)
        assert picture.width() == size and color.blue() > color.red() + 20
