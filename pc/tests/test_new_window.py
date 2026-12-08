"""The window: games, languages, place, notebook, translator and the status row."""
import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QFontMetrics, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QLineEdit, QPlainTextEdit, QScrollArea

from altyazitr import sketch
from altyazitr.place_editor import PlaceEditor
from altyazitr.settings import PRESET_REGIONS, Settings
from altyazitr.saves import Saves
from altyazitr.settings_window import SettingsWindow
from altyazitr.talks import History, Notebook
from altyazitr.window_finder import Rect

JEDI, HOBBIT = "Star Wars Jedi: Survivor", "LEGO The Hobbit"


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


@pytest.fixture
def window(app, tmp_path):
    win = SettingsWindow(Settings.load(tmp_path / "settings.json"),
                         Notebook(tmp_path / "defter.json"), History(),
                         Saves(tmp_path / "kayitlar.json"))
    win.show_packs({JEDI: "357 hazır yazı", HOBBIT: "119 hazır yazı"})
    yield win
    win.close()


def click_choice(choice, value):
    choice.button(value).click()


def rows(widget):
    return [widget.item(i).text() for i in range(widget.count())]


# games ------------------------------------------------------------------------
def test_every_game_is_in_one_list(window):
    texts = " | ".join(rows(window.games.list))
    assert JEDI in texts and HOBBIT in texts and "Her oyun" in texts and "357" in texts
    assert len(rows(window.games.list)) == 3


def test_choosing_a_game_opens_it(window):
    seen = []
    window.engine_changed.connect(lambda: seen.append(window.settings.profile["game"]))
    window.games.choose(JEDI)
    assert window.settings.profile["game"] == JEDI
    assert seen == [JEDI]


def test_the_open_game_is_marked(window):
    window.games.choose(JEDI)
    assert window.games.list.currentItem().data(Qt.UserRole) == JEDI
    assert "açık" in window.games.list.currentItem().text()


def test_each_game_keeps_its_own_values(window):
    window.games.choose(JEDI)
    window.subtitle.scale.setValue(130)
    window.games.choose(HOBBIT)
    window.subtitle.scale.setValue(90)
    window.games.choose(JEDI)
    assert window.subtitle.scale.value() == 130


def test_text_file_needs_a_game(window):
    assert not window.games.file.isEnabled()
    window.games.choose(JEDI)
    assert window.games.file.isEnabled()


def test_game_of_the_player_can_be_added_and_removed(window):
    window.games.add_game("Ghost of Tsushima")
    assert window.settings.profile["game"] == "Ghost of Tsushima"
    assert any("Ghost" in t for t in rows(window.games.list))
    window.games.remove_game("Ghost of Tsushima")
    assert not any("Ghost" in t for t in rows(window.games.list))
    assert window.settings.profile["game"] == "Her oyun"


def test_general_game_cannot_be_removed(window):
    window.games.choose("Her oyun")
    assert not window.games.remove.isEnabled()


def test_pack_progress_is_shown(window):
    window.show_pack_progress(30, 70)
    assert "30" in window.games.state.text() and "70" in window.games.state.text()
    window.show_pack_end(5, "Gemini şu an cevap vermiyor")
    assert "5" in window.games.state.text() and "Gemini" in window.games.state.text()


# languages --------------------------------------------------------------------
def test_languages_can_be_chosen(window):
    assert window.subtitle.language.value() == "both"
    seen = []
    window.look_changed.connect(lambda: seen.append(1))
    for value in ("tr", "english_first", "both"):
        click_choice(window.subtitle.language, value)
        assert window.settings.profile["language"] == value
    assert len(seen) == 3


def test_waiting_time_is_only_for_english_first(window):
    assert not window.subtitle.first_wait.isEnabled()
    click_choice(window.subtitle.language, "english_first")
    assert window.subtitle.first_wait.isEnabled()
    window.subtitle.first_wait.setValue(3.5)
    assert window.settings.profile["first_wait"] == 3.5


def test_menus_have_their_own_choice(window):
    click_choice(window.subtitle.menus, "en")
    assert window.settings.profile["menus"] == "en"


def test_every_look_option_changes_the_profile(window):
    page = window.subtitle
    page.opacity.setValue(35)
    page.font_size.setValue(44)
    page.background.setCurrentIndex(page.background.findData("lacivert"))
    page.outline.setChecked(False)
    click_choice(page.style_choice, "box")
    page.scale.setValue(120)
    profile = window.settings.profile
    assert (profile["opacity"], profile["font_size"], profile["background"], profile["outline"],
            profile["style"], profile["scale"]) == (0.35, 44, "lacivert", False, "box", 1.2)


