"""A sample subtitle the player drags over the game to choose its place."""
from PySide6.QtCore import QPoint, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QWidget

from .overlay import WDA_EXCLUDEFROMCAPTURE
from .window_finder import Rect, user32

SAMPLE = "Türkçe altyazı burada duracak"
HELP = "Fareyle sürükle. Bitince Enter"


class PlaceEditor(QWidget):
    placed = Signal(float, float)   # middle and fixed edge, as shares of the picture
    ended = Signal()

    def __init__(self, picture: Rect, place: list[float], hide_from_capture: bool = True):
        super().__init__()
        self._hide_from_capture = hide_from_capture
        ratio = self.ratio()
        self._left, self._top, self._width, self._height = (
            v / ratio for v in (picture.left, picture.top, picture.width, picture.height))
        self._grab: QPoint | None = None
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setCursor(Qt.SizeAllCursor)
        self._font = QFont("Segoe UI")
        self._font.setPixelSize(max(16, round(self._height * 0.034)))
        self._font.setBold(True)
        metrics = QFontMetrics(self._font)
        self.resize(metrics.horizontalAdvance(SAMPLE) + 48, metrics.lineSpacing() * 2 + 12)
        x, y = place
        top = self._top + y * self._height - (0 if y < 0.5 else self.height())
        self._move_to(self._left + x * self._width - self.width() / 2, top)

    @staticmethod
    def ratio() -> float:
        return QGuiApplication.primaryScreen().devicePixelRatio()

    def _move_to(self, left: float, top: float) -> None:
        self.move(round(min(max(self._left, left), self._left + self._width - self.width())),
                  round(min(max(self._top, top), self._top + self._height - self.height())))

    def _tell(self) -> None:
        middle = (self.x() + self.width() / 2 - self._left) / self._width
        upper = (self.y() - self._top) / self._height
        lower = (self.y() + self.height() - self._top) / self._height
        self.placed.emit(middle, upper if (upper + lower) / 2 < 0.5 else lower)

    def showEvent(self, event):
        super().showEvent(event)
        if self._hide_from_capture:
            user32.SetWindowDisplayAffinity(int(self.winId()), WDA_EXCLUDEFROMCAPTURE)
        self.activateWindow()

    def closeEvent(self, event):
        super().closeEvent(event)
        self.ended.emit()

    def mousePressEvent(self, event):
        self._grab = event.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, event):
        if self._grab is not None:
            target = event.globalPosition().toPoint() - self._grab
            self._move_to(target.x(), target.y())

    def mouseReleaseEvent(self, event):
        if self._grab is not None:
            self._grab = None
            self._tell()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Escape):
            self.close()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setBrush(QColor(20, 20, 20, 190))
        painter.setPen(QPen(QColor("#ffd166"), 2, Qt.DashLine))
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 8, 8)
        half = self.rect().height() // 2
        painter.setFont(self._font)
        painter.setPen(QColor(255, 244, 214))
        painter.drawText(self.rect().adjusted(0, 4, 0, -half), Qt.AlignCenter, SAMPLE)
        small = QFont("Segoe UI")
        small.setPixelSize(max(12, round(self._font.pixelSize() * 0.6)))
        painter.setFont(small)
        painter.setPen(QColor(200, 200, 200))
        painter.drawText(self.rect().adjusted(0, half, 0, -4), Qt.AlignCenter, HELP)
