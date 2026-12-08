# SPDX-License-Identifier: AGPL-3.0-only
"""The Öğren page: reading word by word, the turns of "Kelime sına", the goal, Anki and clearing."""
import random

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from altyazitr import page_learn
from altyazitr.learn_views import RIGHT, WRONG
from altyazitr.page_learn import LearnPage
from altyazitr.progress import CARD, LISTEN, MATCH
from altyazitr.saves import Saves
from altyazitr.settings import Settings
from altyazitr.settings_window import LEARN, SettingsWindow
from altyazitr.talks import History, Notebook

from test_learning import learning_with_words


class FakeSpeaker:
    def __init__(self, can_speak=True):
        self.can_speak, self.said = can_speak, []

    def say(self, text):
        self.said.append(text)


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


@pytest.fixture
def speaker():
    return FakeSpeaker()


@pytest.fixture
def page(app, tmp_path, speaker):
    learning = learning_with_words(tmp_path)
    made = LearnPage(Settings.load(tmp_path / "settings.json"), learning, speaker)
    made.quiz._random = random.Random(3)
    made.resize(700, 600)
    made.show()
    yield made
    made.close()


def test_the_home_rows_count_the_book(page):
    assert page.lines_count.text() == "2 cümle, 5 kelime"
    assert page.learned_count.text() == "0 kelime öğrenildi"
    assert page.today.text() == "Seri yok. Kelime sına'da günde 10 doğru yap, seri başlasın."
    assert page.anki_count.text() == "5 kelime, dosyaya"
    assert page.frequent.text().startswith("En çok geçenler: ")
    assert "ship (gemi)" in page.frequent.text()


def test_choosing_a_goal_changes_the_day(page):
    page.goal.button("5").click()
    assert page._learning.progress.goal == 5
    assert "günde 5 doğru" in page.today.text()


def test_reading_shows_the_last_line_with_the_turkish_of_each_word(page, speaker):
    page.reading.click()
    read = page.read
    assert page.stack.currentWidget() is read
    assert read.count.text() == "Cümle 2 / 2"
    assert ("force", "güç") in read.words.words and ("Trust", "güven") in read.words.words
    assert read.turkish.text() == "Güce güven."
    QTest.keyClick(read, Qt.Key_Left)
    assert read.count.text() == "Cümle 1 / 2" and not read.back.isEnabled()
    read.aloud.click()
    assert speaker.said[-1] == "Stay close to the ship."
    read.words.spoken.emit("ship")
    assert speaker.said[-1] == "ship"
    read.close_button.click()
    assert page.stack.currentWidget() is page.home


def test_a_click_on_a_word_says_it(page, speaker):
    page.open_read()
    QApplication.processEvents()
    first = page.read.words._places(page.read.words.width())[0][0]
    QTest.mouseClick(page.read.words, Qt.LeftButton, pos=first.center().toPoint())
    assert speaker.said[-1] == page.read.words.words[0][0]


def test_reading_an_empty_book_says_how_it_fills(app, tmp_path):
    from altyazitr.learning import Learning
    empty = LearnPage(Settings.load(tmp_path / "s.json"), Learning(None, lambda text: ""), FakeSpeaker())
    empty.open_read()
    assert not empty.read.empty.isHidden() and empty.read.words.isHidden()
    assert not empty.wipe.isVisible() and empty.anki.isHidden()


def test_a_right_card_counts_towards_the_goal(page):
    page.asking.click()
    quiz = page.quiz
    assert quiz.kind == CARD and quiz.quiz is not None
    assert quiz.heading.text() == "Bu kelime ne demek?" and quiz.word.text() == quiz.quiz.word
    QTest.keyClick(quiz, Qt.Key_1 + quiz.quiz.answer)
    assert quiz.result.text() == "Doğru!"
    assert quiz.options[quiz.quiz.answer].fill == RIGHT
    assert page._learning.progress.today().right == 1
    assert quiz.hint.text() == "Bu sefer 1 doğru, 0 yanlış. Öğrenilen kelime: 0 / 5"
    assert quiz.goal.today.right == 1


def test_a_wrong_card_shows_the_right_meaning(page):
    page.open_quiz()
    quiz = page.quiz
    wrong = (quiz.quiz.answer + 1) % 4
    quiz.options[wrong].click()
    assert quiz.result.text() == f"Doğrusu: {quiz.quiz.options[quiz.quiz.answer]}"
    assert quiz.options[wrong].fill == WRONG
    quiz.options[quiz.quiz.answer].click()       # one answer a card
    assert page._learning.progress.today().right == 0


def test_the_third_turn_is_listening(page, speaker):
    page.open_quiz()
    quiz = page.quiz
    for _ in range(2):
        quiz.choose(quiz.quiz.answer)
        QTest.keyClick(quiz, Qt.Key_Return)
    assert quiz.kind == LISTEN
    assert quiz.heading.text() == "Dinle: bu kelime ne demek?"
    assert quiz.word.isHidden() and not quiz.listen.isHidden()
    QTest.qWait(500)
    assert speaker.said[-1] == quiz.quiz.word
    quiz.choose(quiz.quiz.answer)
    assert not quiz.word.isHidden()


