"""What was read lately, who translated it and how long it took; and the page that shows it."""
import threading
import time

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLabel
from test_once import Engine, finish, menu, press
from test_worker_talks import ONE, screen

from altyazitr.cache import TranslationCache
from altyazitr.page_check import CheckPage
from altyazitr.records import MOST, SLOW, Records, seconds
from altyazitr.settings import GENERAL, complete_profile
from altyazitr.translation import TranslationService
from altyazitr.worker import SubtitleWorker


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


def some(records=None):
    records = records or Records()
    records.add("Konuşma", "Were is the map?", "Where is the map?", "Harita nerede?", "Gemini", 120, 0.9)
    records.add("Yazı", "New Game", "New Game", "Yeni Oyun", "önbellek", 80, 0.0)
    records.add("Konuşma", "Run!", "Run!", "", "cevap yok", 110, 2.0)
    records.add("Konuşma", "Wait for me.", "Wait for me.", "Beni bekle.", "Qwen", 130, SLOW + 1)
    return records


# the list ----------------------------------------------------------------------------
def test_newest_is_first():
    assert [r.read for r in some().all()] == ["Wait for me.", "Run!", "New Game", "Were is the map?"]


def test_names_of_the_engines_are_easy_to_understand():
    names = [r.engine for r in some().all()]
    assert names == ["Qwen", "Cevap yok", "Bellek", "Gemini"]
    records = Records()
    records.add("Yazı", "a", "a", "b", "Argos", 1, 1)
    assert records.all()[0].engine == "Argos (internetsiz)"


def test_correction_of_a_reading_is_kept():
    assert some().all()[-1].corrected == "Where is the map?"
    assert some().all()[0].corrected == ""


def test_same_text_read_again_takes_the_place_of_the_old_one():
    records = some()
    records.add("Konuşma", "Run!", "Run!", "Kaç!", "Gemini", 100, 0.7)
    found = [r for r in records.all() if r.read == "Run!"]
    assert len(found) == 1 and found[0].turkish == "Kaç!" and records.all()[0] is found[0]


def test_old_ones_are_forgotten():
    records = Records()
    for n in range(MOST + 30):
        records.add("Yazı", f"text {n}", "", f"yazı {n}", "Gemini", 1, 1)
    assert len(records.all()) == MOST and records.all()[0].read == f"text {MOST + 29}"


def test_change_can_be_noticed():
    records = Records()
    before = records.version
    some(records)
    middle = records.version
    records.clear()
    assert before != middle != records.version and records.all() == []


def test_many_threads_may_write():
    records = Records()

    def write(name):
        for n in range(200):
            records.add("Yazı", f"{name} {n}", "", "x", "Gemini", 1, 1)
            records.all()
    threads = [threading.Thread(target=write, args=(name,)) for name in "abcd"]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(records.all()) == MOST


def test_choices():
    records = some()
    assert len(records.chosen("all")) == 4
    assert {r.kind for r in records.chosen("talks")} == {"Konuşma"}
    assert [r.read for r in records.chosen("slow")] == ["Wait for me."]
    assert [r.read for r in records.chosen("none")] == ["Run!"]


def test_summary_tells_how_fast_it_is():
    text = some().summary()
    assert "Son 4 yazı" in text and "okuma 0,12 sn" in text
    assert "cevap 0,9 sn" in text          # the usual one; memory needs no answer
    assert "Gemini 1" in text and "Bellek 1" in text and "Cevap yok 1" in text


def test_summary_of_nothing():
    assert Records().summary() == "Henüz bir yazı okunmadı."


def test_seconds_are_written_the_turkish_way():
    assert seconds(0.124) == "0,12 sn" and seconds(0.9) == "0,9 sn" and seconds(12.34) == "12,3 sn"


# what the program writes down ------------------------------------------------------------
@pytest.fixture
def make(tmp_path):
    workers, cache = [], TranslationCache(tmp_path / "cache.db")

    def build(pictures=False, **changes):
        engine = Engine()
        service = TranslationService(engine, engine, cache, pictures=pictures)
        worker = SubtitleWorker(service, complete_profile({**GENERAL, **changes}), "x")
        worker.engine, worker.shown, worker.notes = engine, [], []
        worker.whole.connect(worker.shown.append, Qt.DirectConnection)
        worker.whole_told.connect(worker.notes.append, Qt.DirectConnection)
        workers.append(worker)
        return worker
    yield build
    for worker in workers:
        worker.stop()
    cache.close()


def wait_for(records, seconds=6.0):
    end = time.monotonic() + seconds
    while not records.all() and time.monotonic() < end:
        time.sleep(0.05)
    return records.all()


def test_whole_screen_is_written_down(make):
    worker = make()
    # Gemini answers in Turkish; an answer left in English would be dropped as no translation
    worker._service._online.translate_many = lambda texts: [f"TR menü {n}" for n, _ in enumerate(texts)]
    press(worker, menu())
    finish(worker, menu())
    found = wait_for(worker.records)
    assert len(found) == 3 and {r.kind for r in found} == {"Ekran"}
    assert found[0].engine == "Gemini" and found[0].read_ms > 0 and found[0].turkish.startswith("TR ")


def test_talk_is_written_down(make):
    class Reader(Engine):
        def read_many(self, pictures, context=()):
            return [(ONE, "Gizli haritayı bulmalıyız.") for _ in pictures]
    worker = make(pictures=True)
    worker._service._online = Reader()
    end = time.monotonic() + 3
    while time.monotonic() < end and not worker.records.all():
        worker._watch_screen(screen(ONE))
        time.sleep(0.08)
    found = worker.records.all()
    assert found and found[0].kind == "Konuşma" and "Gizli" in found[0].turkish


