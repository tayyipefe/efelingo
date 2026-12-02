"""Phase P0, test 2: a red box must be visible on screen but missing from captures.

The whole monitor is captured (a window capture would never contain the box, so it
would prove nothing). A first capture without protection is the control shot: the box
must appear there, otherwise the second result is meaningless.
"""
import ctypes
import sys
import time
from ctypes import wintypes
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter
from PySide6.QtWidgets import QApplication, QWidget

from altyazitr.capture import ScreenCapture
from altyazitr.log import get_logger
from altyazitr.window_finder import user32

OUT = Path(__file__).resolve().parent / "out"
WDA_NONE, WDA_EXCLUDEFROMCAPTURE = 0x0, 0x11
GWL_EXSTYLE = -20
EX_FLAGS = {"LAYERED": 0x80000, "TRANSPARENT": 0x20,
            "NOACTIVATE": 0x8000000, "TOOLWINDOW": 0x80}
user32.WindowFromPoint.argtypes = [wintypes.POINT]
user32.WindowFromPoint.restype = wintypes.HWND
user32.GetForegroundWindow.restype = wintypes.HWND


class RedBox(QWidget):
    """Translucent windows ignore stylesheet backgrounds, so the fill is painted here."""

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(255, 0, 0))
        painter.setPen(QColor("white"))
        painter.setFont(QFont("Segoe UI", 16, QFont.Bold))
        painter.drawText(self.rect(), Qt.AlignCenter, "KIRMIZI KUTU TESTİ")


def pump(app: QApplication, seconds: float) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)


def red_share(frame: np.ndarray, box: tuple[int, int, int, int]) -> float:
    x, y, w, h = box
    b, g, r = cv2.split(frame[y:y + h, x:x + w])
    return float(((r > 200) & (g < 60) & (b < 60)).mean())


def capture_monitor(app: QApplication) -> np.ndarray:
    capture = ScreenCapture(monitor=1, interval_ms=50)
    try:
        pump(app, 1.0)
        return capture.wait_frame()
    finally:
        capture.stop()


def main() -> int:
    log = get_logger()
    OUT.mkdir(exist_ok=True)
    app = QApplication(sys.argv)
    foreground = user32.GetForegroundWindow()

    box = RedBox()
    box.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                       | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
    box.setAttribute(Qt.WA_TranslucentBackground)
    box.setAttribute(Qt.WA_ShowWithoutActivating)
    screen = QGuiApplication.primaryScreen()
    area, ratio = screen.geometry(), screen.devicePixelRatio()
    box.resize(500, 140)
    box.move(area.center().x() - 250, area.center().y() - 70)
    box.show()
    pump(app, 0.5)

    hwnd = int(box.winId())
    style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE) & 0xFFFFFFFF
    log.info("Pencere bayrakları: %s", {k: bool(style & v) for k, v in EX_FLAGS.items()})
    pos = tuple(int(v * ratio) for v in (box.x(), box.y(), box.width(), box.height()))

    user32.SetWindowDisplayAffinity(hwnd, WDA_NONE)
    control = capture_monitor(app)
    ok = bool(user32.SetWindowDisplayAffinity(hwnd, WDA_EXCLUDEFROMCAPTURE))
    current = wintypes.DWORD()
    user32.GetWindowDisplayAffinity(hwnd, ctypes.byref(current))
    pump(app, 0.3)
    hidden = capture_monitor(app)
    cv2.imwrite(str(OUT / "box_control.png"), control)
    cv2.imwrite(str(OUT / "box_hidden.png"), hidden)
    shown, after = red_share(control, pos), red_share(hidden, pos)

    center = wintypes.POINT(pos[0] + pos[2] // 2, pos[1] + pos[3] // 2)
    click_through = user32.WindowFromPoint(center) != hwnd
    focus_kept = user32.GetForegroundWindow() != hwnd
    log.info("Gizleme çağrısı: %s  değer: 0x%x  pencere görünür: %s",
             ok, current.value, bool(user32.IsWindowVisible(hwnd)))
    log.info("Kırmızı oranı  korumasız: %.0f%%  korumalı: %.0f%%", shown * 100, after * 100)
    log.info("Tıklama alttaki pencereye geçiyor: %s  odak bozulmadı: %s (önceki pencere 0x%x)",
             click_through, focus_kept, foreground or 0)
    pump(app, 7)
    passed = (shown > 0.8 and after < 0.01 and ok and current.value == WDA_EXCLUDEFROMCAPTURE
              and click_through and focus_kept)
    log.info("SONUÇ: %s", "GEÇTİ" if passed else "KALDI")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
