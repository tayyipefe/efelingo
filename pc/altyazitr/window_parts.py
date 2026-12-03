"""Small pieces the pages of the notebook are made of."""
from PySide6.QtCore import QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QLabel, QWidget

from . import doodles, sketch
from .looks import parse_color
from .overlay import Colors, draw_text, make_colors, make_font
from .paper_strip import draw_strip, paper_font
from .rich_text import draw_rich, line_width, rich_lines
from .settings import Settings
from .sketch import BLUE, MARKER, PENCIL

ENGLISH = "CAL - I need help!"
TURKISH = "CAL: Yardıma ihtiyacım var!"
SCENE_COLOR = (40, 34, 28)
INK = (255, 244, 214)
NOTE = QColor("#656873")


class Part(QLabel):
    """The name of a part of a page, marked with the highlighter."""

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        font = sketch.hand(15, True)
        wide = QFontMetrics(font).horizontalAdvance(self.text())
        tall = self.height()
        sketch.mark(p, QRectF(2, tall - 17, wide + 8, 11), MARKER, len(self.text()), 200)
        p.setFont(font)
        p.setPen(BLUE)
        p.drawText(QRectF(5, 0, self.width(), tall - 2), Qt.AlignBottom | Qt.AlignLeft, self.text())

    def sizeHint(self) -> QSize:
        return QSize(QFontMetrics(sketch.hand(15, True)).horizontalAdvance(self.text()) + 20, 40)

    minimumSizeHint = sizeHint


def part(text: str) -> QLabel:
    return Part(text)


class Note(QLabel):
    """A few words in pencil; exactly as high as they need to be."""

    def __init__(self, text: str):
        super().__init__(text)
        self.setObjectName("note")
        self.setWordWrap(True)
        self.setStyleSheet(f"color: {NOTE.name()}; font-size: 13px;")

    def _fit(self) -> None:
        self.setFixedHeight(max(1, self.heightForWidth(max(80, self.width()))))

    def setText(self, text: str) -> None:
        super().setText(text)
        self._fit()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()


def note(text: str) -> QLabel:
    return Note(text)


class Title(QWidget):
    """The name of a page: in red and underlined, as in a school notebook."""

    def __init__(self, text: str, doodle: str):
        super().__init__()
        self._text, self._doodle = text, doodle
        self.setFixedHeight(64)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        doodles.draw(p, self._doodle, QRectF(2, 8, 42, 42), BLUE, 1.7)
        font = sketch.title(36)
        wide = QFontMetrics(font).horizontalAdvance(self._text)
        p.setFont(font)
        p.setPen(sketch.RED)
        p.drawText(QPointF(56, 43), self._text)
        for shift, seed in ((0, 2), (3.4, 5)):
            sketch.stroke(p, sketch.line(QPointF(54, 53 + shift), QPointF(64 + wide, 53 + shift), seed),
                          sketch.RED, 1.3, False)


def _scene(size: QSize, ratio: float) -> QPixmap:
    """A game drawn with crayons: a sky, hills, a hero and a small robot."""
    picture = QPixmap(size * ratio)
    picture.setDevicePixelRatio(ratio)
    picture.fill(QColor("#e8eef2"))
    p = QPainter(picture)
    p.setRenderHint(QPainter.Antialiasing)
    w, h = size.width(), size.height()

    def colour(path: QPainterPath, color: str, seed: int, gap: float = 4.0) -> None:
        p.save()
        p.setClipPath(path)
        p.fillPath(path, QColor(color).lighter(108))
        sketch.stroke(p, sketch.hatch(path.boundingRect(), seed, gap), QColor(color).darker(112), 2.4)
        p.restore()
    sky = QPainterPath()
    sky.addRect(0, 0, w, h)
    colour(sky, "#5d86a8", 1, 6)
    sun = QPainterPath()
    sun.addEllipse(QPointF(w * 0.84, h * 0.2), h * 0.12, h * 0.12)
    colour(sun, "#f4b942", 2, 3)
    for seed, (top, color) in enumerate(((0.36, "#6b7f78"), (0.52, "#4f6b54"), (0.72, "#5a4a3a"))):
        hill = sketch.smooth([QPointF(-20, h * (top + 0.12)), QPointF(w * 0.22, h * top),
                              QPointF(w * 0.45, h * (top + 0.14)), QPointF(
                                  w * 0.72, h * (top - 0.02 + 0.05 * seed)),
                              QPointF(w + 20, h * (top + 0.14))])
        hill.lineTo(w + 20, h + 20)
        hill.lineTo(-20, h + 20)
        hill.closeSubpath()
        colour(hill, color, seed + 5)
        sketch.stroke(p, hill, QColor(30, 34, 44, 120), 1.3, False)
    doodles.draw(p, "robot", QRectF(w * 0.62, h * 0.3, h * 0.28, h * 0.3), QColor("#f7efe0"), 1.7)
    x, y = w * 0.3, h * 0.32                      # the hero is a matchstick man
    white = QColor("#fff6e6")
    sketch.stroke(p, sketch.ring(QRectF(x - 8, y - 14, 16, 16), 2), white, 2)
    for a, b in (((0, 2), (0, 26)), ((0, 26), (-9, 44)), ((0, 26), (9, 44)), ((0, 10), (-13, 20)),
                 ((0, 10), (15, 4))):
        sketch.stroke(p, sketch.line(QPointF(x + a[0], y + a[1]), QPointF(x + b[0], y + b[1]), 4),
                      white, 2)
    sketch.stroke(p, sketch.line(QPointF(x + 15, y + 4), QPointF(x + 34, y - 22), 3),
                  QColor("#9ff0ff"), 3.4)
    p.end()
    return picture


