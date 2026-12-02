"""Turkish subtitle window drawn above or over the English subtitle."""
from dataclasses import dataclass

from PySide6.QtCore import QPoint, QPropertyAnimation, QRect, QRectF, Qt, Signal
from PySide6.QtGui import (QColor, QFont, QFontMetrics, QGuiApplication, QPainter, QPainterPath,
                           QPen, QTextLayout, QTextOption)
from PySide6.QtWidgets import QWidget

from .looks import above_box, best_text_color, cover_box, parse_color
from .window_finder import Rect, user32

WDA_NONE, WDA_EXCLUDEFROMCAPTURE = 0x0, 0x11
MAX_LINES = 3
MIN_SCALE = 0.7   # text may shrink to 70 % before the box grows
PAD_X, PAD_Y = 22, 12
FADE_MS = 100
OFFLINE_LABEL = "çevrimdışı"
OFFLINE_PAD = 44    # extra side room so the label clears the text in cover mode
EDIT_LABEL = "Sürükle, sonra Enter"


@dataclass(frozen=True)
class Spot:
    """Where the English is (x, y, w, h as picture ratios) and the colour around it."""
    box: tuple[float, float, float, float]
    background: tuple[int, int, int] = (0, 0, 0)


@dataclass(frozen=True)
class Colors:
    fill: QColor
    text: QColor


def make_colors(profile: dict, sampled: tuple[int, int, int]) -> Colors:
    name = profile["background"]
    base = sampled if name == "auto" else parse_color(name)
    # a see-through cover would let the English show, so cover mode is always solid
    alpha = 1.0 if profile["mode"] == "cover" else profile["opacity"]
    text = profile["text_color"]
    rgb = parse_color(text) if text != "auto" else (
        best_text_color(base) if alpha >= 0.4 else (255, 255, 255))
    return Colors(QColor(*base, int(255 * alpha)), QColor(*rgb))


def make_font(profile: dict, pixels: float) -> QFont:
    font = QFont(profile["font_family"])
    font.setPixelSize(max(8, round(pixels)))
    font.setBold(profile["bold"])
    return font


def wrap(text: str, font: QFont, width: int) -> list[str]:
    layout = QTextLayout(text, font)
    layout.setTextOption(QTextOption(Qt.AlignLeft))
    lines = []
    layout.beginLayout()
    while (line := layout.createLine()).isValid():
        line.setLineWidth(width)
        lines.append(text[line.textStart():line.textStart() + line.textLength()].strip())
    layout.endLayout()
    return lines


def fit_text(text: str, profile: dict, pixels: float, width: int) -> tuple[QFont, list[str]]:
    size, smallest = pixels, pixels * MIN_SCALE
    while True:
        font = make_font(profile, size)
        lines = wrap(text, font, width)
        if not profile["auto_fit"] or len(lines) <= MAX_LINES or size - 1 < smallest:
            return font, lines
        size -= 1


def draw_box(painter: QPainter, rect: QRect, lines: list[str], font: QFont, colors: Colors,
             profile: dict) -> None:
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(colors.fill)
    if profile["mode"] == "cover":
        painter.drawRect(rect)
    else:
        painter.drawRoundedRect(QRectF(rect), 10, 10)
    draw_text(painter, rect, lines, font, colors, profile)