def test_without_a_voice_the_third_turn_is_a_card(app, tmp_path):
    learning = learning_with_words(tmp_path)
    made = LearnPage(Settings.load(tmp_path / "s.json"), learning, FakeSpeaker(can_speak=False))
    made.open_quiz()
    for _ in range(2):
        made.quiz.choose(made.quiz.quiz.answer)
        made.quiz.next()
    assert made.quiz.kind == CARD


def to_match(page):
    page.open_quiz()
    quiz = page.quiz
    while quiz.kind != MATCH:
        if quiz.quiz is not None:
            quiz.choose(quiz.quiz.answer)
        quiz.next()
    return quiz


def test_the_fourth_turn_matches_five_words(page):
    quiz = to_match(page)
    assert quiz.pages.currentIndex() == 1 and len(quiz.pairs) == 5
    quiz.right_cells[0].click()
    assert quiz.match_note.text() == "Önce soldan bir kelime seç."
    word = quiz.left_side[0]
    quiz.left_cells[0].click()
    assert quiz.left_cells[0].ring
    other = next(row for row, n in enumerate(quiz.right_side) if n != word)
    quiz.right_cells[other].click()
    assert word in quiz.missed and quiz.right_cells[other].fill == WRONG
    for row, n in enumerate(quiz.left_side):
        quiz.left_cells[row].click()
        quiz.right_cells[quiz.right_side.index(n)].click()
    assert quiz.matched == set(range(5))
    assert quiz.done.text().startswith("Bitti! ") and quiz.done.text().endswith("4 / 5 ilk seferde.")
    assert all(cell.fill == RIGHT for cell in quiz.left_cells)
    assert not quiz.match_next.isHidden()
    QTest.keyClick(quiz, Qt.Key_Return)
    assert quiz.kind == CARD and quiz.pairs is None


def test_meeting_the_goal_is_cheered(page):
    page.goal.button("5").click()
    page.open_quiz()
    quiz = page.quiz
    for _ in range(5):
        if quiz.pairs is not None:
            break
        quiz.choose(quiz.quiz.answer)
        if page._learning.progress.goal_met_today():
            break
        quiz.next()
    if not page._learning.progress.goal_met_today():
        for row, n in enumerate(quiz.left_side):
            quiz.pick_word(n)
            quiz.pick_meaning(n)
            if page._learning.progress.goal_met_today():
                break
    assert quiz.cheer.text() == "Günlük hedef tamam! Seri: 1 gün." and not quiz.cheer.isHidden()


def test_too_few_meanings_leave_the_quiz_empty(app, tmp_path):
    from altyazitr.learning import Learning
    made = LearnPage(Settings.load(tmp_path / "s.json"), Learning(None, lambda text: ""), FakeSpeaker())
    made.open_quiz()
    assert made.quiz.pages.currentIndex() == 2
    assert made.quiz.empty.text().startswith("Sınav için en az 4 kelimenin anlamı gerekli.")


def test_anki_gets_the_words_with_their_lines(page, tmp_path, monkeypatch):
    told = []
    monkeypatch.setattr(page_learn.slips, "tell", lambda parent, text: told.append(text))
    place = tmp_path / "kelimeler.txt"
    assert page.write_anki(place)
    text = place.read_text(encoding="utf-8")
    assert text.startswith("#separator:tab\n") and "ship\tgemi" in text
    assert told == ["Kaydedildi. Anki'de İçe aktar ile bu dosyayı aç."]


def test_clearing_asks_first(page, monkeypatch):
    monkeypatch.setattr(page_learn.slips, "ask_yes", lambda parent, text: False)
    page.wipe.click()
    assert page._learning.book.tally().lines == 2
    monkeypatch.setattr(page_learn.slips, "ask_yes", lambda parent, text: True)
    page.wipe.click()
    assert page._learning.book.tally().lines == 0
    assert page.lines_count.text() == "0 cümle, 0 kelime" and page.wipe.isHidden()


def test_the_reminder_choice_is_a_setting(page):
    heard = []
    page.remind_changed.connect(heard.append)
    page.remind.button("on").click()
    assert page._settings.data["remind"] is True and heard == [True]
    page.remind.button("off").click()
    assert page._settings.data["remind"] is False and heard == [True, False]


def test_the_window_has_the_learn_divider_after_the_notebook(app, tmp_path):
    window = SettingsWindow(Settings.load(tmp_path / "settings.json"), Notebook(tmp_path / "d.json"), History(),
                            Saves(tmp_path / "k.json"), learning=learning_with_words(tmp_path),
                            speaker=FakeSpeaker())
    assert [t.text() for t in window.tabs][4:7] == ["Defter", "Öğren", "Çeviri"]
    window.open_quiz()
    assert window.page() == LEARN and window.learn.stack.currentWidget() is window.learn.quiz
    window.close()
