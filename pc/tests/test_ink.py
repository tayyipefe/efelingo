"""Hand-drawn strokes and the fields that are made of them."""
import numpy as np
import pytest
from PySide6.QtCore import QPoint, QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QRegion
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from altyazitr import ink, sketch


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


def colors(widget, wide=None, tall=None):
    """The picture of a widget on white paper, as numbers (red, green, blue)."""
    size = QSize(wide or widget.sizeHint().width(), tall or widget.sizeHint().height())
    widget.resize(size)
    widget.ensurePolished()
    QApplication.processEvents()
    image = QImage(size, QImage.Format_RGB888)
    image.fill(Qt.white)
    p = QPainter(image)
    widget.render(p, QPoint(), QRegion(), QWidget.DrawChildren)
    p.end()
    return np.frombuffer(image.constBits(), np.uint8).reshape(
        image.height(), image.bytesPerLine())[:, :image.width() * 3].reshape(
        image.height(), image.width(), 3).astype(int)


def red(picture):
    return int(((picture[..., 0] - picture[..., 1] > 70)
                & (picture[..., 0] - picture[..., 2] > 70)).sum())


def yellow(picture):
    return int(((picture[..., 0] > 190) & (picture[..., 1] > 170)
                & (picture[..., 2] < 160)).sum())


# strokes -------------------------------------------------------------------------
@pytest.mark.parametrize("draw", [
    lambda s: sketch.line(QPointF(0, 0), QPointF(200, 0), s),
    lambda s: sketch.box(QRectF(0, 0, 200, 60), s),
    lambda s: sketch.ring(QRectF(0, 0, 120, 40), s),
    lambda s: sketch.hatch(QRectF(0, 0, 120, 40), s),
    lambda s: sketch.wave(QPointF(0, 10), 200, s),
    lambda s: sketch.torn(QRectF(0, 0, 200, 60), s)])
def test_a_stroke_is_the_same_every_time_and_stays_near_its_place(draw):
    assert draw(3) == draw(3) and draw(3) != draw(4)
    place = draw(3).boundingRect()
    assert place.left() > -50 and place.right() < 250 and place.top() > -12
    assert place.bottom() < 72


def test_a_ring_grows_while_it_is_drawn(app):
    rect = QRectF(0, 0, 120, 40)
    parts = [sketch.ring(rect, 1, part).length() for part in (0.1, 0.5, 1.0)]
    assert parts == sorted(parts) and parts[0] < parts[2] / 3


@pytest.mark.parametrize("font", [lambda: sketch.hand(14), lambda: sketch.title(30)])
def test_handwriting_knows_turkish(app, font):
    from PySide6.QtGui import QRawFont
    raw = QRawFont.fromFont(font())
    assert all(raw.supportsCharacter(ord(c)) for c in "ğüşıöçĞÜŞİÖÇ")


# fields ------------------------------------------------------------------------------
def test_the_chosen_answer_is_circled_in_red(app):
    choice = ink.Choice([("Bir", "1"), ("İki", "2")])
    choice.resize(choice.sizeHint())
    first, second = (choice.button(v) for v in "12")
    assert red(colors(first)) > 60 and red(colors(second)) == 0
    seen = []
    choice.changed.connect(seen.append)
    second.click()
    QTest.qWait(ink.DRAWING_MS + 120)
    assert choice.value() == "2" and seen == ["2"]
    assert red(colors(second)) > 60 and red(colors(first)) == 0


def test_the_ring_is_drawn_bit_by_bit_when_it_can_be_seen(app):
    choice = ink.Choice([("Bir", "1"), ("İki", "2")])
    choice.show()
    QTest.qWaitForWindowExposed(choice)
    second = choice.button("2")
    second.click()
    assert second.part < 1
    QTest.qWait(ink.DRAWING_MS + 150)
    assert second.part == 1
    choice.close()