def test_change_is_kept_on_disk(window):
    click_choice(window.subtitle.language, "tr")
    window.save_now()
    assert Settings.load(window.settings.path).profile["language"] == "tr"


def test_preview_can_be_drawn_in_every_choice(window):
    window.resize(900, 640)
    for language in ("both", "tr", "english_first"):
        for place in ("up", "down", "own"):
            for style in ("soft", "box", "paper"):
                for mode in ("full", "above", "cover"):
                    window.settings.profile.update(language=language, place=place, style=style,
                                                   mode=mode)
                    assert not window.left.preview.grab().isNull()


def test_turning_the_wheel_over_a_field_does_not_change_it(window):
    window.resize(900, 640)
    page = window.subtitle
    before = dict(window.settings.profile)
    for field in (page.scale, page.opacity, page.font_size, page.name_color, page.font_family):
        wheel = QWheelEvent(QPointF(5, 5), QPointF(5, 5), QPoint(0, 0), QPoint(0, -240), Qt.NoButton,
                            Qt.NoModifier, Qt.NoScrollPhase, False)
        QApplication.sendEvent(field, wheel)
    assert window.settings.profile == before


# place --------------------------------------------------------------------------
def test_place_can_be_chosen(window):
    click_choice(window.place.place_choice, "down")
    assert window.settings.profile["place"] == "down"


def test_drag_button_asks_for_the_editor(window):
    seen = []
    window.place_requested.connect(lambda: seen.append(1))
    window.place.drag.click()
    assert seen == [1]


def test_dragged_place_is_kept_and_chosen(window):
    window.set_own_place(0.4, 0.2)
    assert window.settings.profile["own_place"] == [0.4, 0.2]
    assert window.place.place_choice.value() == "own"


def test_preset_area_is_applied_and_not_shared(window):
    window.place.preset.setCurrentText("Alt sol")
    window.place.use_preset.click()
    assert window.settings.profile["region"] == PRESET_REGIONS["Alt sol"]
    window.settings.profile["region"][0] = 0.4
    assert PRESET_REGIONS["Alt sol"][0] == 0.02


def test_whole_picture_is_read_again(window):
    window.place.use_preset.click()
    window.place.whole.click()
    assert window.settings.profile["region"] == [0.0, 0.0, 1.0, 1.0]


def test_reading_mode_gap_and_position(window):
    window.place.mode.setCurrentIndex(window.place.mode.findData("cover"))
    window.place.gap.setValue(25)
    window.settings.profile["offset"] = [0.2, 0.1]
    window.place.reset_offset.click()
    profile = window.settings.profile
    assert (profile["mode"], profile["gap"], profile["offset"]) == ("cover", 25, [0.0, 0.0])


@pytest.fixture
def editor(app):
    made = PlaceEditor(Rect(0, 0, 1600, 900), [0.5, 0.06], hide_from_capture=False)
    made.show()
    yield made
    made.close()


def drag(widget, dx, dy):
    start = QPoint(10, 10)
    QTest.mousePress(widget, Qt.LeftButton, pos=start)
    QTest.mouseMove(widget, start + QPoint(dx, dy))
    QTest.mouseRelease(widget, Qt.LeftButton, pos=start + QPoint(dx, dy))


def test_editor_starts_at_the_saved_place(editor):
    box = editor.geometry()
    ratio = editor.ratio()
    assert abs(box.center().x() * ratio - 800) < 4 and abs(box.top() * ratio - 54) < 4


def test_dropping_tells_the_upper_edge_in_the_upper_half(editor):
    seen = []
    editor.placed.connect(lambda x, y: seen.append((x, y)))
    drag(editor, 40, 60)
    x, y = seen[-1]
    assert x > 0.51 and 0.1 < y < 0.2


def test_dropping_tells_the_lower_edge_in_the_lower_half(editor):
    seen = []
    editor.placed.connect(lambda x, y: seen.append((x, y)))
    drag(editor, 0, round(500 / editor.ratio()))
    bottom = (editor.geometry().bottom() + 1) * editor.ratio() / 900
    assert seen[-1][1] == pytest.approx(bottom, abs=0.01)


def test_text_cannot_leave_the_game(editor):
    drag(editor, -4000, -4000)
    assert editor.geometry().left() >= 0 and editor.geometry().top() >= 0


def test_enter_ends_the_editing(editor):
    QTest.keyClick(editor, Qt.Key_Return)
    assert not editor.isVisible()


