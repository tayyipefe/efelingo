import numpy as np
import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from altyazitr.area_picker import AreaPicker


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


@pytest.fixture
def picker(app):
    window = AreaPicker(np.zeros((540, 960, 3), np.uint8), [0.1, 0.75, 0.9, 0.96])
    window.resize(960, 540)
    window.show()
    yield window
    window.close()


def drag(widget, start, end):
    QTest.mousePress(widget, Qt.LeftButton, pos=QPoint(*start))
    QTest.mouseMove(widget, QPoint(*end))
    QTest.mouseRelease(widget, Qt.LeftButton, pos=QPoint(*end))


def test_drawn_area_is_saved_as_ratios(picker):
    saved = []
    picker.picked.connect(saved.append)
    drag(picker, (96, 270), (864, 486))
    QTest.keyClick(picker, Qt.Key_Return)
    assert saved[0] == pytest.approx([0.1, 0.5, 0.9, 0.9], abs=0.01)


def test_area_drawn_backwards_is_turned_around(picker):
    saved = []
    picker.picked.connect(saved.append)
    drag(picker, (864, 486), (96, 270))
    QTest.keyClick(picker, Qt.Key_Return)
    assert saved[0] == pytest.approx([0.1, 0.5, 0.9, 0.9], abs=0.01)


def test_tiny_area_is_ignored(picker):
    saved = []
    picker.picked.connect(saved.append)
    drag(picker, (100, 100), (103, 102))
    QTest.keyClick(picker, Qt.Key_Return)
    assert saved[0] == pytest.approx([0.1, 0.75, 0.9, 0.96])


def test_escape_saves_nothing(picker):
    saved = []
    picker.picked.connect(saved.append)
    drag(picker, (96, 270), (864, 486))
    QTest.keyClick(picker, Qt.Key_Escape)
    assert saved == []
