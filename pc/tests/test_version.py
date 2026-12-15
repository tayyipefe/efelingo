"""The version: one number on every platform, written small in the notebook's lower right corner."""
import re
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from altyazitr.saves import Saves
from altyazitr.settings import VERSION, Settings, version_label
from altyazitr.settings_window import SettingsWindow
from altyazitr.talks import History, Notebook

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


def test_label_reads_like_the_phone():
    assert version_label() == f"Sürüm {VERSION}"


def test_android_carries_the_same_version():
    gradle = (ROOT / "tv" / "app" / "build.gradle.kts").read_text(encoding="utf-8")
    assert re.search(r'versionName = "([^"]+)"', gradle).group(1) == VERSION


def test_iphone_carries_the_same_version():
    project = (ROOT / "ios" / "project.yml").read_text(encoding="utf-8")
    assert set(re.findall(r'MARKETING_VERSION: "([^"]+)"', project)) == {VERSION}


def test_window_writes_the_version_in_the_lower_right_corner(app, tmp_path):
    window = SettingsWindow(Settings.load(tmp_path / "settings.json"), Notebook(tmp_path / "defter.json"),
                            History(), Saves(tmp_path / "kayitlar.json"))
    window.show()
    QApplication.processEvents()
    try:
        assert window.version.text() == f"Sürüm {VERSION}"
        assert window.version.isVisible()
        box = window.version.geometry()
        assert box.right() > window.width() * 0.75
        assert box.bottom() > window.height() * 0.85
        assert window.rect().contains(box)
    finally:
        window.close()