# notebook -------------------------------------------------------------------------
def test_talks_appear_newest_first_and_can_be_saved(window):
    window.history.add("1", "Hello there.", "Selam.")
    window.history.add("2", "Nice try.", "İyi denemeydi.")
    window.notebook.reload()
    assert "Nice try." in rows(window.notebook.talks)[0]
    window.notebook.talks.setCurrentRow(0)
    window.notebook.keep.click()
    assert [n.english for n in window.book.all()] == ["Nice try."]
    assert "İyi denemeydi." in rows(window.notebook.notes)[0]


def test_saved_sentence_can_be_removed(window):
    window.book.add("Nice try.", "İyi denemeydi.", JEDI)
    window.notebook.reload()
    window.notebook.notes.setCurrentRow(0)
    window.notebook.remove.click()
    assert window.book.all() == [] and rows(window.notebook.notes) == []


def test_buttons_without_a_choice_do_nothing(window):
    window.notebook.reload()
    window.notebook.keep.click()
    window.notebook.remove.click()
    assert window.book.all() == []


def test_unchanged_lists_keep_the_chosen_row(window):
    for i, text in enumerate(("Hello there.", "Nice try.", "Let us go.")):
        window.history.add(str(i), text, "x")
    window.notebook.reload()
    window.notebook.talks.setCurrentRow(2)
    window.notebook.reload()
    assert window.notebook.talks.currentRow() == 2


# translator -----------------------------------------------------------------------
def test_names_are_read_line_by_line(window):
    window.translation.names.setPlainText("Jin Sakai\n\n  Yuna \n")
    assert window.settings.profile["names"] == ["Jin Sakai", "Yuna"]


def test_hidden_names_belong_to_every_game(window):
    window.translation.private.setPlainText("Ahmet Can\n\n kartal34 ")
    window.games.choose(JEDI)
    assert window.settings.data["private"] == ["Ahmet Can", "kartal34"]
    assert "kartal34" in window.translation.private.toPlainText()


def test_key_is_never_shown_as_text(window):
    window.settings.data["gemini_key"] = "gizli-anahtar"
    window.reload()
    texts = [w.text() for w in window.findChildren(QLabel)]
    texts += [w.text() for w in window.findChildren(QLineEdit)]
    texts += [w.toPlainText() for w in window.findChildren(QPlainTextEdit)]
    assert not any("gizli-anahtar" in t for t in texts)


def test_reading_from_pictures_can_be_turned_off(window):
    seen = []
    window.engine_changed.connect(lambda: seen.append(1))
    assert window.translation.pictures.isChecked()
    window.translation.pictures.click()
    assert window.settings.data["read_pictures"] is False
    QTest.qWait(1300)
    assert seen


def test_picture_option_is_grey_without_gemini(window):
    click_choice(window.translation.engine, "offline")
    assert window.settings.data["engine"] == "offline"
    assert not window.translation.pictures.isEnabled()
    click_choice(window.translation.engine, "gemini")
    assert window.translation.pictures.isEnabled()


def test_saved_choice_is_shown(app, tmp_path):
    settings = Settings.load(tmp_path / "settings.json")
    settings.data["read_pictures"], settings.data["engine"] = False, "local"
    win = SettingsWindow(settings, Notebook(tmp_path / "d.json"), History(),
                         Saves(tmp_path / "k.json"))
    assert not win.translation.pictures.isChecked()
    assert win.translation.engine.value() == "local"
    win.close()


# status row -----------------------------------------------------------------------
def test_status_row_names_game_engine_and_what_is_left(window):
    window.show_status(JEDI, "Gemini", 320, "Çalışıyor")
    text = window.status_text()
    assert JEDI in text and "Gemini" in text and "320" in text and "Çalışıyor" in text


def test_status_row_tells_when_the_day_is_used_up(window):
    window.show_status(JEDI, "Qwen", 0, "Çalışıyor")
    assert "bitti" in window.status_text() and "Qwen" in window.status_text()


def test_status_row_without_gemini_has_no_count(window):
    window.show_status("Her oyun", "Qwen", None, "Çalışıyor")
    assert "Gemini" not in window.status_text()


# the notebook -----------------------------------------------------------------------
TITLES = ["Oyunlar", "Altyazı", "Yer", "Dublaj", "Defter", "Öğren", "Çeviri", "TV", "Kayıt", "Kontrol"]


def see(window):
    window.setAttribute(Qt.WA_DontShowOnScreen)
    window.show()
    QApplication.processEvents()


