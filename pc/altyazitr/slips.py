"""Questions and messages on a torn piece of paper."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout

from . import ink, sketch
from .ink import Button
from .settings import APP_NAME
from .sketch import BLUE, GRID, PAPER, PENCIL

WIDE = 440


class _Line(QLineEdit):
    """A line to write the answer on."""

    def paintEvent(self, event):
        p = QPainter(self)
        low = self.height() - 4.0
        sketch.stroke(p, sketch.line(QPointF(2, low), QPointF(self.width() - 2, low), 6), BLUE, 1.4)
        p.end()
        super().paintEvent(event)


class Slip(QDialog):
    def __init__(self, parent, text: str):
        super().__init__(parent)
        self.text = text
        self.setWindowTitle(APP_NAME)
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet(ink.STYLE)
        self.setFixedWidth(WIDE)
        self._words = QLabel(text)
        self._words.setWordWrap(True)
        self._words.setStyleSheet(f"font-size: 15px; color: {PENCIL.name()};")
        self.field: QLineEdit | None = None
        self.yes, self.no = None, None
        self.column, self._answers = QVBoxLayout(self), QHBoxLayout()
        self.column.setContentsMargins(40, 46, 40, 34)
        self.column.setSpacing(14)
        self.column.addWidget(self._words)
        self._answers.addStretch(1)

    def add_field(self, secret: bool) -> None:
        self.field = _Line()
        self.field.setFrame(False)
        self.field.setMinimumHeight(36)
        self.field.setEchoMode(QLineEdit.Password if secret else QLineEdit.Normal)
        self.column.addWidget(self.field)

    def add_answers(self, yes: str, no: str = "", careful: bool = False) -> None:
        self.yes = Button(yes, main=not careful)
        self.yes.clicked.connect(self.accept)
        if no:
            self.no = Button(no, main=careful)
            self.no.clicked.connect(self.reject)
            self._answers.addWidget(self.no)
        self._answers.addWidget(self.yes)
        for button in (self.yes, self.no):
            if button is not None:
                button.setAutoDefault(False)
        (self.no if careful and self.no else self.yes).setDefault(True)
        self.column.addLayout(self._answers)
        # a wrapped text gets its height only at its real width
        self._words.setFixedHeight(self._words.heightForWidth(WIDE - 80))
        self.adjustSize()
        (self.field or self.no or self.yes).setFocus()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.windowHandle() is not None:
            self.windowHandle().startSystemMove()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        sheet = sketch.torn(QRectF(self.rect()).adjusted(14, 18, -14, -14), 21, 2.4, "b")
        sketch.shadow(p, sheet, 9, 40)
        p.save()
        p.setClipPath(sheet)
        p.fillRect(self.rect(), PAPER)
        y = 74.0
        while y < self.height():
            sketch.stroke(p, sketch.line(QPointF(14, y), QPointF(self.width() - 14, y), int(y), 0.3),
                          GRID, 1, False)
            y += 24
        p.restore()
        sketch.stroke(p, sheet, sketch.FAINT, 1.0, False)
        sketch.tape(p, QPointF(self.width() / 2, 20), 92, -2)


def ask_text(parent, text: str, secret: bool = False) -> tuple[str, bool]:
    slip = Slip(parent, text)
    slip.add_field(secret)
    slip.add_answers("Tamam", "Vazgeç")
    slip.field.returnPressed.connect(slip.accept)
    accepted = slip.exec() == QDialog.Accepted
    answer = slip.field.text() if accepted else ""
    slip.deleteLater()
    return answer, accepted


def ask(parent, text: str, yes: str, no: str) -> bool:
    """A question with its own two answers; the first one is chosen already."""
    slip = Slip(parent, text)
    slip.add_answers(yes, no)
    accepted = slip.exec() == QDialog.Accepted
    slip.deleteLater()
    return accepted


def ask_yes(parent, text: str) -> bool:
    """For things that cannot be taken back; the careful answer is chosen already."""
    slip = Slip(parent, text)
    slip.add_answers("Evet", "Vazgeç", careful=True)
    accepted = slip.exec() == QDialog.Accepted
    slip.deleteLater()
    return accepted


def tell(parent, text: str) -> None:
    slip = Slip(parent, text)
    slip.add_answers("Tamam")
    slip.exec()
    slip.deleteLater()
