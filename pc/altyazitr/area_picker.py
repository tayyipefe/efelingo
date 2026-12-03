"""Draw the subtitle area with the mouse on a frozen game frame."""
import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QImage, QPainter
from PySide6.QtWidgets import QWidget

from . import sketch
from .settings import APP_NAME

MIN_SIZE = 0.02  # smaller drags are treated as slips
HELP = "Altyazının çıktığı yeri fareyle çiz.  Enter: kaydet   Esc: vazgeç"


class AreaPicker(QWidget):
    picked = Signal(list)

    def __init__(self, frame: np.ndarray, region: list[float]):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME}: Alanı çiz")
        self.setWindowFlag(Qt.WindowStaysOnTopHint)
        self.setCursor(Qt.CrossCursor)
        self._frame = np.ascontiguousarray(frame)
        height, width = frame.shape[:2]
        self._image = QImage(self._frame.data, width, height, width * 3, QImage.Format_BGR888)
        self._region, self._start, self._draft = list(region), None, None
        self.resize(min(width, 1280), min(height, 720))

    def _view(self) -> QRectF:
        """Where the picture is drawn, keeping its proportions."""
        scale = min(self.width() / self._image.width(), self.height() / self._image.height())
        w, h = self._image.width() * scale, self._image.height() * scale
        return QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)

    def _ratio(self, point: QPointF) -> tuple[float, float]:
        view = self._view()
        return (min(1.0, max(0.0, (point.x() - view.x()) / view.width())),
                min(1.0, max(0.0, (point.y() - view.y()) / view.height())))

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._start = self._ratio(event.position())

    def mouseMoveEvent(self, event):
        if self._start is not None:
            self._draft = self._box_to(event.position())
            self.update()

    def mouseReleaseEvent(self, event):
        if self._start is None:
            return
        box = self._box_to(event.position())
        if box[2] - box[0] >= MIN_SIZE and box[3] - box[1] >= MIN_SIZE:
            self._region = box
        self._start = self._draft = None
        self.update()

    def _box_to(self, point: QPointF) -> list[float]:
        (x0, y0), (x1, y1) = self._start, self._ratio(point)
        return [round(v, 4) for v in (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))]

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.picked.emit(self._region)
            self.close()
        elif event.key() == Qt.Key_Escape:
            self.close()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), Qt.black)
        view = self._view()
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.drawImage(view, self._image)
        left, top, right, bottom = self._draft or self._region
        area = QRectF(view.x() + left * view.width(), view.y() + top * view.height(),
                      (right - left) * view.width(), (bottom - top) * view.height())
        painter.fillRect(area, QColor(255, 255, 255, 26))
        sketch.stroke(painter, sketch.box(area, 4, 1.0, 7), sketch.RED, 3.0)
        font = sketch.hand(17)
        wide = QFontMetrics(font).horizontalAdvance(HELP) + 60
        slip = QRectF((self.width() - wide) / 2, 10, wide, 44)
        paper = sketch.torn(slip, 5, 2.0, "lr")
        sketch.shadow(painter, paper, 6, 40)
        painter.fillPath(paper, sketch.PAPER)
        painter.setFont(font)
        painter.setPen(sketch.BLUE)
        painter.drawText(slip, Qt.AlignCenter, HELP)