def test_the_window_is_the_notebook_itself(window):
    assert window.windowFlags() & Qt.FramelessWindowHint
    assert window.testAttribute(Qt.WA_TranslucentBackground)
    see(window)
    picture = window.grab().toImage()
    assert picture.pixelColor(2, 2).alpha() == 0
    assert picture.pixelColor(picture.width() // 2, picture.height() // 2).alpha() == 255


def test_every_page_has_a_divider(window):
    assert [t.text() for t in window.tabs] == TITLES
    for number, tab in enumerate(window.tabs):
        tab.click()
        assert window.page() == number and tab.isChecked()
        assert sum(t.isChecked() for t in window.tabs) == 1


def test_parts_stay_inside_the_notebook(window):
    see(window)
    for size in ((1240, 780), (1170, 680)):
        window.resize(*size)
        QApplication.processEvents()
        for part in (window.left, window.right, *window.tabs):
            assert window.rect().contains(part.geometry()), (size, part.geometry())
        assert not window.left.geometry().intersects(window.right.geometry())


def test_the_page_is_turned_over(window):
    see(window)
    window.tabs[0].click()
    QTest.qWait(500)
    window.tabs[2].click()
    assert window.turn.running and window.page() == 2
    QTest.qWait(600)
    assert not window.turn.running and not window.turn.isVisible()


def test_a_hidden_window_turns_no_pages(window):
    window.tabs[1].click()
    assert not window.turn.running


def test_it_can_be_put_away_and_closed(window):
    see(window)
    window.close_knob.click()
    assert not window.isVisible()


def test_it_is_moved_at_the_paper_and_resized_at_the_cover(window, monkeypatch):
    see(window)
    seen = []
    monkeypatch.setattr(window, "move_by_hand", lambda: seen.append("move"))
    monkeypatch.setattr(window, "resize_by_hand", lambda edges: seen.append(edges))
    QTest.mousePress(window, Qt.LeftButton, pos=QPoint(60, 60))
    QTest.mousePress(window, Qt.LeftButton, pos=QPoint(22, window.height() // 2))
    QTest.mousePress(window, Qt.LeftButton,
                     pos=QPoint(round(window.plan.cover.right()) - 2, window.height() - 22))
    assert seen == ["move", Qt.LeftEdge, Qt.RightEdge | Qt.BottomEdge]


# the left page --------------------------------------------------------------------------
def test_the_newest_talk_is_written_by_hand(window):
    see(window)
    live = window.left.live
    window.show_talk("CAL - Nice try.", "CAL: İyi denemeydi.")
    assert (live.english, live.turkish) == ("CAL - Nice try.", "CAL: İyi denemeydi.")
    assert live.written < 1
    QTest.qWait(1600)
    assert live.written == 1


def test_the_same_talk_is_not_written_again(window):
    see(window)
    window.show_talk("Nice try.", "İyi denemeydi.")
    QTest.qWait(1600)
    window.show_talk("Nice try.", "İyi denemeydi.")
    assert window.left.live.written == 1


def test_the_page_can_be_drawn_with_every_kind_of_talk(window):
    see(window)
    empty = window.left.live.grab().toImage()
    for english, turkish in (("Hi.", "Selam."), ("word " * 60, "kelime " * 60)):
        window.show_talk(english, turkish)
        QTest.qWait(60)
        assert window.left.live.grab().toImage() != empty


# nothing is cut off -----------------------------------------------------------------
@pytest.mark.parametrize("size", [(1240, 780), (1170, 680)])
def test_no_page_is_wider_than_the_paper(window, size):
    see(window)
    window.resize(*size)
    for number in range(len(window.tabs)):
        window.open_page(number)
        QApplication.processEvents()
        for area in window.right.findChildren(QScrollArea):
            if area.isVisible():
                assert area.widget().minimumSizeHint().width() <= area.viewport().width(), number


def test_notes_take_no_more_room_than_their_text(window):
    see(window)
    window.open_page(1)
    QApplication.processEvents()
    label = window.subtitle.language_note
    assert label.height() <= label.heightForWidth(label.width()) + 6


def test_names_on_the_dividers_fit(window):
    see(window)
    for tab in window.tabs:
        assert tab.text_room() >= QFontMetrics(sketch.hand(13, True)).horizontalAdvance(tab.text())


def test_the_left_page_has_room_for_everything(window):
    see(window)
    for size in ((1240, 780), (1170, 680)):
        window.resize(*size)
        QApplication.processEvents()
        page = window.left
        assert page.preview.geometry().bottom() <= page.live.geometry().top(), size
        assert page.live.geometry().bottom() <= page.note.geometry().top(), size
        assert page.note.geometry().bottom() <= page.height(), size


def test_notebook_paper_can_be_chosen_for_the_game(window):
    click_choice(window.subtitle.style_choice, "paper")
    assert window.settings.profile["style"] == "paper"