def test_no_drawing_time_when_the_player_turned_animations_off(app, monkeypatch):
    monkeypatch.setattr(ink, "moving", lambda: False)
    choice = ink.Choice([("Bir", "1"), ("İki", "2")])
    choice.show()
    choice.button("2").click()
    assert choice.button("2").part == 1
    choice.close()


def test_a_ticked_box_has_a_red_tick(app):
    check = ink.Check("Kalın")
    assert red(colors(check)) == 0
    check.setChecked(True)
    QTest.qWait(ink.DRAWING_MS + 120)
    assert red(colors(check)) > 20


def test_the_words_beside_a_box_can_be_clicked_too(app):
    check = ink.Check("Yazıları Gemini resimden okusun")
    check.resize(check.sizeHint())
    QTest.mouseClick(check, Qt.LeftButton, pos=QPoint(check.width() - 12, check.height() // 2))
    assert check.isChecked()


def test_a_click_on_the_ruler_goes_there(app):
    ruler = ink.Ruler(0, 100)
    ruler.resize(300, 40)
    seen = []
    ruler.valueChanged.connect(seen.append)
    QTest.mouseClick(ruler, Qt.LeftButton, pos=QPoint(150, 20))
    assert 45 <= ruler.value() <= 55 and seen
    QTest.mouseClick(ruler, Qt.LeftButton, pos=QPoint(299, 20))
    assert ruler.value() == 100


def test_main_button_is_marked_yellow(app):
    assert yellow(colors(ink.Button("Kaydet", main=True))) > 400
    assert yellow(colors(ink.Button("Vazgeç"))) == 0


def test_what_cannot_be_used_is_fainter(app):
    button = ink.Button("Sil")
    strong = colors(button).min()
    button.setEnabled(False)
    assert colors(button).min() > strong + 30


def test_every_field_can_be_drawn(app):
    made = [ink.Blank(), ink.FontBlank(), ink.Number(), ink.Decimal(), ink.Lines(), ink.Rows("game"),
            ink.Rows("pair"), ink.Rows("save")]
    made[0].addItems(["Alt sol", "Alt orta"])
    for rows in made[5:]:
        rows.addItem("Birinci satır\nikinci satır")
        rows.setCurrentRow(0)
    for widget in made:
        picture = colors(widget, 300, 90)
        assert picture.min() < 140, type(widget).__name__


def test_a_chosen_row_is_marked_yellow(app):
    rows = ink.Rows("game")
    rows.setAttribute(Qt.WA_DontShowOnScreen)
    rows.setStyleSheet(ink.STYLE)
    rows.show()
    rows.resize(400, 120)
    QApplication.processEvents()
    rows.addItem("Star Wars Jedi: Survivor\naçık")
    assert yellow(colors(rows, 400, 120)) < 50
    rows.setCurrentRow(0)
    assert yellow(colors(rows, 400, 120)) > 800


def test_long_rows_become_taller(app):
    rows = ink.Rows("pair")
    rows.resize(320, 300)
    rows.setAttribute(Qt.WA_DontShowOnScreen)
    rows.setStyleSheet(ink.STYLE)
    rows.addItem("Short one.\nKısa.")
    rows.addItem("This is a much longer sentence that needs more than one line to be read."
                 "\nBu, okunmak için birden çok satıra ihtiyaç duyan çok daha uzun bir cümle.")
    rows.show()
    assert rows.visualItemRect(rows.item(1)).height() > 1.6 * rows.visualItemRect(
        rows.item(0)).height()
    rows.close()


def test_a_color_is_shown_as_a_crayon_spot(app):
    box = ink.ColorBox([("Kırmızı", "#ff0000"), ("Otomatik", "auto")])
    box.show_value("#ff0000")
    assert red(colors(box, 260, 40)) > 60
    seen = []
    box.picked.connect(seen.append)
    box.show_value("auto")
    assert seen == [] and box.currentData() == "auto"
    assert QColor("#ff0000").isValid()
