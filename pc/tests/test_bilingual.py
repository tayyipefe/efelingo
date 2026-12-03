"""Both languages at once: the English stays and the Turkish is written beside it."""
import numpy as np
import pytest
from PySide6.QtCore import QRect
from PySide6.QtWidgets import QApplication

from altyazitr.beside import scene_around
from altyazitr.full_overlay import FullOverlay, Item
from altyazitr.settings import complete_profile
from altyazitr.window_finder import Rect

W, H = 1920, 1080


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


@pytest.fixture
def make(app):
    made = []

    def build(**changes):
        box = FullOverlay(complete_profile({"game": "x", "mode": "full", **changes}), False)
        box.follow(Rect(0, 0, W, H))
        made.append(box)
        return box
    yield build
    for box in made:
        box.close()


def talk(text="CAL: Yardıma ihtiyacım var!", x=560, y=900, w=800, h=40, line=36, age=1.0,
         beside=True, picture=None):
    picture = np.full((H, W, 3), (60, 90, 40), np.uint8) if picture is None else picture
    scene, where = scene_around(picture, (x, y, w, h), line)
    size = (W, H, W, H)
    return Item(text, (x / W, y / H, w / W, h / H), (40, 90, 60), line / H, False, age=age,
                beside=beside, scene=scene, scene_box=tuple(v / s for v, s in zip(where, size)))


def english(item):
    x, y, w, h = item.box
    return QRect(round(x * W), round(y * H), round(w * W), round(h * H))


def test_turkish_stands_just_above_the_english(make):
    one = talk()
    placed = make().place([one])[0]
    assert placed.rect.bottom() < english(one).top()
    assert english(one).top() - placed.rect.bottom() < 40
    assert abs(placed.rect.center().x() - english(one).center().x()) < 4


def test_turkish_below_when_the_player_wants_it(make):
    one = talk()
    placed = make(place="down").place([one])[0]
    assert placed.rect.top() > english(one).bottom()


def test_other_side_when_there_is_no_room(make):
    low = talk(y=1030)
    assert make(place="down").place([low])[0].rect.bottom() < english(low).top()


def test_long_turkish_gets_more_lines_and_stays_on_the_picture(make):
    placed = make().place([talk("Uzun bir cümle " * 12)])[0]
    assert len(placed.lines) >= 2
    assert QRect(0, 0, W, H).contains(placed.rect)


def test_two_lines_are_about_as_long_as_each_other(make):
    text = "SENATÖR: Gece bu saatte buraya gelerek büyük bir hata yaptın, genç dostum."
    lines = make().place([talk(text, x=500, w=920, h=80)])[0].lines
    assert len(lines) == 2
    assert min(map(len, lines)) > 0.6 * max(map(len, lines))
    assert " ".join(lines) == text


def test_one_line_stays_one_line(make):
    assert make().place([talk()])[0].lines == ["CAL: Yardıma ihtiyacım var!"]


def test_two_talks_never_cover_each_others_english(make):
    upper, lower = talk(y=840, text="BODE: Önde git Cal."), talk(y=920, age=2.0)
    placed = make().place([upper, lower])
    for one in placed:
        for item in (upper, lower):
            assert not one.rect.intersects(english(item))
    assert len(placed) == 2


def test_side_stays_the_same_while_the_text_stays(make):
    overlay = make()
    upper, lower = talk(y=840, text="BODE: Önde git Cal."), talk(y=920, age=2.0)
    first = [p.rect for p in overlay.place([upper, lower]) if p.item is lower][0]
    later = [p.rect for p in overlay.place([lower]) if p.item is lower][0]
    assert first == later


def test_own_place_at_the_top_holds_its_upper_edge(make):
    overlay = make(place="own", own_place=[0.5, 0.06])
    short, long = overlay.place([talk()])[0], overlay.place([talk("Uzun bir cümle " * 12)])[0]
    assert short.rect.top() == long.rect.top() == round(0.06 * H)
    assert abs(short.rect.center().x() - W / 2) < 4


def test_own_place_at_the_bottom_holds_its_lower_edge(make):
    overlay = make(place="own", own_place=[0.5, 0.8])
    short, long = overlay.place([talk()])[0], overlay.place([talk("Uzun bir cümle " * 12)])[0]
    assert abs(short.rect.bottom() - long.rect.bottom()) <= 1
    assert abs(short.rect.bottom() - 0.8 * H) <= 2


def test_two_talks_at_the_own_place_show_only_the_newer(make):
    placed = make(place="own").place([talk(age=1.0), talk("Yenisi", y=800, age=2.0)])
    assert [p.item.text for p in placed] == ["Yenisi"]


def test_letters_follow_the_chosen_size(make):
    small, large = make(scale=0.8), make(scale=1.3)
    assert small.place([talk()])[0].font.pixelSize() < large.place([talk()])[0].font.pixelSize()


def test_chosen_size_also_counts_when_english_is_wiped(make):
    picture = np.full((H, W, 3), 50, np.uint8)
    from altyazitr.soft_patch import soft_patch
    patch, where = soft_patch(picture, (560, 900, 800, 40), 36)
    over = Item("Yardım et!", (560 / W, 900 / H, 800 / W, 40 / H), (50, 50, 50), 36 / H, False,
                patch=patch, patch_box=tuple(v / s for v, s in zip(where, (W, H, W, H))))
    assert (make(scale=0.8).place([over])[0].font.pixelSize()
            < make(scale=1.1).place([over])[0].font.pixelSize())


