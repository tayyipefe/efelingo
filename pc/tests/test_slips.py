"""Questions are asked on a torn piece of paper."""
import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit

from altyazitr import slips


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


def soon(do):
    def run():
        do(next(w for w in QApplication.topLevelWidgets() if isinstance(w, slips.Slip)
                and w.isVisible()))
    QTimer.singleShot(60, run)


def test_a_text_is_given_back(app):
    def answer(slip):
        slip.field.setText("Ghost of Tsushima")
        QTest.keyClick(slip.field, Qt.Key_Return)
    soon(answer)
    assert slips.ask_text(None, "Oyunun adı:") == ("Ghost of Tsushima", True)


def test_escape_means_no_answer(app):
    soon(lambda slip: QTest.keyClick(slip, Qt.Key_Escape))
    assert slips.ask_text(None, "Oyunun adı:") == ("", False)


def test_a_secret_is_not_shown(app):
    seen = []
    soon(lambda slip: (seen.append(slip.field.echoMode()), slip.reject()))
    slips.ask_text(None, "Anahtar:", secret=True)
    assert seen == [QLineEdit.Password]


def test_yes_and_no(app):
    soon(lambda slip: slip.yes.click())
    assert slips.ask_yes(None, "Silinsin mi?")
    soon(lambda slip: slip.no.click())
    assert not slips.ask_yes(None, "Silinsin mi?")


def test_return_does_not_delete_anything(app):
    """The careful answer is the one that is chosen already."""
    soon(lambda slip: QTest.keyClick(slip, Qt.Key_Return))
    assert not slips.ask_yes(None, "Silinsin mi?")


def test_a_message_only_has_to_be_read(app):
    seen = []
    soon(lambda slip: (seen.append(slip.text), seen.append(slip.grab().isNull()), slip.yes.click()))
    slips.tell(None, "Önce oyunu aç.")
    assert seen == ["Önce oyunu aç.", False]


def test_long_questions_fit_on_the_paper(app):
    sizes = []
    for text in ("Kısa.", "Çok uzun bir soru. " * 20):
        soon(lambda slip: (sizes.append(slip.height()), slip.reject()))
        slips.ask_yes(None, text)
    assert sizes[1] > sizes[0]