def draw_text(painter: QPainter, rect: QRect, lines: list[str], font: QFont, colors: Colors,
              profile: dict, align: str = "center") -> None:
    painter.setRenderHint(QPainter.Antialiasing)
    metrics = QFontMetrics(font)
    top = rect.top() + (rect.height() - metrics.lineSpacing() * len(lines)) / 2
    path = QPainterPath()
    for number, line in enumerate(lines):
        x = rect.left()
        if align == "center":
            x += (rect.width() - metrics.horizontalAdvance(line)) / 2
        path.addText(x, top + number * metrics.lineSpacing() + metrics.ascent(), font, line)
    edge = QColor(0, 0, 0) if colors.text.lightness() > 127 else QColor(255, 255, 255)
    if profile["shadow"]:
        shade = QColor(edge)
        shade.setAlpha(150)
        painter.fillPath(path.translated(2, 2), shade)
    if profile["outline"]:
        painter.strokePath(path, QPen(edge, max(2, font.pixelSize() / 10),
                                      Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    painter.fillPath(path, colors.text)


class SubtitleOverlay(QWidget):
    offset_saved = Signal(float, float)

    def __init__(self, profile: dict, hide_from_capture: bool = True):
        super().__init__()
        self._profile, self._hide_from_capture = profile, hide_from_capture
        self._text, self._offline, self._spot = "", False, Spot((0.2, 0.8, 0.6, 0.04))
        self._picture: Rect | None = None
        self._font, self._lines = QFont(), []
        self._drag_from: QPoint | None = None
        self._dragged = (0.0, 0.0)
        self.editing = self._hidden = False
        self._set_flags()
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowOpacity(0.0)
        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(FADE_MS)
        self._fade.finished.connect(self._after_fade)

    def _set_flags(self) -> None:
        flags = Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
        if not self.editing:
            flags |= Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus
        self.setWindowFlags(flags)

    @property
    def text(self) -> str:
        return self._text

    def apply(self, profile: dict) -> None:
        self._profile = profile
        self._layout_box()
        self.update()

    def show_text(self, text: str, offline: bool, spot: Spot) -> None:
        self._text, self._offline, self._spot = text, offline, spot
        self._layout_box()
        if not self.isVisible():
            self.show()
        self.update()
        self._fade_to(1.0)

    def hide_text(self) -> None:
        if self.editing:
            return
        self._text = ""
        self._fade_to(0.0)

    def set_hidden(self, hidden: bool) -> None:
        self._hidden = hidden
        self.update()

    def follow(self, picture: Rect) -> None:
        """Keep the box attached to the game window when it moves or resizes."""
        if picture != self._picture:
            self._picture = picture
            self._layout_box()

    def set_edit_mode(self, editing: bool) -> None:
        self.editing, self._dragged, self._drag_from = editing, (0.0, 0.0), None
        visible = self.isVisible()
        self._set_flags()  # changing flags hides the window
        if visible or editing:
            self.show()
        if editing:
            self.setWindowOpacity(1.0)
            self.activateWindow()
        self.update()

    def showEvent(self, event):
        super().showEvent(event)
        if self._hide_from_capture:
            user32.SetWindowDisplayAffinity(int(self.winId()), WDA_EXCLUDEFROMCAPTURE)

    def mousePressEvent(self, event):
        if self.editing:
            self._drag_from = event.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, event):
        if self.editing and self._drag_from is not None and self._picture:
            before = self.pos()
            target = event.globalPosition().toPoint() - self._drag_from
            ratio = self._ratio()
            self._dragged = (
                self._dragged[0] + (target.x() - before.x()) * ratio / self._picture.width,
                self._dragged[1] + (target.y() - before.y()) * ratio / self._picture.height)
            self.move(target)

    def mouseReleaseEvent(self, event):
        self._drag_from = None

    def keyPressEvent(self, event):
        if not self.editing:
            return
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            x, y = self._profile["offset"]
            moved = x + self._dragged[0], y + self._dragged[1]
            self.set_edit_mode(False)
            self.offset_saved.emit(*moved)
        elif event.key() == Qt.Key_Escape:
            self.set_edit_mode(False)
            self._layout_box()

    def _after_fade(self) -> None:
        if not self._text and not self.editing:
            self.hide()

    def _fade_to(self, value: float) -> None:
        self._fade.stop()
        self._fade.setStartValue(self.windowOpacity())
        self._fade.setEndValue(value)
        self._fade.start()

    @staticmethod
    def _ratio() -> float:
        return QGuiApplication.primaryScreen().devicePixelRatio()

    def _layout_box(self) -> None:
        if self._picture is None or not self._text or self.editing:
            return
        pic, ratio, profile = self._picture, self._ratio(), self._profile
        picture = tuple(round(v / ratio) for v in (pic.left, pic.top, pic.width, pic.height))
        bx, by, bw, bh = self._spot.box
        english = (picture[0] + bx * picture[2], picture[1] + by * picture[3],
                   bw * picture[2], bh * picture[3])
        cover = profile["mode"] == "cover"
        # in cover mode the Turkish first tries to fit the width of the English
        limit = max(picture[2] * 0.45, english[2]) if cover else picture[2] * 0.8
        self._font, self._lines = fit_text(self._text, profile,
                                           profile["font_size"] * picture[3] / 1080,
                                           int(limit) - 2 * PAD_X)
        metrics = QFontMetrics(self._font)
        pad_y = 2 if cover else PAD_Y
        pad_x = PAD_X + (OFFLINE_PAD if cover and self._offline else 0)
        needed = (max(metrics.horizontalAdvance(x) for x in self._lines) + 2 * pad_x,
                  metrics.lineSpacing() * len(self._lines) + 2 * pad_y)
        offset = tuple(profile["offset"])
        box = (cover_box(english, needed, picture, offset) if cover
               else above_box(english, needed, profile["gap"], picture, offset))
        self.setGeometry(*box)

    def paintEvent(self, event):
        if not self._text or self._hidden:
            return
        painter = QPainter(self)
        draw_box(painter, self.rect(), self._lines, self._font,
                 make_colors(self._profile, self._spot.background), self._profile)
        label = EDIT_LABEL if self.editing else OFFLINE_LABEL if self._offline else ""
        if self.editing:
            painter.setBrush(Qt.NoBrush)
            painter.setPen(QPen(QColor(255, 60, 60), 3))
            painter.drawRect(self.rect().adjusted(1, 1, -2, -2))
        if label:
            small = QFont("Segoe UI")
            small.setPixelSize(10)
            painter.setFont(small)
            painter.setPen(QColor(255, 200, 80))
            painter.drawText(self.rect().adjusted(0, 0, -8, -1),
                             Qt.AlignRight | Qt.AlignBottom, label)