class Preview(QWidget):
    """Shows the chosen languages, place and look without a game, on a drawn television."""
    FRAME = 10

    def __init__(self, settings: Settings):
        super().__init__()
        self._settings = settings
        self._picture: QPixmap | None = None
        self.setFixedHeight(226)

    def _screen(self) -> QRect:
        return self.rect().adjusted(self.FRAME + 2, self.FRAME + 2, -self.FRAME - 2, -30)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        screen = self._screen()
        ratio = self.devicePixelRatioF()
        if self._picture is None or self._picture.deviceIndependentSize().toSize() != screen.size():
            self._picture = _scene(screen.size(), ratio)
        painter.drawPixmap(screen.topLeft(), self._picture)
        painter.save()
        painter.setClipRect(screen)
        painter.translate(screen.topLeft())
        self._text(painter, screen.width(), screen.height())
        painter.restore()
        self._television(painter, QRectF(screen))

    def _television(self, p: QPainter, screen: QRectF) -> None:
        sketch.stroke(p, sketch.box(screen, 4), PENCIL, 2.0)
        sketch.stroke(p, sketch.box(screen.adjusted(-8, -8, 8, 8), 9), PENCIL, 2.0)
        low, middle = screen.bottom() + 8, screen.center().x()
        for x in (-34, 34):
            sketch.stroke(p, sketch.line(QPointF(middle + x, low), QPointF(middle + x * 1.5, low + 14),
                                         abs(x)), PENCIL, 2.0)
        sketch.stroke(p, sketch.line(QPointF(middle - 70, low + 15), QPointF(middle + 70, low + 15), 6),
                      PENCIL, 1.6)

    def _text(self, painter: QPainter, width: int, height: int) -> None:
        profile = self._settings.profile
        both = {"full": profile["language"] != "tr", "above": True}.get(profile["mode"], False)
        english = QRect(0, round(height * 0.66), width, 30)
        if both:
            self._english(painter, english, profile)
        self._turkish(painter, english, profile, both, width, height)
        if profile["mode"] == "full" and profile["language"] == "english_first":
            painter.setFont(make_font({**profile, "bold": False}, 12))
            painter.setPen(QColor(255, 255, 255, 210))
            painter.drawText(QRect(0, 0, width - 10, height - 4), Qt.AlignRight | Qt.AlignBottom,
                             f"Türkçe {profile['first_wait']:g} saniye sonra gelir")

    @staticmethod
    def _english(painter: QPainter, rect: QRect, profile: dict) -> None:
        look = {**profile, "outline": True, "shadow": False}
        draw_text(painter, rect, [ENGLISH], make_font({**profile, "bold": False}, 19),
                  Colors(QColor(0, 0, 0, 0), QColor(255, 255, 255)), look)

    def _turkish(self, painter: QPainter, english: QRect, profile: dict, both: bool, width: int,
                 height: int) -> None:
        full = profile["mode"] == "full"
        size = 20 * (profile["scale"] if full else profile["font_size"] / 30)
        paper = full and profile["style"] == "paper"
        font = paper_font(profile, size) if paper else make_font(profile, size)
        lines = rich_lines(TURKISH, font, width - 40)
        wide = round(max(line_width(x, font) for x in lines)) + 24
        tall = QFontMetrics(font).lineSpacing() * len(lines) + 6
        rect = QRect(english.center().x() - wide // 2, english.center().y() - tall // 2, wide, tall)
        if both and (not full or profile["place"] == "up"):
            rect.moveBottom(english.top() - 4)
        elif both and profile["place"] == "down":
            rect.moveTop(english.bottom() + 2)
        elif both:
            x, y = profile["own_place"]
            rect.moveLeft(round(min(max(0, x * width - wide / 2), width - wide)))
            edge = round(y * height)
            rect.moveTop(min(max(0, edge if y < 0.5 else edge - tall), height - tall))
        if paper:
            draw_strip(painter, rect)
            draw_rich(painter, rect, lines, font, BLUE, sketch.RED,
                      {**profile, "outline": False, "shadow": False}, "center")
            return
        boxed = not full or profile["style"] == "box"
        look = {**profile, "mode": "above" if both else "cover"}
        colors = make_colors(look, SCENE_COLOR)
        painter.setPen(Qt.NoPen)
        painter.setBrush(colors.fill if boxed else QColor(24, 24, 24, 120))
        painter.drawRoundedRect(QRectF(rect), 8, 8)
        chosen = profile["text_color"]
        ink = colors.text if boxed else QColor(*(INK if chosen == "auto" else parse_color(chosen)))
        name = profile["name_color"]
        name_ink = ink if name == "text" else QColor(*parse_color(name))
        draw_rich(painter, rect, lines, font, ink, name_ink, profile, "center")