def test_english_itself_is_not_painted_over(make):
    overlay, one = make(), talk()
    overlay.show_items([one])
    image, box = overlay.grab().toImage(), english(one)
    for x in range(box.left(), box.right(), 40):
        for y in range(box.top() + 2, box.bottom() - 2, 8):
            assert image.pixelColor(x, y).alpha() == 0


def test_background_behind_the_turkish_is_the_blurred_game(make):
    overlay, one = make(), talk()
    overlay.show_items([one])
    image, rect = overlay.grab().toImage(), overlay.place([one])[0].rect
    color = image.pixelColor(rect.left() + 2, rect.center().y())
    assert color.alpha() > 120
    assert color.green() > color.red() and color.green() > color.blue()


def test_filled_box_style_works_beside_too(make):
    overlay, one = make(style="box", opacity=1.0), talk()
    overlay.show_items([one])
    rect = overlay.place([one])[0].rect
    assert overlay.grab().toImage().pixelColor(rect.left() + 12, rect.center().y()).alpha() > 200
    assert rect.bottom() < english(one).top()


def test_menu_text_without_room_covers_the_english_as_before(make):
    from altyazitr.soft_patch import soft_patch
    picture = np.full((H, W, 3), 50, np.uint8)
    rows = []
    for i in range(6):
        box = (200, 300 + 42 * i, 300, 36)
        patch, where = soft_patch(picture, box, 32)
        one = talk(f"Yazı {i}", *box, line=32)
        rows.append(Item(one.text, one.box, one.background, one.line_height, False, age=i,
                         beside=True, scene=one.scene, scene_box=one.scene_box, patch=patch,
                         patch_box=tuple(v / s for v, s in zip(where, (W, H, W, H)))))
    placed = make().place(rows)
    assert len(placed) == 6
    middle = next(p for p in placed if p.item is rows[3])
    assert middle.rect.intersects(english(rows[3])) and not middle.beside


# the blurred scene ------------------------------------------------------------
def test_scene_is_small_and_covers_the_room_around_the_text():
    picture = np.full((H, W, 3), 90, np.uint8)
    scene, (x, y, w, h) = scene_around(picture, (560, 900, 800, 40), 36)
    assert scene.shape[0] * scene.shape[1] < 40000
    assert y < 900 - 3 * 36 and y + h > 940 + 3 * 36 and x < 500 and x + w > 1420


def test_scene_at_the_picture_edge_stays_inside():
    scene, (x, y, w, h) = scene_around(np.zeros((H, W, 3), np.uint8), (0, 1050, 300, 28), 26)
    assert x == 0 and y + h == H and scene.size


def test_next_text_at_the_same_place_stands_on_the_same_side(make):
    overlay = make()
    old, new = talk(age=1.0), talk("CAL: Güzel.", x=600, w=700, age=2.0)
    above = overlay.place([old])[0].rect.bottom()
    placed = overlay.place([old, new])
    assert [p.item for p in placed] == [new] and placed[0].rect.bottom() == above


# notebook paper -----------------------------------------------------------------------
def paper_pixels(overlay, rect):
    picture = overlay.grab().toImage()
    spots = [picture.pixelColor(x, y) for x in range(rect.left() + 14, rect.right() - 14, 3)
             for y in range(rect.top() + 6, rect.bottom() - 6, 3)]
    light = [c for c in spots if c.lightness() > 225 and c.alpha() == 255]
    ink = [c for c in spots if c.blue() > c.red() + 40 and c.alpha() == 255]
    return len(light) / len(spots), len(ink)


def test_notebook_paper_beside_the_english(make):
    overlay, one = make(style="paper"), talk()
    overlay.show_items([one])
    placed = overlay.place([one])[0]
    light, ink = paper_pixels(overlay, placed.rect)
    assert light > 0.4 and ink > 20
    assert placed.rect.bottom() < english(one).top()


def test_notebook_paper_over_the_english(make):
    overlay, one = make(style="paper", language="tr"), talk()
    one = Item(one.text, one.box, one.background, one.line_height, False)
    overlay.show_items([one])
    rect = overlay.place([one])[0].rect
    light, ink = paper_pixels(overlay, rect)
    assert light > 0.3 and ink > 20 and rect.contains(english(one).center())


def test_paper_is_written_on_by_hand_unless_the_player_chose_letters(make):
    from altyazitr import sketch
    plain, chosen = make(style="paper"), make(style="paper", font_family="Arial")
    assert plain.place([talk()])[0].font.family() == sketch.hand(10).family()
    assert chosen.place([talk()])[0].font.family() == "Arial"
    assert make(style="soft").place([talk()])[0].font.family() == "Segoe UI"


def test_the_name_on_paper_is_red(make):
    overlay, one = make(style="paper"), talk("CAL: Yardıma ihtiyacım var!")
    overlay.show_items([one])
    rect = overlay.place([one])[0].rect
    picture = overlay.grab().toImage()
    red = sum(1 for x in range(rect.left(), rect.right(), 2) for y in range(rect.top(), rect.bottom(), 2)
              if picture.pixelColor(x, y).red() > picture.pixelColor(x, y).blue() + 80)
    assert red > 15
