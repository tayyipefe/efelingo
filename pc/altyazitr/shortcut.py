"""Efelingo on the desktop and in the Start menu. Run: python -m altyazitr.shortcut"""
import ctypes
import sys
from ctypes import wintypes
from pathlib import Path

from PySide6.QtCore import QStandardPaths
from PySide6.QtWidgets import QApplication

from . import badge
from .settings import APP_DIR, APP_NAME

PC = Path(__file__).resolve().parents[1]
ABOUT = "Oyundaki İngilizce yazıları Türkçe gösterir"
TEXT = 31        # VT_LPWSTR


class _Guid(ctypes.Structure):
    _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]

    def __init__(self, text: str):
        super().__init__()
        ctypes.windll.ole32.CLSIDFromString(text, ctypes.byref(self))


class _Key(ctypes.Structure):
    _fields_ = [("group", _Guid), ("number", wintypes.DWORD)]


class _Value(ctypes.Structure):
    _fields_ = [("kind", ctypes.c_ushort), ("room", ctypes.c_ushort * 3),
                ("text", ctypes.c_wchar_p), ("more", ctypes.c_void_p)]


LINK_CLASS = _Guid("{00021401-0000-0000-C000-000000000046}")
LINK = _Guid("{000214F9-0000-0000-C000-000000000046}")
FILE = _Guid("{0000010B-0000-0000-C000-000000000046}")
STORE = _Guid("{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}")
APP_ID = _Key(_Guid("{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}"), 5)     # System.AppUserModel.ID


class _Com:
    """A Windows object; `call(number, ...)` uses the function at that place of its table."""

    def __init__(self, pointer: ctypes.c_void_p):
        self.pointer = pointer

    def call(self, number: int, *arguments) -> None:
        table = ctypes.cast(ctypes.cast(self.pointer, ctypes.POINTER(ctypes.c_void_p))[0],
                            ctypes.POINTER(ctypes.c_void_p))
        kinds = [ctypes.c_int if isinstance(a, int) else ctypes.c_wchar_p if isinstance(a, str)
                 else ctypes.c_void_p for a in arguments]
        ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *kinds)(table[number])(
            self.pointer, *arguments)

    def other(self, kind: _Guid) -> "_Com":
        found = ctypes.c_void_p()
        self.call(0, ctypes.byref(kind), ctypes.byref(found))
        return _Com(found)

    def leave(self) -> None:
        table = ctypes.cast(ctypes.cast(self.pointer, ctypes.POINTER(ctypes.c_void_p))[0],
                            ctypes.POINTER(ctypes.c_void_p))
        ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(table[2])(self.pointer)


def _link() -> _Com:
    ole = ctypes.windll.ole32
    ole.CoInitialize(None)
    found = ctypes.c_void_p()
    ctypes.HRESULT(ole.CoCreateInstance(ctypes.byref(LINK_CLASS), None, 1, ctypes.byref(LINK),
                                        ctypes.byref(found)))
    if not found:
        raise OSError("Windows kısayol nesnesini vermedi")
    return _Com(found)


def make(place: Path, target: Path, arguments: str, folder: Path, icon: Path) -> None:
    link = _link()
    link.call(20, str(target))
    link.call(11, arguments)
    link.call(9, str(folder))
    link.call(7, ABOUT)
    link.call(17, str(icon), 0)
    store = link.other(STORE)        # the same id as the program, so the taskbar knows it
    value = _Value(kind=TEXT, text=APP_NAME)
    store.call(6, ctypes.byref(APP_ID), ctypes.byref(value))
    store.call(7)
    file = link.other(FILE)
    file.call(6, str(place), 1)
    for part in (file, store, link):
        part.leave()


def read(place: Path) -> dict[str, str]:
    link = _link()
    file, room = link.other(FILE), 1024
    file.call(5, str(place), 0)
    out, text, number = {}, ctypes.create_unicode_buffer(room), ctypes.c_int()
    link.call(3, text, room, None, 4)        # 4: the path as it was written
    out["target"] = text.value
    link.call(10, text, room)
    out["arguments"] = text.value
    link.call(8, text, room)
    out["folder"] = text.value
    link.call(16, text, room, ctypes.byref(number))
    out["icon"] = text.value
    store, value = link.other(STORE), _Value()
    store.call(5, ctypes.byref(APP_ID), ctypes.byref(value))
    out["id"] = value.text if value.kind == TEXT else ""
    for part in (store, file, link):
        part.leave()
    return out


def python() -> Path:
    """The real pythonw.exe; the one of the venv opens a black window."""
    for line in (PC / ".venv" / "pyvenv.cfg").read_text(encoding="utf-8").splitlines():
        name, _, value = line.partition("=")
        if name.strip() == "home":
            return Path(value.strip()) / "pythonw.exe"
    raise OSError("pyvenv.cfg dosyasında Python yeri yazmıyor")


def places() -> list[Path]:
    where = QStandardPaths.writableLocation
    return [Path(where(QStandardPaths.DesktopLocation)), Path(where(QStandardPaths.ApplicationsLocation))]


def put(folder: Path = APP_DIR) -> list[Path]:
    icon = folder / "efelingo.ico"
    badge.save(icon)
    made = []
    for place in places():
        made.append(place / f"{APP_NAME}.lnk")
        make(made[-1], python(), f'"{PC / "start.pyw"}"', PC, icon)
    return made


if __name__ == "__main__":
    app = QApplication(sys.argv)
    for path in put():
        print(path)
