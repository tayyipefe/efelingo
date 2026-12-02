"""Adding a translation patch from the window."""
import pytest
from PySide6.QtWidgets import QApplication, QFileDialog
from test_patch import NAME, ROWS, USABLE, locres, pak

from altyazitr import app as module
from altyazitr.settings import Settings


@pytest.fixture
def program(tmp_path, monkeypatch):
    qt = QApplication.instance() or QApplication([])
    monkeypatch.setattr(module, "APP_DIR", tmp_path)
    monkeypatch.setattr(module, "Hotkeys", lambda app, actions: type(
        "H", (), {"close": lambda self: None})())
    settings = Settings.load(tmp_path / "settings.json")
    settings.open_game("Jedi: Test")
    monkeypatch.setattr(module.Settings, "load", classmethod(lambda cls: settings))
    made = module.AltyaziApp(qt)
    made.tray.hide()
    yield made
    made._status_timer.stop()
    made._cache.close()
    made.window.close()


def choose(monkeypatch, path):
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (str(path), ""))


def test_patch_is_added_to_the_open_game(program, tmp_path, monkeypatch):
    path = tmp_path / "yama.pak"
    path.write_bytes(pak({NAME: locres(ROWS)}))
    choose(monkeypatch, path)
    program.add_pack_file()
    assert program._library.load("Jedi: Test").patched == USABLE
    assert f"{USABLE} yama yazısı" in program.window.games.state.text()
    shown = [program.window.games.list.item(i).text() for i in range(program.window.games.list.count())]
    assert any("Jedi: Test" in t and f"{USABLE} yama yazısı" in t for t in shown)


def test_patch_that_cannot_be_read_says_why(program, tmp_path, monkeypatch):
    path = tmp_path / "yama.pak"
    path.write_bytes(b"nonsense" * 99)
    choose(monkeypatch, path)
    program.add_pack_file()
    assert "Unreal" in program.window.games.state.text()


def test_a_packed_download_says_to_unpack_it_first(program, tmp_path, monkeypatch):
    path = tmp_path / "yama.rar"
    path.write_bytes(b"Rar!")
    choose(monkeypatch, path)
    program.add_pack_file()
    assert "arşiv" in program.window.games.state.text()
