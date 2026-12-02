"""Following a text by the way it looks, so boxes stay steady even when OCR misreads."""
import cv2
import numpy as np
import pytest

from altyazitr.captions import Answer, CaptionTracker as PictureTracker
from altyazitr.screen_text import Block, looks_like_text
from altyazitr.text_looks import find_look, take_look

BOX = (100, 180, 430, 44)
LINE = "Find the hidden map now"


def scene(seed=3, top=150):
    rng = np.random.default_rng(seed)
    small = rng.integers(0, top, (14, 40, 3), dtype=np.uint8)
    return cv2.resize(small, (1200, 420), interpolation=cv2.INTER_CUBIC)


def write(picture, text=LINE, at=(104, 212), color=(255, 255, 255)):
    cv2.putText(picture, text, at, cv2.FONT_HERSHEY_DUPLEX, 1, color, 2, cv2.LINE_AA)
    return picture


def test_same_text_is_recognised_over_another_background():
    look = take_look(write(scene(1)), BOX)
    assert find_look(look, write(scene(2)), BOX) is not None


def test_faded_text_is_still_recognised():
    look = take_look(write(scene(1)), BOX)
    faint = cv2.addWeighted(write(scene(2)), 0.4, scene(2), 0.6, 0)
    assert find_look(look, faint, BOX) is not None


def test_dark_text_on_a_light_page_is_recognised():
    page = np.full((420, 1200, 3), 225, np.uint8)
    look = take_look(write(page.copy(), color=(30, 30, 30)), BOX)
    assert find_look(look, write(page.copy(), color=(30, 30, 30)), BOX) is not None
    assert find_look(look, page, BOX) is None


def test_vanished_text_is_not_recognised():
    look = take_look(write(scene(1)), BOX)
    assert find_look(look, scene(1), BOX) is None
    assert find_look(look, scene(2), BOX) is None


def test_another_text_at_the_same_place_is_not_recognised():
    look = take_look(write(scene(1)), BOX)
    assert find_look(look, write(scene(1), "Open the rusty old door"), BOX) is None


def test_moved_text_gives_its_new_place():
    look = take_look(write(scene(1)), BOX)
    box = find_look(look, write(scene(1), at=(109, 208)), BOX)
    assert abs(box[0] - 105) <= 1 and abs(box[1] - 176) <= 1


def test_text_at_the_picture_edge_does_not_crash():
    picture = write(scene(1), at=(2, 22))
    look = take_look(picture, (-3, -4, 400, 40))
    assert find_look(look, picture, (-3, -4, 400, 40)) is not None


def block(text=LINE, box=BOX, sure=True):
    return Block(text, box, line_height=30, sure=sure)


def ready(tracker, picture, blocks=None, times=2):
    for _ in range(times):
        tracker.feed(picture, [block()] if blocks is None else blocks)
    return tracker.to_ask(now=0.0, online=True)


def answer(place, text="Gizli haritayı bul", offline=False, at=0.0):
    place.answer = Answer(text, offline, at)


def test_clear_text_is_asked_after_two_readings():
    tracker, picture = PictureTracker(), write(scene())
    assert ready(tracker, picture, times=1) == []
    assert [p.block.text for p in ready(tracker, picture, times=1)] == [LINE]


def test_unclear_text_waits_for_one_more_reading():
    tracker, picture = PictureTracker(), write(scene())
    unclear = [block("Fmd h1ddem", sure=False)]
    assert ready(tracker, picture, unclear, times=3) == []
    assert len(ready(tracker, picture, unclear, times=1)) == 1


def test_still_picture_counts_as_the_same_reading():
    tracker, picture = PictureTracker(), write(scene())
    tracker.feed(picture, [block()])
    tracker.feed(picture, None)
    assert len(tracker.to_ask(0.0, True)) == 1


def test_a_place_is_asked_only_once():
    tracker, picture = PictureTracker(), write(scene())
    for place in ready(tracker, picture):
        place.asked = True
    assert ready(tracker, picture) == []


