"""The icon of the program: on the taskbar, on the desktop and in the Start menu."""
import ctypes
import os
import struct
import subprocess
import time
from pathlib import Path

import pytest
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication, QWidget

from altyazitr import badge, shortcut
from altyazitr.settings import APP_NAME

ROOT = Path(__file__).resolve().parents[2]
SIZES = (16, 20, 24, 32, 40, 48, 64, 256)


@pytest.fixture(scope="module", autouse=True)
def app():
    yield QApplication.instance() or QApplication([])


def count(image, like):
    return sum(like(image.pixelColor(x, y)) for x in range(image.width()) for y in range(image.height()))


@pytest.mark.parametrize("size", SIZES)
def test_icon_has_a_blue_cover_and_a_big_golden_letter(size):
    image = badge.draw(size)
    whole = size * size
    gold = count(image, lambda c: c.alpha() > 200 and c.red() > 180 and c.blue() < 150)
    navy = count(image, lambda c: c.alpha() > 200 and c.blue() > c.red() + 30 and c.red() < 90)
    assert image.width() == image.height() == size
    assert gold / whole > 0.1 and navy / whole > 0.25
    assert image.pixelColor(size - 1, 0).alpha() < 60     # the corners stay empty


def test_icon_file_holds_every_size(tmp_path):
    path = tmp_path / "efelingo.ico"
    badge.save(path)
    data = path.read_bytes()
    zero, kind, number = struct.unpack_from("<3H", data)
    assert (zero, kind, number) == (0, 1, len(SIZES))
    for n, size in enumerate(SIZES):
        wide, _, _, _, _, bits, length, start = struct.unpack_from("<4B2H2I", data, 6 + 16 * n)
        assert wide == size % 256 and bits == 32
        picture = QImage.fromData(data[start:start + length], "PNG")
        assert picture.width() == size
    assert start + length == len(data)


def test_windows_knows_the_icon_without_asking_the_program():
    """The taskbar asks while the program is busy preparing; without this it shows an empty window."""
    user = ctypes.windll.user32
    user.GetClassLongPtrW.restype = ctypes.c_void_p
    user.GetClassLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    widget = QWidget()
    badge.dress(widget)
    for index, size in ((badge.BIG, 32), (badge.SMALL, 16)):
        seen = QImage.fromHICON(user.GetClassLongPtrW(int(widget.winId()), index))
        assert seen.width() == size
        assert count(seen, lambda c: c.red() > 180 and c.blue() < 150) > 0.1 * size * size
    widget.close()


def test_shortcut_has_the_icon_and_the_name_of_the_program(tmp_path):
    start, icon = tmp_path / "start.pyw", tmp_path / "e.ico"
    start.write_text("")
    badge.save(icon)
    place = tmp_path / "Efelingo.lnk"
    shortcut.make(place, Path(os.environ["COMSPEC"]), f'"{start}"', tmp_path, icon)
    seen = shortcut.read(place)
    assert Path(seen.pop("target")) == Path(os.environ["COMSPEC"])
    assert seen == {"arguments": f'"{start}"', "folder": str(tmp_path), "icon": str(icon), "id": APP_NAME}


def test_shortcut_is_replaced_not_doubled(tmp_path):
    place, icon = tmp_path / "Efelingo.lnk", tmp_path / "e.ico"
    badge.save(icon)
    for words in ("one", "two"):
        shortcut.make(place, Path(os.environ["COMSPEC"]), words, tmp_path, icon)
    assert shortcut.read(place)["arguments"] == "two"
    assert [p.name for p in tmp_path.glob("*.lnk")] == ["Efelingo.lnk"]


def test_shortcuts_go_to_the_desktop_and_the_start_menu(tmp_path, monkeypatch):
    monkeypatch.setattr(shortcut, "places", lambda: [tmp_path / "a", tmp_path / "b"])
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    made = shortcut.put(tmp_path / "data")
    assert made == [tmp_path / "a" / "Efelingo.lnk", tmp_path / "b" / "Efelingo.lnk"]
    seen = shortcut.read(made[0])
    assert Path(seen["target"]).name == "pythonw.exe" and ".venv" not in seen["target"]
    assert Path(seen["arguments"].strip('"')) == ROOT / "pc" / "start.pyw"
    assert Path(seen["icon"]) == tmp_path / "data" / "efelingo.ico" and Path(seen["icon"]).exists()


def test_start_opens_the_program_without_a_console(tmp_path):
    """Same promise as the start file: no black window, the libraries of the program."""
    pc = tmp_path / "pc"
    (pc / "altyazitr").mkdir(parents=True)
    (pc / "altyazitr" / "__init__.py").write_text("")
    out = tmp_path / "seen.txt"
    (pc / "altyazitr" / "app.py").write_text(
        "import ctypes, sys\nfrom pathlib import Path\n"
        f"Path(r'{out}').write_text(f'{{ctypes.windll.kernel32.GetConsoleWindow()}}|{{sys.prefix}}')\n")
    (pc / ".venv" / "Scripts").mkdir(parents=True)
    (pc / ".venv" / "pyvenv.cfg").write_text((ROOT / "pc" / ".venv" / "pyvenv.cfg").read_text())
    (pc / "start.pyw").write_text((ROOT / "pc" / "start.pyw").read_text(encoding="utf-8"))
    subprocess.run([str(shortcut.python()), str(pc / "start.pyw")], timeout=20, cwd=tmp_path)
    end = time.monotonic() + 15
    while not out.exists() and time.monotonic() < end:
        time.sleep(0.1)
    time.sleep(0.2)
    console, prefix = out.read_text().split("|")
    assert console == "0" and Path(prefix) == pc / ".venv"
