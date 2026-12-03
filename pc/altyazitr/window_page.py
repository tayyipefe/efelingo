"""What the pages that change settings have in common."""
from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtWidgets import (QAbstractSpinBox, QComboBox, QFrame, QHBoxLayout, QScrollArea, QSlider,
                               QVBoxLayout, QWidget)

from .settings import Settings


class Page(QWidget):
    changed = Signal(bool)   # True when the translator must start again

    def __init__(self, settings: Settings):
        super().__init__()
        self.settings, self._loading = settings, False
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(0, 0, 0, 0)

    def scroll(self, layout) -> None:
        """The rest of the page, which may be longer than the window."""
        inside, area = QWidget(), QScrollArea()
        layout.setContentsMargins(2, 0, 10, 8)
        inside.setLayout(layout)
        area.setWidget(inside)
        area.setWidgetResizable(True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        area.setFrameShape(QFrame.NoFrame)
        self.column.addWidget(area, 1)
        for kind in (QComboBox, QAbstractSpinBox, QSlider):
            for field in inside.findChildren(kind):
                field.setFocusPolicy(Qt.StrongFocus)
                field.installEventFilter(self)

    def eventFilter(self, field, event):
        # the wheel moves the page; it must not change a value on its way
        if event.type() == QEvent.Wheel and not field.hasFocus():
            event.ignore()
            return True
        return super().eventFilter(field, event)

    @staticmethod
    def _row(*widgets) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(10)
        for widget in widgets:
            row.addWidget(widget)
        row.addStretch(1)
        return row

    def reload(self) -> None:
        self._loading = True
        self.show_profile(self.settings.profile)
        self._loading = False
        self.refresh()

    def show_profile(self, profile: dict) -> None:
        """Put the saved values into the fields."""

    def refresh(self) -> None:
        """Update what depends on other fields."""

    def _set(self, key: str, value, engine: bool = False) -> None:
        if not self._loading:
            self.settings.profile[key] = value
            self._tell(engine)

    def _set_global(self, key: str, value, engine: bool = True) -> None:
        if not self._loading:
            self.settings.data[key] = value
            self._tell(engine)

    def _tell(self, engine: bool) -> None:
        self.refresh()
        self.changed.emit(engine)
