"""Windows Graphics Capture wrapper that always exposes the newest frame."""
import threading
import time

import numpy as np
from windows_capture import WindowsCapture

BLACK_LIMIT = 3.0  # mean brightness (0-255) below this counts as a black frame


class ScreenCapture:
    """Capture one window (hwnd) or one monitor (1-based index)."""

    def __init__(self, hwnd: int | None = None, monitor: int | None = None,
                 interval_ms: int = 280):
        self._lock = threading.Lock()
        self._frame: np.ndarray | None = None
        self._stamp = 0.0
        self.count = 0
        self.closed = False
        target = {"window_hwnd": hwnd} if hwnd else {"monitor_index": monitor or 1}
        self._capture = WindowsCapture(cursor_capture=False, draw_border=False,
                                       minimum_update_interval=interval_ms, **target)

        @self._capture.event
        def on_frame_arrived(frame, capture_control):
            # frame_buffer is reused by the library, so it must be copied here
            bgr = frame.frame_buffer[:, :, :3].copy()
            with self._lock:
                self._frame, self._stamp = bgr, time.monotonic()
                self.count += 1

        @self._capture.event
        def on_closed():
            self.closed = True

        self._control = self._capture.start_free_threaded()

    def latest(self) -> np.ndarray | None:
        with self._lock:
            return self._frame

    def wait_frame(self, newer_than: float = 0.0, timeout: float = 3.0) -> np.ndarray | None:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            with self._lock:
                if self._frame is not None and self._stamp > newer_than:
                    return self._frame
            time.sleep(0.02)
        return None

    def stop(self) -> None:
        self._control.stop()


def is_black(frame: np.ndarray) -> bool:
    return float(frame[::8, ::8].mean()) < BLACK_LIMIT