def test_translation_stays_while_ocr_misses_the_text():
    tracker, picture = PictureTracker(), write(scene())
    answer(ready(tracker, picture)[0])
    for seed in range(6):
        tracker.feed(write(scene(seed)), [])
    assert [p.answer.text for p in tracker.shown()] == ["Gizli haritayı bul"]


def test_misread_text_is_not_asked_again():
    tracker, picture = PictureTracker(), write(scene())
    answer(ready(tracker, picture)[0])
    assert ready(tracker, picture, [block("Fiml !he hiclclen rnap n")]) == []


def test_translation_goes_when_the_text_goes():
    tracker, picture = PictureTracker(), write(scene())
    answer(ready(tracker, picture)[0])
    tracker.shown(0.0)
    for now in (9.0, 9.2, 9.4, 9.6):
        tracker.feed(scene(), [], now)
    assert tracker.shown(9.6) == []


def test_new_text_at_the_place_replaces_the_old_one():
    tracker, picture = PictureTracker(), write(scene())
    answer(ready(tracker, picture)[0])
    tracker.shown(0.0)
    other = write(scene(), "Open the rusty old door")
    tracker.feed(other, [block("Open the rusty old door")], 9.0)
    assert tracker.shown(9.0) == []
    tracker.feed(other, [block("Open the rusty old door")], 9.2)
    assert [p.block.text for p in tracker.to_ask(0.0, True)] == ["Open the rusty old door"]


def test_line_that_goes_on_is_asked_again_and_the_old_answer_stays_until_then():
    tracker, picture = PictureTracker(), write(scene())
    answer(ready(tracker, picture)[0])
    longer, box = LINE + " and run", (100, 180, 580, 44)
    grown = write(scene(), longer)
    for _ in range(2):
        tracker.feed(grown, [block(longer, box)])
    assert [p.answer.text for p in tracker.shown()] == ["Gizli haritayı bul"]
    asked = tracker.to_ask(0.0, True)
    assert [p.block.text for p in asked] == [longer]
    answer(asked[0], "Gizli haritayı bul ve koş")
    tracker.feed(grown, [block(longer, box)])
    assert [p.answer.text for p in tracker.shown()] == ["Gizli haritayı bul ve koş"]


def test_text_still_being_typed_is_not_asked():
    tracker = PictureTracker()
    for n in range(6, len(LINE), 3):
        part = LINE[:n]
        tracker.feed(write(scene(), part), [block(part, (100, 180, 19 * n, 44))])
        assert tracker.to_ask(0.0, True) == []


def test_changed_number_is_a_new_text():
    tracker, picture = PictureTracker(), write(scene(), "Level 12 reached")
    answer(ready(tracker, picture, [block("Level 12 reached")])[0], "Seviye 12")
    other = write(scene(), "Level 13 reached")
    for _ in range(4):
        tracker.feed(other, [block("Level 13 reached")])
    assert [p.block.text for p in tracker.to_ask(0.0, True)] == ["Level 13 reached"]


def test_text_that_comes_back_keeps_its_answer():
    tracker, picture = PictureTracker(), write(scene())
    answer(ready(tracker, picture)[0])
    for _ in range(4):
        tracker.feed(scene(), [])
    tracker.feed(write(scene(5)), [block("Fnd tbe hidcien map nuw")])
    tracker.feed(write(scene(5)), [block("Fnd tbe hidcien map nuw")])
    assert tracker.to_ask(0.0, True) == []
    assert [p.answer.text for p in tracker.shown()] == ["Gizli haritayı bul"]


def test_rough_answer_is_asked_again_later_when_online():
    tracker, picture = PictureTracker(), write(scene())
    answer(ready(tracker, picture)[0], offline=True, at=0.0)
    assert tracker.to_ask(now=2.0, online=True) == []
    assert tracker.to_ask(now=9.0, online=False) == []
    assert len(tracker.to_ask(now=9.0, online=True)) == 1


def test_unclear_text_is_not_asked_while_offline():
    tracker, picture = PictureTracker(), write(scene())
    ready(tracker, picture, [block("Fmd h1ddem", sure=False)], times=4)
    assert tracker.to_ask(0.0, online=False) == []