def test_subtitle_mode_is_written_down(make):
    worker = make(mode="above")
    worker._request("Where is the map?", None, time.monotonic(), 90.0)
    found = wait_for(worker.records)
    assert found[0].kind == "Altyazı" and found[0].turkish == "TR Where is the map?"
    assert found[0].read_ms == 90.0


# the page ----------------------------------------------------------------------------------
def texts(page):
    return [page.list.item(n).text() for n in range(page.list.count())]


def test_page_shows_both_languages_engine_and_times(app):
    page = CheckPage(some())
    rows = texts(page)
    assert len(rows) == 4
    assert "Wait for me." in rows[0] and "Beni bekle." in rows[0]
    assert "Qwen" in rows[0] and "cevap 4 sn" in rows[0] and "okuma 0,13 sn" in rows[0]


def test_page_shows_what_the_engine_really_read(app):
    page = CheckPage(some())
    assert "Where is the map?" in texts(page)[-1] and "Were is the map?" in texts(page)[-1]


def test_page_marks_what_is_slow_or_missing(app):
    page = CheckPage(some())
    marked = [bool(page.list.item(n).data(CheckPage.BAD)) for n in range(4)]
    assert marked == [True, True, False, False]


def test_page_without_turkish_says_so(app):
    assert any("Cevap yok" in t for t in texts(CheckPage(some())))


def test_choice_shows_only_some(app):
    page = CheckPage(some())
    page.choice.button("none").click()
    assert len(texts(page)) == 1 and "Run!" in texts(page)[0]
    page.choice.button("all").click()
    assert len(texts(page)) == 4


def test_new_record_comes_with_reload(app):
    records = some()
    page = CheckPage(records)
    records.add("Yazı", "Load Game", "", "Oyunu Yükle", "Gemini", 90, 0.5)
    page.reload()
    assert "Load Game" in texts(page)[0] and "Son 5 yazı" in page.summary.text()


def test_list_that_did_not_change_keeps_its_place(app):
    records = Records()
    for n in range(60):
        records.add("Yazı", f"text {n}", "", f"yazı {n}", "Gemini", 1, 1)
    page = CheckPage(records)
    page.setAttribute(Qt.WA_DontShowOnScreen)
    page.resize(600, 500)
    page.show()
    QApplication.processEvents()
    page.list.verticalScrollBar().setValue(300)
    page.reload()
    assert page.list.verticalScrollBar().value() == 300
    page.close()


def test_list_can_be_copied(app):
    page = CheckPage(some())
    page.copy.click()
    copied = QApplication.clipboard().text()
    assert "Beni bekle." in copied and "Qwen" in copied and copied.count("\n") >= 4


def test_list_can_be_emptied(app):
    records = some()
    page = CheckPage(records)
    page.empty.click()
    assert records.all() == [] and texts(page) == []
    assert "Henüz" in page.summary.text()


def test_page_says_that_the_list_stays_here(app):
    notes = " ".join(w.text() for w in CheckPage(some()).findChildren(QLabel))
    assert "bu bilgisayarda" in notes


# feedback ----------------------------------------------------------------------------------
def rated_page(tmp_path):
    from altyazitr.feedback import FeedbackBook
    book = FeedbackBook(tmp_path / "geri-bildirim.json")
    return CheckPage(some(), book, game=lambda: "Jedi"), book


def test_without_a_chosen_line_there_is_nothing_to_rate(app, tmp_path):
    page, _ = rated_page(tmp_path)
    assert not any(b.isEnabled() for b in page.scores.values())


def test_a_line_without_turkish_cannot_be_rated(app, tmp_path):
    page, _ = rated_page(tmp_path)
    page.choice.button("none").click()
    page.list.setCurrentRow(0)
    assert not any(b.isEnabled() for b in page.scores.values())


def test_the_rating_goes_to_the_chosen_line(app, tmp_path):
    page, book = rated_page(tmp_path)
    page.list.setCurrentRow(0)
    record = page.list.item(0).data(Qt.UserRole)
    page.scores["Daha kötü"].click()
    assert book.score_of("Jedi", record.corrected or record.read, record.turkish) == "Daha kötü"
    saved = book.all()[0]
    assert saved["motor"] == record.engine and saved["oyun"] == "Jedi"
    assert "Senin puanın: Daha kötü" in texts(page)[0]
    assert all("Senin puanın" not in t for t in texts(page)[1:])


def test_a_new_rating_changes_the_old_one(app, tmp_path):
    page, book = rated_page(tmp_path)
    page.list.setCurrentRow(0)
    page.scores["Daha kötü"].click()
    page.list.setCurrentRow(0)
    page.scores["Aynı"].click()
    assert len(book.all()) == 1 and "Senin puanın: Aynı" in texts(page)[0]


def test_ratings_are_deleted_only_when_the_player_says_yes(app, tmp_path, monkeypatch):
    from altyazitr import page_check
    page, book = rated_page(tmp_path)
    page.list.setCurrentRow(0)
    page.scores["Daha iyi"].click()
    monkeypatch.setattr(page_check, "ask_yes", lambda parent, text: False)
    page.forget.click()
    assert len(book.all()) == 1
    monkeypatch.setattr(page_check, "ask_yes", lambda parent, text: True)
    page.forget.click()
    assert book.all() == [] and "Senin puanın" not in texts(page)[0]
