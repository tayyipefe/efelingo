"""Everything the laptop translates goes to the television, as it looks on the laptop."""
import base64
import time

import numpy as np
import pytest
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from altyazitr import tv_control, tv_link
from altyazitr.full_overlay import Item
from altyazitr.settings import Settings, complete_profile
from altyazitr.tv_control import TvControl
from altyazitr.tv_link import LinkError
from altyazitr.tv_pictures import Canvas, Piece, Pictures, game_area, on_game
from altyazitr.window_finder import Rect


@pytest.fixture(autouse=True, scope="module")
def app():
    yield QApplication.instance() or QApplication([])


@pytest.fixture
def profile():
    return complete_profile({"game": "Jedi", "mode": "full"})


def item(text, x=200, y=300, w=300, h=40, **more):
    return Item(text, (x / 1920, y / 1080, w / 1920, h / 1080), (90, 40, 20), h / 1080, False, **more)


def picture(piece):
    image = QImage()
    assert image.loadFromData(piece.data)
    return image


def until(test, seconds=3.0):
    end = time.monotonic() + seconds
    while not test():
        assert time.monotonic() < end, "took too long"
        QApplication.processEvents()
        time.sleep(0.02)


# pictures ------------------------------------------------------------------------
def test_a_menu_becomes_a_small_picture_in_its_place(profile):
    piece, = Canvas().pieces([item("Yeni Oyun")], profile)
    x, y, w, h = piece.box
    assert x * 1920 <= 200 and (x + w) * 1920 >= 500 and y * 1080 <= 300 and (y + h) * 1080 >= 340
    assert w < 0.35 and h < 0.15
    image = picture(piece)
    assert (image.width(), image.height()) == (round(w * 1920), round(h * 1080))
    assert image.pixelColor(0, 0).alpha() == 0                       # the game around it stays
    middle = image.pixelColor(round(200 - x * 1920) + 4, round(300 - y * 1080) + 2)
    assert middle.alpha() > 240 and abs(middle.red() - 90) < 12      # the English is covered


def test_the_soft_look_carries_the_clean_background(profile):
    patch = np.full((60, 320, 4), 255, np.uint8)
    patch[:, :, :3] = (10, 120, 30)
    piece, = Canvas().pieces([item("Yeni", patch=patch, patch_box=(190 / 1920, 290 / 1080, 320 / 1920, 60 / 1080))], profile)
    color = picture(piece).pixelColor(round(195 - piece.box[0] * 1920), round(295 - piece.box[1] * 1080))
    assert abs(color.green() - 120) < 12 and color.alpha() > 240


def test_far_texts_are_apart_and_near_ones_together(profile):
    assert len(Canvas().pieces([item("Bir"), item("İki", 1200, 800)], profile)) == 2
    assert len(Canvas().pieces([item("Bir"), item("İki", 200, 345)], profile)) == 1


def test_the_same_look_has_the_same_name(profile):
    canvas = Canvas()
    first, second = canvas.pieces([item("Bir")], profile)[0], canvas.pieces([item("Bir")], profile)[0]
    assert first.name == second.name
    assert canvas.pieces([item("Öbür")], profile)[0].name != first.name


def test_nothing_shown_is_no_picture(profile):
    assert Canvas().pieces([], profile) == []


# the place of the game in the window -----------------------------------------------
def test_black_bars_of_the_window_are_not_on_the_television():
    area = game_area(Rect(0, 23, 1920, 1032))        # measured: 63 black pixels left and right
    assert round(area[0] * 1920) == 63 and area[1] == 0
    assert on_game((63 / 1920, 0, (1920 - 126) / 1920, 1.0), area) == pytest.approx((0, 0, 1, 1), abs=0.002)
    assert game_area(Rect(0, 0, 1920, 1080)) == (0, 0, 1, 1)
    top = game_area(Rect(0, 0, 1000, 1000))
    assert top[0] == 0 and top[1] == pytest.approx(0.21875)


# sending ---------------------------------------------------------------------------
class Television:
    """What the app keeps, and what it is asked to show."""

    def __init__(self):
        self.bodies, self.kept, self.error, self.waits, self.all = [], set(), None, False, True

    def post(self, address, port, path, body, timeout=2.5):
        if self.error:
            raise self.error
        if path != "/screen":
            return {"ok": True, "name": "TCL", "opened": path == "/open"}
        self.bodies.append(body)
        self.kept |= {p["name"] for p in body["pieces"] if "data" in p}
        missing = [p["name"] for p in body["pieces"] if p["name"] not in self.kept]
        return {"ok": True, "missing": missing, "waiting": self.waits, "all": self.all}

    @property
    def shown(self):
        return [p["name"] for p in self.bodies[-1]["pieces"]] if self.bodies else None


@pytest.fixture
def tv(monkeypatch):
    made = Television()
    monkeypatch.setattr(tv_link, "post", made.post)
    monkeypatch.setattr(tv_control, "post", made.post)
    monkeypatch.setattr("altyazitr.tv_pictures.post", made.post)
    return made


def piece(name):
    return Piece(name, (0.1, 0.2, 0.3, 0.1), name.encode())


@pytest.fixture
def pictures(tv):
    told = []
    made = Pictures(told.append, paint=lambda names, look: [piece(n) for n in names])
    made.told, made.pause = told, 0.0
    made.use("192.168.1.20", 8765, "4321")
    yield made
    made.close()