def test_failed_place_waits_before_the_next_try():
    tracker, picture = PictureTracker(), write(scene())
    place = ready(tracker, picture)[0]
    place.asked, place.not_before = False, 5.0
    assert tracker.to_ask(now=1.0, online=True) == []
    assert len(tracker.to_ask(now=6.0, online=True)) == 1


def test_place_without_readable_text_shows_nothing_and_is_not_asked_again():
    tracker, picture = PictureTracker(), write(scene())
    answer(ready(tracker, picture)[0], "")
    assert tracker.shown() == []
    assert ready(tracker, picture) == []


@pytest.mark.parametrize("text", ["SeLecC", "Press any button", "Elnonö: Strange, Forz Orcs Co come",
                                  "S koi p", "Back"])
def test_possible_text_is_looked_at(text):
    assert looks_like_text(text, [])


@pytest.mark.parametrize("text", ["100", "12 / 30", "x3", "R2", "+250 XP", "0K", "- -", "Seçenekler",
                                  "Uzaktan Oynama bağlandı.", "Gandalf"])
def test_numbers_turkish_and_names_are_not_looked_at(text):
    assert not looks_like_text(text, ["Gandalf"])


def test_tracker_tells_when_a_text_waits_for_another_reading():
    tracker, picture = PictureTracker(), write(scene())
    assert tracker.in_a_hurry(0.0, True) is False
    tracker.feed(picture, [block()])
    assert tracker.in_a_hurry(0.0, True) is True
    tracker.feed(picture, [block()])
    for place in tracker.to_ask(0.0, True):
        place.asked = True
    assert tracker.in_a_hurry(0.0, True) is False


def test_unclear_text_is_never_a_hurry():
    tracker = PictureTracker()
    tracker.feed(write(scene()), [block("Fmd h1ddem", sure=False)])
    assert tracker.in_a_hurry(0.0, True) is False
    assert tracker.in_a_hurry(0.0, False) is False


def shown_texts(tracker, now):
    return [p.answer.text for p in tracker.shown(now)]


def test_short_lived_text_stays_long_enough_to_read():
    tracker, picture = PictureTracker(), write(scene())
    answer(ready(tracker, picture)[0])
    tracker.feed(picture, [block()], 1.0)
    assert shown_texts(tracker, 1.0)
    for now in (1.2, 1.4, 1.6, 1.8, 2.0):
        tracker.feed(scene(), [], now)
    assert shown_texts(tracker, 2.0)
    tracker.feed(scene(), [], 5.0)
    assert not shown_texts(tracker, 5.0)


def test_text_shown_for_long_goes_at_once():
    tracker, picture = PictureTracker(), write(scene())
    answer(ready(tracker, picture)[0])
    tracker.feed(picture, [block()], 1.0)
    tracker.shown(1.0)
    for now in (9.0, 9.2, 9.4):
        tracker.feed(scene(), [], now)
    assert not shown_texts(tracker, 9.4)


def test_answer_that_comes_just_after_the_text_went_is_still_shown():
    tracker, picture = PictureTracker(), write(scene())
    place = ready(tracker, picture)[0]
    place.asked = True
    for now in (1.0, 1.2, 1.4, 1.6):
        tracker.feed(scene(), [], now)
    answer(place)
    tracker.feed(scene(), [], 1.8)
    assert shown_texts(tracker, 1.8)
    tracker.feed(scene(), [], 6.0)
    assert not shown_texts(tracker, 6.0)


def test_answer_that_comes_much_too_late_is_not_shown():
    tracker, picture = PictureTracker(), write(scene())
    place = ready(tracker, picture)[0]
    place.asked = True
    for now in (1.0, 1.2, 1.4, 1.6, 6.0):
        tracker.feed(scene(), [], now)
    answer(place)
    tracker.feed(scene(), [], 6.2)
    assert not shown_texts(tracker, 6.2)


