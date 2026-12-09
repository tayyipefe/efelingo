# SPDX-License-Identifier: AGPL-3.0-only
"""The evening reminder of the Öğren page and the lines that reach the lesson book, in the whole program."""
import time
from datetime import datetime
from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QApplication

from altyazitr import app as module
from altyazitr.settings import Settings
from altyazitr.settings_window import LEARN


def at(hour: int, day: int = 8) -> int:
    return int(datetime(2026, 12, day, hour, 0).timestamp() * 1000)


@pytest.fixture
def program(tmp_path, monkeypatch):
    qt = QApplication.instance() or QApplication([])
    monkeypatch.setattr(module, "APP_DIR", tmp_path)
    monkeypatch.setattr(module, "Hotkeys", lambda app, actions: type("H", (), {"close": lambda self: None})())
    settings = Settings.load(tmp_path / "settings.json")
    monkeypatch.setattr(module.Settings, "load", classmethod(lambda cls: settings))
    made = module.AltyaziApp(qt, show_in_capture=True)
    made.tray.hide()
    made.shown = []
    made.tray.showMessage = lambda title, text, *rest: made.shown.append(text)
    yield made
    made._status_timer.stop()
    made._reminder.stop()
    made.page.close()
    made.card.close()
    made._cache.close()
    made.window.close()


def test_no_reminder_while_it_is_off(program):
    program.check_reminder(at(21))
    assert program.shown == []


def test_the_reminder_comes_once_an_evening_from_eight_on(program, monkeypatch):
    # turning it on checks at once; in the morning, so the run does not hang on the clock
    monkeypatch.setattr(module, "time", SimpleNamespace(time=lambda: at(9) / 1000, monotonic=time.monotonic))
    program.window.learn.remind.button("on").click()
    assert program.settings.data["remind"] is True
    assert program.shown == ["Hedefin tamam değilse akşam 8'de hatırlatırım"]
    program.shown.clear()
    program.check_reminder(at(19))
    assert program.shown == []
    program.check_reminder(at(20))
    assert program.shown == ["Bugün 10 kelime bil, serin başlasın. Tıkla, kelime sına."]
    program.check_reminder(at(22))
    assert len(program.shown) == 1
    program.check_reminder(at(20, day=9))
    assert len(program.shown) == 2


def test_clicking_the_reminder_opens_the_quiz(program):
    program.settings.data["remind"] = True
    program.check_reminder(at(21))
    program._message_clicked()
    assert program.window.isVisible() and program.window.page() == LEARN
    assert program.window.learn.stack.currentWidget() is program.window.learn.quiz


def test_other_messages_open_nothing_when_clicked(program):
    program._message_clicked()
    assert not program.window.isVisible()


def test_a_translated_line_goes_to_the_lesson_book(program):
    program.learning.meanings.want = lambda keys: None
    program.settings.profile["game"] = "Jedi"
    program.learn_talk("1-2", "Stay close to the ship.", "Gemiye yakın dur.")
    assert program.learning.book.lines()[0].game == "Jedi"


def test_the_tray_tells_the_state_the_streak_and_today(program):
    program._set_status("Çalışıyor")
    assert program.tray.toolTip() == "Efelingo: Çalışıyor\nSeri yok, bugün 0 / 10"
    program._set_status("x" * 300)
    assert len(program.tray.toolTip()) <= 127 and program.tray.toolTip().endswith("\nSeri yok, bugün 0 / 10")
