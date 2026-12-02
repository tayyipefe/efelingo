"""System-wide keyboard shortcuts (they work while the game has the focus)."""
import ctypes
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter

from .log import get_logger
from .window_finder import user32

MOD_ALT, MOD_CONTROL, MOD_NOREPEAT = 0x1, 0x2, 0x4000
WM_HOTKEY = 0x0312
log = get_logger()


class Hotkeys(QAbstractNativeEventFilter):
    """Ctrl+Alt+<letter> shortcuts; `actions` maps a letter to a function."""

    def __init__(self, app, actions: dict):
        super().__init__()
        self._app, self._actions, self._ids = app, {}, []
        app.installNativeEventFilter(self)
        for number, (letter, action) in enumerate(actions.items(), start=1):
            if user32.RegisterHotKey(None, number, MOD_ALT | MOD_CONTROL | MOD_NOREPEAT,
                                     ord(letter.upper())):
                self._actions[number] = action
                self._ids.append(number)
            else:
                log.warning("Kısayol başka programda kullanılıyor: Ctrl+Alt+%s", letter)

    def nativeEventFilter(self, kind, message):
        if kind == b"windows_generic_MSG":
            msg = ctypes.cast(int(message), ctypes.POINTER(wintypes.MSG)).contents
            if msg.message == WM_HOTKEY and msg.wParam in self._actions:
                self._actions[msg.wParam]()
                return True, 0
        return False, 0

    def close(self) -> None:
        for number in self._ids:
            user32.UnregisterHotKey(None, number)
        self._app.removeNativeEventFilter(self)
