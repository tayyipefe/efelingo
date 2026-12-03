"""The TV page of the notebook and the part of the program behind it."""
import threading
import time

import pytest
from PySide6.QtWidgets import QApplication

from altyazitr import tv_control
from altyazitr.saves import Saves
from altyazitr.settings import Settings
from altyazitr.settings_window import SettingsWindow
from altyazitr.talks import History, Notebook
from altyazitr.tv_control import TvControl
from altyazitr.tv_link import LinkError, Screen

SCREEN = Screen("192.168.1.20", 8765, "TCL Google TV", "tv")


@pytest.fixture(autouse=True, scope="module")
def app():
    yield QApplication.instance() or QApplication([])


@pytest.fixture
def settings(tmp_path):
    return Settings.load(tmp_path / "settings.json")


@pytest.fixture
def calls(monkeypatch):
    made = []

    def post(address, port, path, body, timeout=2.5):
        made.append((address, port, path, body))
        return {"ok": True, "name": "TCL", "lines": 12}
    monkeypatch.setattr(tv_control, "post", post)
    monkeypatch.setattr(tv_control, "find_screens", lambda: [SCREEN])
    monkeypatch.setattr(tv_control, "my_address", lambda towards: "192.168.1.5")
    return made


class FakeServer:
    made = []

    def __init__(self, token, translate, port=0, allowed=None):
        self.token, self.translate, self.port, self.closed = token, translate, 8767, False
        self.allowed = allowed
        FakeServer.made.append(self)

    def close(self):
        self.closed = True


@pytest.fixture
def control(settings, calls, monkeypatch):
    FakeServer.made = []
    monkeypatch.setattr(tv_control, "HelpServer", FakeServer)
    made = TvControl(settings, lambda texts: [t + "!" for t in texts], lambda: {"game": "Jedi"})
    made.told_all = []
    made.told.connect(made.told_all.append)
    yield made
    made.close()


def until(test, seconds=3):
    end = time.monotonic() + seconds
    while not test():
        assert time.monotonic() < end, "took too long"
        QApplication.processEvents()
        time.sleep(0.02)


def test_nothing_is_sent_before_it_is_asked_for(settings, control, calls):
    assert settings.data["tv"]["send"] is False and settings.data["tv"]["help"] is False
    control.apply()
    control.show("Run!", "Koş!", None)
    time.sleep(0.2)
    assert calls == [] and FakeServer.made == []


def test_a_found_television_is_remembered(settings, control):
    found = []
    control.found.connect(found.append)
    control.look_for()
    until(lambda: found)
    assert found == [[SCREEN]]
    control.choose(SCREEN)
    assert (settings.data["tv"]["address"], settings.data["tv"]["name"]) == (
        "192.168.1.20", "TCL Google TV")


def test_connecting_tries_the_code_and_tells(settings, control, calls):
    settings.data["tv"].update(address="192.168.1.20", code="4321")
    control.connect_now()
    until(lambda: control.told_all)
    address, port, path, body = calls[0]
    assert (address, port, path, body["code"]) == ("192.168.1.20", 8765, "/note", "4321")
    assert "bağlandı" in control.told_all[-1]


def test_helping_gives_the_television_a_secret_of_its_own(settings, control, calls):
    settings.data["tv"].update(address="192.168.1.20", code="4321", help=True)
    control.apply()
    control.connect_now()
    until(lambda: control.told_all)
    hello = next(body for _, _, path, body in calls if path == "/hello")
    assert (hello["address"], hello["port"]) == ("192.168.1.5", 8767)
    assert hello["token"] == settings.data["tv"]["token"] == FakeServer.made[0].token
    assert len(hello["token"]) == 32
    assert FakeServer.made[0].translate(["run"]) == ["run!"]
    assert FakeServer.made[0].allowed() == "192.168.1.20"
    settings.data["tv"]["help"] = False
    control.apply()
    assert FakeServer.made[0].closed


def test_no_code_is_told(settings, control, calls):
    settings.data["tv"].update(address="192.168.1.20", code="")
    control.connect_now()
    until(lambda: control.told_all)
    assert "kod" in control.told_all[-1] and calls == []


def test_a_television_out_of_reach_is_told(settings, control, monkeypatch):
    def broken(*args, **kwargs):
        raise LinkError("Televizyona ulaşılamadı")
    monkeypatch.setattr(tv_control, "post", broken)
    settings.data["tv"].update(address="192.168.1.20", code="4321")
    control.connect_now()
    until(lambda: control.told_all)
    assert control.told_all[-1].startswith("Televizyona ulaşılamadı")


def test_the_texts_of_the_game_are_sent(settings, control, calls):
    settings.data["tv"].update(address="192.168.1.20", code="4321")
    control.send_pack()
    until(lambda: any("12" in t for t in control.told_all))
    assert calls[-1][2] == "/pack" and calls[-1][3]["pack"] == {"game": "Jedi"}


def test_the_network_never_stops_the_window(settings, control, monkeypatch):
    slow = threading.Event()
    monkeypatch.setattr(tv_control, "post", lambda *a, **k: slow.wait(2) or {"ok": True})
    settings.data["tv"].update(address="192.168.1.20", code="4321")
    started = time.monotonic()
    control.connect_now()
    assert time.monotonic() - started < 0.2
    slow.set()


# the page ------------------------------------------------------------------------
@pytest.fixture
def window(settings, tmp_path):
    made = SettingsWindow(settings, Notebook(tmp_path / "d.json"), History(),
                          Saves(tmp_path / "k.json"))
    yield made
    made.close()


def test_the_page_keeps_what_was_chosen(settings, window):
    page, told = window.tv, []
    page.changed.connect(lambda: told.append(True))
    page.address.setText("192.168.1.20")
    page.code.setText("4321")
    page.send.setChecked(True)
    page.help.setChecked(True)
    assert page.all.isChecked()              # everything, as on the laptop
    page.all.setChecked(False)
    assert settings.data["tv"]["all"] is False
    assert settings.data["tv"]["address"] == "192.168.1.20"
    assert settings.data["tv"]["code"] == "4321"
    assert settings.data["tv"]["send"] and settings.data["tv"]["help"]
    assert told


def test_found_televisions_can_be_chosen(settings, window):
    page, chosen = window.tv, []
    page.chosen.connect(chosen.append)
    page.show_found([SCREEN, Screen("192.168.1.30", 8765, "Telefon", "tv")])
    assert page.list.count() == 2 and "192.168.1.20" in page.list.item(0).text()
    assert "aynı" in page.state.text()      # the address is compared with the television's screen
    page.list.setCurrentRow(1)
    assert chosen[-1].address == "192.168.1.30"
    assert page.address.text() == "192.168.1.30"
    page.show_found([])
    assert page.list.count() == 0 and "bulunamadı" in page.state.text()


def test_a_saved_television_is_shown_again(settings, tmp_path):
    settings.data["tv"].update(address="192.168.1.20", code="4321", send=True)
    made = SettingsWindow(settings, Notebook(tmp_path / "d.json"), History(),
                          Saves(tmp_path / "k.json"))
    assert made.tv.address.text() == "192.168.1.20" and made.tv.code.text() == "4321"
    assert made.tv.send.isChecked()
    made.close()


def test_saved_settings_never_hold_the_television(settings, tmp_path):
    settings.data["tv"].update(address="192.168.1.20", code="4321", token="secret")
    saves = Saves(tmp_path / "k.json")
    saves.add("x", settings)
    assert "secret" not in (tmp_path / "k.json").read_text(encoding="utf-8")
