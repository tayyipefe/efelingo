"""Find the Remote Play streaming window and its geometry in physical pixels."""
import ctypes
from ctypes import wintypes
from dataclasses import dataclass

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
dwmapi = ctypes.WinDLL("dwmapi")

user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
user32.GetWindowDisplayAffinity.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.SetWindowDisplayAffinity.argtypes = [wintypes.HWND, wintypes.DWORD]
dwmapi.DwmGetWindowAttribute.argtypes = [
    wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.QueryFullProcessImageNameW.argtypes = [
    wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]

_ENUM_PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
_PROCESS_QUERY_LIMITED = 0x1000
_PER_MONITOR_V2 = -4
_DWMWA_EXTENDED_FRAME_BOUNDS = 9


@dataclass(frozen=True)
class Rect:
    left: int
    top: int
    right: int
    bottom: int

    @property
    def width(self) -> int:
        return self.right - self.left

    @property
    def height(self) -> int:
        return self.bottom - self.top


@dataclass(frozen=True)
class GameWindow:
    hwnd: int
    title: str
    frame: Rect    # visible frame, in screen coordinates
    client: Rect   # picture area, in screen coordinates


def enable_dpi_awareness() -> None:
    user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(_PER_MONITOR_V2))


def _process_name(hwnd: int) -> str:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    handle = kernel32.OpenProcess(_PROCESS_QUERY_LIMITED, False, pid.value)
    if not handle:
        return ""
    buf = ctypes.create_unicode_buffer(1024)
    size = wintypes.DWORD(1024)
    kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size))
    kernel32.CloseHandle(handle)
    return buf.value.rsplit("\\", 1)[-1].lower()


def _geometry(hwnd: int) -> tuple[Rect, Rect]:
    raw = wintypes.RECT()
    if dwmapi.DwmGetWindowAttribute(hwnd, _DWMWA_EXTENDED_FRAME_BOUNDS,
                                    ctypes.byref(raw), ctypes.sizeof(raw)) != 0:
        user32.GetWindowRect(hwnd, ctypes.byref(raw))
    frame = Rect(raw.left, raw.top, raw.right, raw.bottom)
    inner = wintypes.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(inner))
    origin = wintypes.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(origin))
    client = Rect(origin.x, origin.y, origin.x + inner.right, origin.y + inner.bottom)
    return frame, client


user32.WindowFromPoint.argtypes = [wintypes.POINT]
user32.WindowFromPoint.restype = wintypes.HWND
user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetAncestor.restype = wintypes.HWND
_GA_ROOT = 2


def is_in_view(window: "GameWindow") -> bool:
    """False when other programs cover most of the game (our own box lets clicks through)."""
    pic, game = window.client, _process_name(window.hwnd)
    seen = 0
    for fx, fy in ((0.5, 0.5), (0.2, 0.3), (0.8, 0.3), (0.2, 0.8), (0.8, 0.8)):
        point = wintypes.POINT(int(pic.left + fx * pic.width), int(pic.top + fy * pic.height))
        top = user32.GetAncestor(user32.WindowFromPoint(point), _GA_ROOT)
        seen += bool(top) and _process_name(top) == game
    return seen >= 3


MIN_GAME_HEIGHT = 480  # the connect screen is a fixed 864x432 window


def is_game_picture(client: Rect) -> bool:
    return client.height >= MIN_GAME_HEIGHT


def find_game_window(title: str = "PS Remote Play",
                     process: str = "remoteplay.exe") -> GameWindow | None:
    """Return the largest visible matching window (hidden twins are skipped)."""
    found: list[GameWindow] = []

    def visit(hwnd, _):
        if user32.IsWindowVisible(hwnd) and not user32.IsIconic(hwnd):
            buf = ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW(hwnd, buf, 256)
            if title.lower() in buf.value.lower() and _process_name(hwnd) == process:
                frame, client = _geometry(hwnd)
                if is_game_picture(client):
                    found.append(GameWindow(hwnd, buf.value, frame, client))
        return True

    user32.EnumWindows(_ENUM_PROC(visit), 0)
    return max(found, key=lambda w: w.client.width * w.client.height, default=None)


def front_game_window(title: str = "PS Remote Play") -> bool:
    """Bring the Remote Play game window to the front (Öğren's Oyuna dön); False when it is not open."""
    window = find_game_window(title)
    return window is not None and bool(user32.SetForegroundWindow(window.hwnd))