def test_a_picture_is_sent_once_and_named_after_that(tv, pictures):
    pictures.show(["a"], {})
    until(lambda: tv.shown == ["a"])
    first = tv.bodies[0]["pieces"][0]
    assert base64.b64decode(first["data"]) == b"a" and first["box"] == [0.1, 0.2, 0.3, 0.1]
    assert tv.bodies[0]["code"] == "4321"
    pictures.show(["a", "b"], {})
    until(lambda: tv.shown == ["a", "b"])
    assert "data" not in tv.bodies[-1]["pieces"][0] and "data" in tv.bodies[-1]["pieces"][1]
    pictures.show([], {})
    until(lambda: tv.shown == [])


def test_what_stands_still_is_not_sent_again(tv, pictures):
    for _ in range(20):
        pictures.show(["a"], {})
        time.sleep(0.02)
    assert len(tv.bodies) == 1


def test_a_television_that_was_started_anew_gets_everything(tv, pictures):
    pictures.remind = 0.1
    pictures.show(["a"], {})
    until(lambda: tv.shown == ["a"])
    tv.kept.clear()
    time.sleep(0.15)
    pictures.show(["a"], {})
    until(lambda: tv.kept == {"a"})


def test_a_missing_television_is_told_once_and_tried_again(tv, pictures):
    tv.error = LinkError("Televizyona ulaşılamadı")
    for _ in range(5):
        pictures.show(["a"], {})
        time.sleep(0.03)
    assert pictures.told == ["Televizyona ulaşılamadı"]
    tv.error = None
    pictures.show(["a"], {})
    until(lambda: tv.shown == ["a"])


def test_a_television_that_waits_for_its_button_is_told(tv, pictures):
    tv.waits = True
    pictures.show(["a"], {})
    until(lambda: pictures.told)
    assert "BAŞLAT" in pictures.told[0]


# the control -------------------------------------------------------------------------
@pytest.fixture
def control(tmp_path, tv):
    settings = Settings.load(tmp_path / "settings.json")
    settings.data["tv"].update(address="192.168.1.20", code="4321", send=True)
    made = TvControl(settings, lambda texts: texts, lambda: None)
    made.settings_of_test = settings
    made.apply()
    yield made
    made.close()


def test_menus_go_as_pictures_and_the_talk_goes_its_own_way(tv, control):
    control.show_screen([item("Konuşma", talk=True)])
    time.sleep(0.2)
    assert not tv.shown
    control.show_screen([item("Yeni Oyun"), item("Konuşma", 400, 900, talk=True)])
    until(lambda: tv.shown)
    assert len(tv.shown) == 1


def test_the_button_of_the_television_spares_the_work(tv, pictures):
    """Switched off there, nothing is painted; switched on, everything comes at once."""
    painted, paint = [], pictures._paint
    pictures._paint = lambda names, look: painted.append(names) or paint(names, look)
    pictures.remind, tv.all = 0.2, False
    pictures.show(["a"], {})
    until(lambda: tv.bodies)
    for _ in range(5):
        pictures.show(["b"], {})
        time.sleep(0.02)
    assert len(painted) == 1 and len(tv.bodies) == 1
    tv.all = True
    until(lambda: pictures.show(["b"], {}) or tv.shown == ["b"])


def test_the_whole_screen_once_is_on_the_television_too(tv, control):
    control.show_screen([item("Yeni Oyun")])
    until(lambda: tv.shown)
    menu = tv.shown
    control.show_whole([item("Bütün ekran", 700, 500)])
    until(lambda: tv.shown and tv.shown != menu)
    control.show_whole(None)
    until(lambda: tv.shown == menu)


def test_the_place_is_taken_from_the_game_not_from_the_window(tv, control):
    control.follow(Rect(0, 23, 1920, 1032))
    control.show_screen([item("Yeni Oyun", 63, 300)])
    until(lambda: tv.shown)
    assert tv.bodies[-1]["pieces"][0]["box"][0] < 0.002
    bodies = []
    control._link._target = None
    control._link.show = lambda *what: bodies.append(what)
    control.show("Run!", "Koş!", (63 / 1920, 0.8, 0.5, 0.05))
    assert bodies[0][2][0] == pytest.approx(0, abs=0.002)


def test_connecting_opens_the_program_on_the_television(tv, control, monkeypatch):
    paths, told = [], []
    monkeypatch.setattr(tv_control, "post", lambda a, p, path, body, timeout=2.5: (
        paths.append(path), {"ok": True, "name": "TCL", "opened": path == "/open"})[1])
    control.told.connect(told.append)
    control.connect_now()
    until(lambda: told)
    assert paths[-1] == "/open" and "BAŞLAT" in told[-1] and "TCL" in told[-1]


def test_a_phone_that_only_reads_opens_nothing(tv, control, monkeypatch):
    told = []
    monkeypatch.setattr(tv_control, "post", lambda a, p, path, body, timeout=2.5: (
        {"ok": path != "/open", "name": "Telefon"}))
    control.told.connect(told.append)
    control.connect_now()
    until(lambda: told)
    assert told[-1] == "Telefon bağlandı"


def test_a_closed_program_on_the_television_is_explained(tv, control, monkeypatch):
    told = []

    def post(*args, **kw):
        raise LinkError("Televizyona ulaşılamadı")
    monkeypatch.setattr(tv_control, "post", post)
    control.told.connect(told.append)
    control.connect_now()
    until(lambda: told)
    assert "Televizyona ulaşılamadı" in told[-1] and "Efelingo'yu aç" in told[-1]
