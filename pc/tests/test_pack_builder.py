"""Filling a pack from a text file, as fast as the free allowance lets it."""
import json
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from altyazitr.pack_builder import PackBuilder
from altyazitr.packs import SHIPPED, GamePack
from altyazitr.settings import Settings
from altyazitr.settings_window import SettingsWindow


class Service:
    def __init__(self, refuse=0):
        self.refuse, self.asked = refuse, []

    def prepare(self, texts):
        if self.refuse:
            self.refuse -= 1
            return None
        self.asked.append(list(texts))
        return ["TR " + t for t in texts]

    def offline_for(self):
        return 0.0


def run(pairs, service, pack=None):
    pack = pack or GamePack({"game": "x"})
    builder = PackBuilder(service, pack, pairs, wait=0.01)
    seen, ended = [], []
    builder.progress.connect(lambda done, total: seen.append((done, total)), Qt.DirectConnection)
    builder.ended.connect(lambda new, message: ended.append((new, message)), Qt.DirectConnection)
    builder.run()
    return pack, seen, ended


def test_lines_are_translated_in_groups():
    service = Service()
    pack, seen, ended = run([(f"Line number {i}a", "") for i in range(70)], service)
    assert [len(x) for x in service.asked] == [30, 30, 10]
    assert pack.find("Line number 5a") == "TR Line number 5a"
    assert seen[-1] == (70, 70) and ended == [(70, "")]


def test_given_translations_and_known_lines_need_no_question():
    service = Service()
    pack, _, ended = run([("New Game", "Yeni Oyun"), ("Back", "")], service,
                         GamePack({"game": "x", "lines": [("Back", "Geri")]}))
    assert service.asked == [] and ended == [(1, "")]
    assert pack.find("Back") == "Geri"


def test_waits_when_google_gives_no_answer_yet():
    service = Service(refuse=3)
    pack, _, ended = run([("Open the door", "")], service)
    assert pack.find("Open the door") == "TR Open the door" and ended == [(1, "")]


def test_gives_up_with_a_message_when_gemini_stays_away():
    service = Service(refuse=10 ** 6)
    service.offline_for = lambda: 1800.0
    _, _, ended = run([("Open the door", "")], service)
    assert ended[0][0] == 0 and "Gemini" in ended[0][1]


def test_can_be_stopped():
    service = Service(refuse=10 ** 6)
    builder = PackBuilder(service, GamePack(), [("Open the door", "")], wait=0.01)
    builder.stop()
    builder.run()
    assert service.asked == []


def test_shipped_packs_are_in_order():
    for path in Path(SHIPPED).glob("*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        pack = GamePack(data)
        assert data["game"] and len(pack) == len(data["lines"]), path.name
        assert all(en.strip() and tr.strip() for en, tr in data["lines"])
        for en, tr in data["lines"]:
            assert pack.find(en) == tr


@pytest.mark.parametrize("read, turkish", [
    ("Praess an cy bat (on h", "Herhangi bir düğmeye bas"),
    ("Might I ask Vora you r assistance?", "Yardımınızı isteyebilir miyim?"),
    ("Cu Lina racy CuniosiCcy", "Mutfak Merakı"), ("Culinary Curios i C cy", "Mutfak Merakı"),
    ("Do ember, (bi sücon is on screen Do not switch off the power when", None),
    ("Neto Game", None), ("-'I-rocaö Game", None)])
def test_real_misreadings_of_the_hobbit_game(read, turkish):
    data = json.loads((Path(SHIPPED) / "lego-the-hobbit.json").read_text(encoding="utf-8"))
    found = GamePack(data).find(read)
    assert found == turkish if turkish else found in (None, "Yeni Oyun", "Oyun Yükle",
                                                      "Bu simge ekrandayken cihazı kapatma.")
