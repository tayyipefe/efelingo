# SPDX-License-Identifier: AGPL-3.0-only
"""The cases of BadgesTest.kt and the new ones of LearnTextTest.kt, ProgressTest.kt and ReminderTest.kt of the Android
app: the badges, the streak line of the tray and the one question about the evening reminder."""
from datetime import timezone

import pytest
from PySide6.QtWidgets import QApplication

from altyazitr import learn_badges as badges
from altyazitr import page_learn
from altyazitr.learn_badges import Stats
from altyazitr.learning import Learning
from altyazitr.page_learn import LearnPage
from altyazitr.progress import Progress, Today, reminder_offer
from altyazitr.settings import Settings

from test_learn_page import FakeSpeaker
from test_learning import NOON, learning_with_words

DAY = 86_400_000
TEN_AM = 20_000 * DAY + 10 * 3_600_000


def ids(found) -> list[str]:
    return [b.id for b in found]


def test_nothing_is_earned_at_the_start():
    assert badges.earned(Stats(0, 0, 0)) == []


def test_each_kind_is_earned_by_its_own_count():
    assert ids(badges.earned(Stats(best=9, learned=12, met=150))) == ["streak-3", "streak-7", "learned-10", "met-100"]


def test_only_badges_not_kept_yet_are_new():
    assert ids(badges.fresh(Stats(7, 0, 0), {"streak-3"})) == ["streak-7"]


def test_a_kept_badge_stays_even_when_its_count_falls_back():
    assert ids(badges.shown(Stats(0, 4, 0), {"learned-10"})) == ["learned-10"]


def test_the_next_badge_of_each_kind_is_the_nearest_one_not_earned():
    assert [(b.id, now) for b, now in badges.next_ones(Stats(9, 12, 150))] == \
        [("streak-14", 9), ("learned-50", 12), ("met-500", 150)]


def test_a_kind_with_every_badge_earned_has_no_next():
    assert all(b.kind != badges.STREAK for b, _ in badges.next_ones(Stats(500, 0, 0)))


def test_the_badges_say_how_many_and_what_comes_next():
    assert badges.badges_text(Stats(9, 12, 150), {"streak-3", "streak-7", "met-100"}) == \
        (f"Rozet: 4 / {len(badges.ALL)}. Sıradaki: 2 haftalık seri (9 / 14 gün), 50 kelime öğren (12 / 50), "
         "oyunda 500 kelime gör (150 / 500).")


def test_without_badges_it_says_how_to_earn_one():
    assert badges.badges_text(Stats(0, 0, 0), set()) == \
        "Rozet yok. Sıradaki: 3 günlük seri (0 / 3 gün), 10 kelime öğren (0 / 10), oyunda 100 kelime gör (0 / 100)."


def test_with_every_badge_earned_they_are_all_yours():
    assert badges.badges_text(Stats(100, 500, 1000), set()) == f"Rozet: {len(badges.ALL)} / {len(badges.ALL)}. Hepsi senin."


def test_a_new_badge_is_cheered():
    assert badges.cheer_text([b for b in badges.ALL if b.id == "streak-7"]) == "Yeni rozet: 1 haftalık seri!"
    assert badges.cheer_text([b for b in badges.ALL if b.id == "learned-10"]) == "Yeni rozet: 10 kelime öğrendin!"


def test_the_tray_tells_the_streak_and_today():
    assert badges.tray_text(Today(right=3, goal=10, streak=4, best=4, freezes=0, xp=30)) == "4 günlük seri, bugün 3 / 10"
    assert badges.tray_text(Today(right=0, goal=5, streak=0, best=2, freezes=0, xp=0)) == "Seri yok, bugün 0 / 5"
    assert badges.tray_text(Today(right=12, goal=10, streak=5, best=5, freezes=0, xp=120)) == "5 günlük seri, bugün tamam"


def test_the_reminder_is_offered_once_when_it_is_off():
    assert reminder_offer(on=False, asked=False)
    assert not reminder_offer(on=False, asked=True)
    assert not reminder_offer(on=True, asked=False)


def test_earned_badges_are_kept_in_the_file_and_cleared_with_it(tmp_path):
    path = tmp_path / "progress.json"
    Progress(path, lambda: TEN_AM, timezone.utc).keep(["streak-3", "learned-10"])
    again = Progress(path, lambda: TEN_AM, timezone.utc)
    assert again.badges() == {"streak-3", "learned-10"}
    again.clear()
    assert again.badges() == set()


def test_a_badge_earned_while_answering_is_cheered_once_and_kept(tmp_path):
    learning = Learning(tmp_path, lambda text: "x", clock=lambda: NOON)
    words = ["lightsaber", "crystal", "hyperdrive", "blaster", "droid", "starship", "cockpit", "holocron", "bounty",
             "hunter"]
    learning.book.record(" ".join(words).capitalize() + ".", "x")
    for word in words:
        learning.book.define(word, "x")
    said = [learning.answer(word, True) for word in words for _ in range(3)]
    # a word is learned at its third right answer: the tenth one at the very last answer
    assert [s for s in said if s] == ["Günlük hedef tamam! Seri: 1 gün.", "Yeni rozet: 10 kelime öğrendin!"]
    assert said[-1] == "Yeni rozet: 10 kelime öğrendin!"
    assert learning.progress.badges() == {"learned-10"}
    assert learning.answer("hunter", True) is None


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


def test_the_first_goal_met_asks_once_about_the_reminder(app, tmp_path, monkeypatch):
    asked = []
    monkeypatch.setattr(page_learn.slips, "ask", lambda parent, text, yes, no: asked.append((text, yes, no)) or True)
    settings = Settings.load(tmp_path / "settings.json")
    learning = learning_with_words(tmp_path)
    learning.progress.goal = 5
    page = LearnPage(settings, learning, FakeSpeaker())
    page.offer_reminder()
    assert asked == []          # not shown: nothing asked
    page.show()
    heard = []
    page.remind_changed.connect(heard.append)
    for word in ("stay", "close", "ship", "trust", "force"):
        learning.answer(word, True)
    page.offer_reminder()
    assert len(asked) == 1 and asked[0][1:] == ("Hatırlat", "Gerek yok")
    assert asked[0][0].startswith("Serin başladı. Serini korumak için her akşam 8'de hatırlatayım mı?")
    assert settings.data["remind"] is True and settings.data["remind_asked"] is True and heard == [True]
    page.offer_reminder()
    assert len(asked) == 1
    page.close()


def test_turning_the_reminder_on_or_off_counts_as_asked(app, tmp_path):
    settings = Settings.load(tmp_path / "settings.json")
    page = LearnPage(settings, learning_with_words(tmp_path), FakeSpeaker())
    page.remind.button("on").click()
    assert settings.data["remind_asked"] is True
    page.close()


def test_the_page_shows_the_badges(app, tmp_path):
    page = LearnPage(Settings.load(tmp_path / "settings.json"), learning_with_words(tmp_path), FakeSpeaker())
    assert page.badges.text().startswith("Rozet yok. Sıradaki: 3 günlük seri (0 / 3 gün)")
    page.close()
