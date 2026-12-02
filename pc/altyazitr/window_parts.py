"""Small pieces the pages of the window are made of."""
from PySide6.QtCore import QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QLinearGradient, QPainter
from PySide6.QtWidgets import (QButtonGroup, QColorDialog, QComboBox, QHBoxLayout, QLabel,
                               QPushButton, QWidget)

from .looks import parse_color
from .overlay import Colors, draw_text, make_colors, make_font
from .rich_text import draw_rich, line_width, rich_lines
from .settings import Settings

CUSTOM = "custom"
ENGLISH = "CAL - I need help!"
TURKISH = "CAL: Yardıma ihtiyacım var!"
SCENE_COLOR = (40, 34, 28)
INK = (255, 244, 214)

STYLE = """
QWidget { font-family: 'Segoe UI'; font-size: 14px; color: #e8e6e1; background: #1d1f24; }
QLabel#title { font-size: 19px; font-weight: 600; }
QLabel#part { font-size: 14px; font-weight: 600; color: #ffd166; margin-top: 8px; }
QLabel#note { color: #a9a69e; font-size: 13px; }
QListWidget { outline: 0; background: #24272e; border: 1px solid #343841; border-radius: 8px; padding: 4px; }
QListWidget::item { padding: 8px; border-radius: 6px; }
QListWidget::item:selected { background: #2f4a7a; color: #ffffff; }
QListWidget#menu { background: #17191d; border: none; border-radius: 0; font-size: 15px; }
QListWidget#menu::item { padding: 12px 14px; }
QCheckBox, QLabel, QSlider { background: transparent; }
QSlider::groove:horizontal { height: 4px; background: #3c414c; border-radius: 2px; }
QSlider::sub-page:horizontal { background: #5b87d8; border-radius: 2px; }
QSlider::handle:horizontal { width: 16px; margin: -6px 0; border-radius: 8px; background: #e8e6e1; }
QSlider::sub-page:horizontal:disabled { background: #3c414c; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 0; }
QScrollBar::handle:vertical { background: #3c414c; border-radius: 5px; min-height: 30px; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
QPushButton { background: #2b2f37; border: 1px solid #3c414c; border-radius: 7px;
              padding: 8px 14px; }
QPushButton:hover { background: #353a44; }
QPushButton:checked { background: #2f4a7a; border-color: #5b87d8; color: #ffffff; }
QPushButton:disabled { color: #6b6f78; }
QComboBox, QSpinBox, QDoubleSpinBox, QPlainTextEdit, QLineEdit {
    background: #24272e; border: 1px solid #3c414c; border-radius: 6px; padding: 5px 8px;
    min-height: 20px; }
QComboBox:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QLabel:disabled { color: #6b6f78; }
QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {
    width: 0; border: none; }
QComboBox QAbstractItemView { background: #24272e; selection-background-color: #2f4a7a; }
QScrollArea, QScrollArea > QWidget > QWidget { border: none; }
QFrame#status { background: #17191d; border-top: 1px solid #343841; }
QFrame#status QLabel { background: transparent; color: #a9a69e; font-size: 13px; }
"""


class Choice(QWidget):
    """A few buttons of which exactly one is chosen."""
    changed = Signal(str)

    def __init__(self, options: list[tuple[str, str]]):
        super().__init__()
        self._buttons: dict[str, QPushButton] = {}
        group, row = QButtonGroup(self), QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        for label, value in options:
            button = QPushButton(label, checkable=True)
            button.clicked.connect(lambda _=False, v=value: self.changed.emit(v))
            group.addButton(button)
            row.addWidget(button)
            self._buttons[value] = button
        row.addStretch(1)
        group.setExclusive(True)
        self.set_value(options[0][1])

    def button(self, value: str) -> QPushButton:
        return self._buttons[value]

    def value(self) -> str:
        return next((v for v, b in self._buttons.items() if b.isChecked()), "")

    def set_value(self, value: str) -> None:
        self._buttons.get(value, next(iter(self._buttons.values()))).setChecked(True)


class ColorBox(QComboBox):
    """Ready colours and one the player picks."""
    picked = Signal(str)

    def __init__(self, options: list[tuple[str, str]]):
        super().__init__()
        for label, value in [*options, ("Özel renk...", CUSTOM)]:
            self.addItem(label, value)
        self.currentIndexChanged.connect(self._choose)
        self._quiet = False

    def show_value(self, value: str) -> None:
        self._quiet = True
        index = self.findData(value)
        self.setCurrentIndex(index if index >= 0 else self.findData(CUSTOM))
        self._quiet = False

    def _choose(self) -> None:
        if self._quiet:
            return
        value = self.currentData()
        if value == CUSTOM:
            color = QColorDialog.getColor(QColor(30, 30, 30), self, "Renk seç")
            value = color.name() if color.isValid() else ""
        self.picked.emit(value)


def part(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("part")
    return label


def note(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("note")
    label.setWordWrap(True)
    return label


class Preview(QWidget):
    """Shows the chosen languages, place and look without a game."""

    def __init__(self, settings: Settings):
        super().__init__()
        self._settings = settings
        self.setFixedHeight(190)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        sky = QLinearGradient(0, 0, self.width(), self.height())
        sky.setColorAt(0, QColor(58, 80, 92))
        sky.setColorAt(1, QColor(132, 104, 74))
        painter.fillRect(self.rect(), sky)
        profile = self._settings.profile
        both = {"full": profile["language"] != "tr", "above": True}.get(profile["mode"], False)
        english = QRect(0, 124, self.width(), 34)
        if both:
            self._english(painter, english, profile)
        self._turkish(painter, english, profile, both)
        if profile["mode"] == "full" and profile["language"] == "english_first":
            painter.setFont(make_font({**profile, "bold": False}, 13))
            painter.setPen(QColor(255, 255, 255, 190))
            painter.drawText(self.rect().adjusted(0, 0, -12, -8), Qt.AlignRight | Qt.AlignBottom,
                             f"Türkçe {profile['first_wait']:g} saniye sonra gelir")

    @staticmethod
    def _english(painter: QPainter, rect: QRect, profile: dict) -> None:
        look = {**profile, "outline": True, "shadow": False}
        draw_text(painter, rect, [ENGLISH], make_font({**profile, "bold": False}, 22),
                  Colors(QColor(0, 0, 0, 0), QColor(255, 255, 255)), look)

    def _turkish(self, painter: QPainter, english: QRect, profile: dict, both: bool) -> None:
        full = profile["mode"] == "full"
        size = 23 * (profile["scale"] if full else profile["font_size"] / 30)
        font = make_font(profile, size)
        lines = rich_lines(TURKISH, font, self.width() - 60)
        wide = round(max(line_width(x, font) for x in lines)) + 28
        tall = QFontMetrics(font).lineSpacing() * len(lines) + 6
        center = english.center().x() - wide // 2
        rect = QRect(center, english.center().y() - tall // 2, wide, tall)
        if both and (not full or profile["place"] == "up"):
            rect.moveBottom(english.top() - 4)
        elif both and profile["place"] == "down":
            rect.moveTop(english.bottom() + 2)
        elif both:
            x, y = profile["own_place"]
            rect.moveLeft(round(min(max(0, x * self.width() - wide / 2), self.width() - wide)))
            edge = round(y * self.height())
            rect.moveTop(min(max(0, edge if y < 0.5 else edge - tall), self.height() - tall))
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
