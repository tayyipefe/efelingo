"""Click-through Turkish subtitle window drawn above the English subtitle."""
from PySide6.QtCore import QPropertyAnimation, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QGuiApplication, QPainter
from PySide6.QtWidgets import QWidget

from .window_finder import Rect, user32

WDA_EXCLUDEFROMCAPTURE = 0x11
MAX_LINES = 3
MIN_SCALE = 0.7   # text may shrink to 70 % before the box grows
PAD_X, PAD_Y = 22, 12
FADE_MS = 100
OFFLINE_LABEL = "çevrimdışı"


class SubtitleOverlay(QWidget):
    def __init__(self, font_size: int, opacity: float, gap: int, hide_from_capture: bool = True):
        super().__init__()
        self._font_size, self._fill, self._gap = font_size, opacity, gap
        self._hide_from_capture = hide_from_capture
        self._text, self._offline = "", False
        self._anchor = (0.5, 0.8)  # subtitle centre x and top y, as picture ratios
        self._picture: Rect | None = None
        self._font = QFont("Segoe UI")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                            | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowOpacity(0.0)
        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(FADE_MS)
        self._fade.finished.connect(self._after_fade)

    @property
    def text(self) -> str:
        return self._text

    def show_text(self, text: str, offline: bool, anchor: tuple[float, float]) -> None:
        self._text, self._offline, self._anchor = text, offline, anchor
        self._layout_box()
        if not self.isVisible():
            self.show()
        self.update()
        self._fade_to(1.0)

    def hide_text(self) -> None:
        self._text = ""
        self._fade_to(0.0)

    def follow(self, picture: Rect) -> None:
        """Keep the box attached to the game window when it moves or resizes."""
        if picture != self._picture:
            self._picture = picture
            if self._text:
                self._layout_box()

    def showEvent(self, event):
        super().showEvent(event)
        if self._hide_from_capture:
            user32.SetWindowDisplayAffinity(int(self.winId()), WDA_EXCLUDEFROMCAPTURE)

    def _after_fade(self) -> None:
        if not self._text:
            self.hide()

    def _fade_to(self, value: float) -> None:
        self._fade.stop()
        self._fade.setStartValue(self.windowOpacity())
        self._fade.setEndValue(value)
        self._fade.start()

    def _layout_box(self) -> None:
        if self._picture is None or not self._text:
            return
        pic = self._picture
        screen = QGuiApplication.primaryScreen()
        ratio = screen.devicePixelRatio()
        max_width = int(pic.width / ratio * 0.8) - 2 * PAD_X
        size = max(12.0, self._font_size * pic.height / ratio / 1080)
        flags = Qt.AlignCenter | Qt.TextWordWrap
        smallest = size * MIN_SCALE
        while True:
            self._font.setPixelSize(round(size))
            self._font.setBold(True)
            metrics = QFontMetrics(self._font)
            bounds = metrics.boundingRect(QRect(0, 0, max_width, 10000), flags, self._text)
            if bounds.height() <= MAX_LINES * metrics.lineSpacing() or size <= smallest:
                break
            size -= 1
        width, height = bounds.width() + 2 * PAD_X + 4, bounds.height() + 2 * PAD_Y
        center = (pic.left + self._anchor[0] * pic.width) / ratio
        top = (pic.top + self._anchor[1] * pic.height) / ratio - self._gap - height
        left = min(max(center - width / 2, pic.left / ratio), pic.right / ratio - width)
        self.setGeometry(int(left), int(max(top, pic.top / ratio)), width, height)

    def paintEvent(self, event):
        if not self._text:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(0, 0, 0, int(255 * self._fill)))
        painter.drawRoundedRect(QRectF(self.rect()), 10, 10)
        painter.setFont(self._font)
        flags = Qt.AlignCenter | Qt.TextWordWrap
        area = self.rect().adjusted(PAD_X, PAD_Y, -PAD_X, -PAD_Y)
        painter.setPen(QColor(0, 0, 0, 200))
        painter.drawText(area.translated(2, 2), flags, self._text)
        painter.setPen(QColor("white"))
        painter.drawText(area, flags, self._text)
        if self._offline:
            small = QFont("Segoe UI")
            small.setPixelSize(10)
            painter.setFont(small)
            painter.setPen(QColor(255, 200, 80))
            painter.drawText(self.rect().adjusted(0, 0, -8, -1),
                             Qt.AlignRight | Qt.AlignBottom, OFFLINE_LABEL)