def test_lingering_text_makes_room_for_a_new_translation():
    tracker, picture = PictureTracker(), write(scene())
    answer(ready(tracker, picture)[0])
    tracker.shown(1.0)
    other = write(scene(), "Open the rusty old door")
    for now in (1.2, 1.4):
        tracker.feed(other, [block("Open the rusty old door")], now)
    assert shown_texts(tracker, 1.4) == ["Gizli haritayı bul"]  # still being read
    answer(tracker.to_ask(1.4, True)[0], "Kapıyı aç")
    tracker.feed(other, [], 1.6)
    assert shown_texts(tracker, 1.6) == ["Kapıyı aç"]


def test_lingering_text_is_not_asked():
    tracker, picture = PictureTracker(), write(scene())
    answer(ready(tracker, picture)[0], offline=True, at=0.0)
    tracker.shown(9.0)
    for now in (9.2, 9.4, 9.6):
        tracker.feed(scene(), [], now)
    assert tracker.to_ask(9.6, True) == []


def test_noise_at_the_end_of_a_line_is_not_a_longer_text():
    tracker, picture = PictureTracker(), write(scene())
    answer(ready(tracker, picture)[0])
    x, y, w, h = BOX
    assert ready(tracker, picture, [block(LINE + " 8", (x - 10, y, w + 28, h))]) == []


def test_letters_misread_as_digits_are_not_a_new_number():
    tracker, picture = PictureTracker(), write(scene(), "Talk to the old king")
    answer(ready(tracker, picture, [block("7nlL to the old king")])[0])
    assert ready(tracker, picture, [block("70114 to the old king")], times=4) == []


def test_wider_reading_of_the_same_letters_is_not_asked_again():
    tracker, picture = PictureTracker(), write(scene())
    first = [block("ind the hidden map no", (122, 180, 370, 44))]   # OCR missed the outer letters
    answer(ready(tracker, picture, first)[0])
    assert ready(tracker, picture, times=4) == []


def test_two_more_letters_are_a_new_text():
    tracker = PictureTracker()
    answer(ready(tracker, write(scene(), LINE[:-2]), [block(LINE[:-2], (100, 180, 334, 44))])[0])
    assert len(ready(tracker, write(scene()), [block(LINE, (100, 180, 377, 44))], times=3)) == 1


def test_slowly_typed_text_is_asked_once_at_its_end():
    tracker, asked = PictureTracker(), []
    for n in list(range(6, len(LINE), 2)) + [len(LINE)] * 3:  # two letters per reading
        part = LINE[:n]
        width = cv2.getTextSize(part, cv2.FONT_HERSHEY_DUPLEX, 1, 2)[0][0] + 8
        tracker.feed(write(scene(), part), [block(part, (100, 180, width, 44))])
        for place in tracker.to_ask(0.0, True):
            place.asked = True
            asked.append(place.block.text)
    assert asked == [LINE]


def test_box_that_was_read_too_tall_shrinks_with_a_better_reading():
    tracker, picture = PictureTracker(), write(scene())
    answer(ready(tracker, picture, [block("F1nJ tbe Mo(del map", (100, 150, 430, 110))])[0])
    asked = ready(tracker, picture, times=3)
    assert asked == []
    places = tracker.shown()
    assert [p.answer.text for p in places] == ["Gizli haritayı bul"]
    assert places[0].block.box[3] <= 50 and places[0].block.line_height == 30


def test_box_keeps_its_size_for_a_reading_of_only_a_part():
    tracker, picture = PictureTracker(), write(scene())
    answer(ready(tracker, picture)[0])
    ready(tracker, picture, [block("map", (350, 190, 90, 20))], times=3)
    assert tracker.shown()[0].block.box[2:] == (430, 44)


def test_screen_is_lively_while_a_text_waits_or_is_shown():
    tracker, picture = PictureTracker(), write(scene())
    assert tracker.lively() is False
    place = ready(tracker, picture)[0]
    assert tracker.lively() is True
    answer(place)
    assert tracker.lively() is True


def test_texts_with_nothing_to_show_and_doubtful_ones_are_not_lively():
    tracker, picture = PictureTracker(), write(scene())
    answer(ready(tracker, picture)[0], "")
    assert tracker.lively() is False
    other = PictureTracker()
    other.feed(picture, [block("Fmd h1ddem", sure=False)])
    assert other.lively() is False
