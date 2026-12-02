"""Subtitles that roll line by line, pulse, fade in, or are read in pieces (all seen in a real game)."""
import cv2
import numpy as np
import pytest

from altyazitr.captions import Answer, CaptionTracker
from altyazitr.ocr import OcrLine, join_pieces, strokes
from altyazitr.screen_text import Block

ONE = "I could not help overhearing one of our guests"
TWO = "from earlier mention a food called chips and I"
THREE = "was curious to try them for myself today"
FOUR = "supposedly they grow somewhere in the mountains"
TOP, LOW, STEP = 200, 240, 40


def scene(seed=3):
    rng = np.random.default_rng(seed)
    small = rng.integers(0, 120, (14, 40, 3), dtype=np.uint8)
    return cv2.resize(small, (1200, 420), interpolation=cv2.INTER_CUBIC)


def put(picture, text, y, strength=1.0, x=104):
    layer = picture.copy()
    cv2.putText(layer, text, (x, y + 28), cv2.FONT_HERSHEY_DUPLEX, 1, (255, 255, 255), 2, cv2.LINE_AA)
    return cv2.addWeighted(layer, strength, picture, 1 - strength, 0)


def width(text):
    return cv2.getTextSize(text, cv2.FONT_HERSHEY_DUPLEX, 1, 2)[0][0] + 8


def line(text, y, x=100, sure=True, read=None):
    return Block(read or text, (x, y, width(text), 34), line_height=34, sure=sure)


class Film:
    """Feeds pictures of lines, as a camera moves behind them."""

    def __init__(self):
        self.tracker, self.now, self.seed = CaptionTracker(), 0.0, 0

    def show(self, *lines, times=1, read=True, step=0.25):
        """lines: (text, y) or (text, y, strength); read=False: OCR finds nothing."""
        for _ in range(times):
            self.now, self.seed = self.now + step, self.seed + 1
            picture = scene(self.seed)
            for text, y, *strength in lines:
                picture = put(picture, text, y, *(strength or [1.0]))
            found = [line(text, y) for text, y, *_ in lines] if read else []
            self.tracker.feed(picture, found, self.now)
        return self

    def ask(self):
        asked = self.tracker.to_ask(self.now, True)
        for caption in asked:
            caption.asked = True
        return asked

    def reply(self, captions, text):
        for caption in captions:
            caption.asked, caption.answer = False, Answer(text, False, self.now)

    def texts(self):
        return [c.answer.text for c in self.tracker.shown(self.now)]


@pytest.fixture
def film():
    return Film()


def test_two_lines_are_one_question(film):
    asked = film.show((ONE, TOP), (TWO, LOW), times=2).ask()
    assert [c.block.text for c in asked] == [f"{ONE} {TWO}"]
    assert asked[0].block.box[3] >= 70


def test_line_that_rolls_up_keeps_the_translation(film):
    film.reply(film.show((ONE, TOP), (TWO, LOW), times=2).ask(), "BİR İKİ")
    film.texts()
    for y in range(LOW, TOP - 1, -5):
        film.show((TWO, y), times=1)
    assert film.texts() == ["BİR İKİ"]
    assert film.ask() == []  # nothing new to ask


def test_new_line_after_a_roll_is_asked_at_once_with_its_neighbour(film):
    film.reply(film.show((ONE, TOP), (TWO, LOW), times=2).ask(), "BİR İKİ")
    film.texts()
    for y in range(LOW, TOP - 1, -8):
        film.show((TWO, y))
    asked = film.show((TWO, TOP), (THREE, LOW), times=3).ask()
    assert [c.block.text for c in asked] == [f"{TWO} {THREE}"]
    assert film.texts() == ["BİR İKİ"]  # still fits its remaining line
    film.reply(asked, "İKİ ÜÇ")
    assert film.show((TWO, TOP), (THREE, LOW)).texts() == ["İKİ ÜÇ"]


def test_line_that_jumps_up_a_whole_step_is_recognised(film):
    film.reply(film.show((ONE, TOP), (TWO, LOW), times=2).ask(), "BİR İKİ")
    film.texts()
    asked = film.show((TWO, TOP), (THREE, LOW), times=2).ask()
    assert [c.block.text for c in asked] == [f"{TWO} {THREE}"]


def test_whole_dialogue_is_asked_once_per_new_line(film):
    questions = []
    pages = [((ONE, TOP), (TWO, LOW)), ((TWO, TOP), (THREE, LOW)), ((THREE, TOP), (FOUR, LOW))]
    for number, page in enumerate(pages):
        for _ in range(12):
            film.show(*page)
            asked = film.ask()
            questions += asked
            film.reply(asked, f"SAYFA {number}")
        assert film.texts() == [f"SAYFA {number}"]
    assert len(questions) == 3


def test_old_translation_never_stays_when_all_its_lines_are_gone(film):
    film.reply(film.show((ONE, TOP), (TWO, LOW), times=2).ask(), "BİR İKİ")
    film.texts()
    film.show((THREE, TOP), (FOUR, LOW), times=20)
    assert "BİR İKİ" not in film.texts()


def test_short_lived_translation_stays_until_the_next_one_is_ready(film):
    film.reply(film.show((ONE, TOP), times=2).ask(), "BİR")
    assert film.texts() == ["BİR"]
    asked = film.show((THREE, TOP), times=3).ask()
    assert film.texts() == ["BİR"]
    film.reply(asked, "ÜÇ")
    assert film.show((THREE, TOP)).texts() == ["ÜÇ"]


def test_pulsing_text_is_asked_once_and_comes_back_at_once(film):
    film.reply(film.show((ONE, TOP), times=2).ask(), "BİR")
    film.texts()
    questions = []
    for _ in range(4):
        film.show(times=16)                          # gone for four seconds
        assert film.texts() == []
        film.show((ONE, TOP, 0.5), read=False)       # back, and OCR does not even read it
        assert film.texts() == ["BİR"]
        film.show((ONE, TOP), times=3)
        questions += film.ask()
    assert questions == []


def test_line_that_fades_in_is_asked_when_it_can_be_read(film):
    film.show((ONE, TOP), times=2)
    film.reply(film.ask(), "BİR")
    asked_at = []
    for strength in (0.06, 0.10, 0.16, 0.25, 0.4, 0.6, 0.8, 1.0, 1.0):
        film.show((ONE, TOP), (TWO, LOW, strength))
        if film.ask():
            asked_at.append(strength)
    assert len(asked_at) == 1 and 0.16 < asked_at[0] <= 1.0


def test_fading_line_does_not_cause_a_question(film):
    film.reply(film.show((ONE, TOP), (TWO, LOW), times=2).ask(), "BİR İKİ")
    film.texts()
    for strength in (0.8, 0.6, 0.4, 0.25, 0.15, 0.08, 0.0, 0.0, 0.0, 0.0):
        film.show((ONE, TOP, strength), (TWO, LOW))
        assert film.ask() == []
        assert film.texts() == ["BİR İKİ"]


def test_pieces_of_a_line_become_one_line(film):
    picture = put(scene(1), ONE, TOP)
    half = ONE[:20].rstrip()
    film.tracker.feed(picture, [line(half, TOP), line(ONE[24:], TOP, 100 + width(ONE[:24]))], 0.1)
    film.tracker.feed(picture, [line(ONE, TOP)], 0.2)
    for now in (0.3, 0.4, 0.5):
        film.tracker.feed(put(scene(2), ONE, TOP), [line(ONE, TOP)], now)
    asked = film.tracker.to_ask(0.5, True)
    assert [c.block.text for c in asked] == [ONE]


def test_misreadings_do_not_start_the_waiting_again(film):
    asked = []
    for i, read in enumerate(("I couiö not heip ooen", "l cou1d nof", "xx yy zz", "I c: oulön help o flues")):
        film.tracker.feed(put(scene(i), ONE, TOP), [line(ONE, TOP, read=read)], i * 0.25)
        asked.append(len(film.tracker.to_ask(i * 0.25, True)))
    assert asked[1] == 1


def test_menu_items_are_separate_questions(film):
    asked = film.show(("New Game", 100), ("Load Game", 160), ("Options", 220), times=2).ask()
    assert len(asked) == 3


def test_three_doubtful_words_are_as_good_as_clear_text(film):
    blocks = [line("P neti5 on cy button", TOP, sure=False)]
    for i in range(2):
        film.tracker.feed(put(scene(i), "P neti5 on cy button", TOP), blocks, i * 0.25)
    assert len(film.tracker.to_ask(0.5, True)) == 1


def test_gap_with_letters_joins_two_pieces():
    picture = put(np.zeros((300, 1200, 3), np.uint8), ONE, TOP)
    left = OcrLine("I could not", 104, TOP, width("I could not"), 34)
    start = 104 + width(ONE[:30])
    right = OcrLine(ONE[30:], start, TOP, width(ONE[30:]), 34)
    joined = join_pieces([left, right], strokes(picture, True, 21))
    assert len(joined) == 1 and joined[0].width > right.x + right.width - left.x - 2


def test_empty_gap_keeps_two_columns():
    picture = put(put(np.zeros((300, 1200, 3), np.uint8), "Back", TOP), "Select", TOP, x=600)
    left = OcrLine("Back", 104, TOP, width("Back"), 34)
    right = OcrLine("Select", 600, TOP, width("Select"), 34)
    assert len(join_pieces([left, right], strokes(picture, True, 21))) == 2


def test_line_that_was_alone_for_a_moment_is_not_asked_again_after_the_roll(film):
    film.show((TWO, LOW), times=1)                      # OCR saw only the lower line first
    film.reply(film.show((ONE, TOP), (TWO, LOW), times=2).ask(), "BİR İKİ")
    film.texts()
    for y in range(LOW, TOP - 1, -8):
        film.show((TWO, y))
        assert film.ask() == []


def test_line_found_while_faint_is_not_asked_again_when_it_is_bright(film):
    asked = []
    for strength in (0.3, 0.4, 0.55, 0.7, 0.85, 1.0, 1.0, 1.0, 1.0):
        film.show((ONE, TOP, strength))
        asked += film.ask()
    assert len(asked) == 1


def test_second_look_without_reading_is_enough(film):
    film.show((ONE, TOP), times=1)
    film.tracker.feed(put(scene(9), ONE, TOP), [], film.now)
    assert [c.block.text for c in film.tracker.to_ask(film.now, True)] == [ONE]


def test_second_look_notices_text_that_is_still_typed(film):
    part = ONE[:20].rstrip()
    film.tracker.feed(put(scene(1), part, TOP), [line(part, TOP)], 0.1)
    film.tracker.feed(put(scene(2), ONE[:23], TOP), [], 0.2)
    assert film.tracker.to_ask(0.2, True) == []
    film.tracker.feed(put(scene(3), ONE, TOP), [line(ONE, TOP)], 0.4)
    film.tracker.feed(put(scene(4), ONE, TOP), [], 0.5)
    assert [c.block.text for c in film.tracker.to_ask(0.5, True)] == [ONE]


def test_pulsing_text_over_a_bright_moving_scene_is_recognised(film):
    film.reply(film.show((ONE, TOP), times=2).ask(), "BİR")
    film.texts()
    for seed in range(40, 48):
        picture = np.clip(scene(seed).astype(int) + 60, 0, 255).astype(np.uint8)
        film.tracker.feed(put(picture, ONE, TOP, 0.45), [], film.now)
    assert film.texts() == ["BİR"]


def test_two_lines_of_ocr_in_one_row_are_joined_over_a_word_space():
    picture = put(np.zeros((300, 1200, 3), np.uint8), ONE, TOP, 0.3)
    left = OcrLine("I could not", 104, TOP, width("I could not"), 34)
    right = OcrLine(ONE[12:], left.x + left.width + 40, TOP, 500, 34)
    assert len(join_pieces([left, right], strokes(picture, True, 21))) == 1


def test_misread_remains_of_a_fading_line_are_not_a_new_text(film):
    film.reply(film.show((ONE, TOP), (TWO, LOW), times=2).ask(), "BİR İKİ")
    film.texts()
    film.show((TWO, LOW), times=3, read=False)          # the fading line was lost for a moment
    for i, strength in enumerate((0.4, 0.35, 0.3, 0.25, 0.2)):
        picture = put(put(scene(60 + i), ONE, TOP, strength), TWO, LOW)
        wrong = Block("e (1 QI I e r a rooö called hips", (300, TOP + 2, 500, 28), line_height=28)
        film.now += 0.25
        film.tracker.feed(picture, [wrong, line(TWO, LOW)], film.now)
        assert film.ask() == []


def test_new_text_at_the_place_of_a_faded_one_is_asked(film):
    film.reply(film.show((ONE, TOP), times=2).ask(), "BİR")
    film.texts()
    film.show(times=4)
    asked = []
    for strength in (0.3, 0.5, 0.8, 1.0, 1.0):
        film.show((THREE, TOP, strength))
        asked += film.ask()
    assert len(asked) == 1


def test_text_that_fades_in_quickly_looks_steady_only_at_its_end(film):
    asked_at = []
    for strength in np.linspace(0.5, 1.0, 9):           # two looks in a quarter of a second
        film.show((ONE, TOP, strength), step=0.12)
        if film.ask():
            asked_at.append(float(strength))
    film.show((ONE, TOP), step=0.12, times=2)
    if film.ask():
        asked_at.append(1.1)
    assert len(asked_at) == 1 and asked_at[0] >= 0.65


def test_dim_text_that_stays_dim_is_asked(film):
    film.show((ONE, TOP, 0.3), times=3)
    assert len(film.ask()) == 1


def street(seed):
    """Bright scenery that moves behind the text."""
    rng = np.random.default_rng(seed)
    small = rng.integers(30, 230, (28, 80, 3), dtype=np.uint8)
    return cv2.resize(small, (1200, 420), interpolation=cv2.INTER_CUBIC)


def test_moving_scenery_beside_a_text_is_no_new_letter():
    from altyazitr.reading import steady_picture
    tracker, frames, asked = CaptionTracker(), [], 0
    for i in range(12):
        frames = (frames + [put(street(200 + i), ONE, TOP)])[-3:]
        wide = line(ONE, TOP)
        if i % 2:  # OCR sometimes takes a bit of scenery into the box
            wide = Block("- " + ONE, (80, TOP, width(ONE) + 34, 34), line_height=34)
        tracker.feed(frames[-1], [wide], i * 0.25, steady_picture(frames))
        for caption in tracker.to_ask(i * 0.25, True):
            asked += 1
            caption.answer = Answer("BİR", False, i * 0.25)
    assert asked == 1


def readings(tracker, texts, start=0.0):
    for i, read in enumerate(texts):
        tracker.feed(put(scene(i), ONE, TOP), [line(ONE, TOP, read=read)], start + i * 0.25)


def test_reading_that_most_agree_on_wins():
    tracker = CaptionTracker()
    readings(tracker, ["love can reach the lift", "If we can reach the lift", "If we can reach the lift",
                       "If we can reach the lift", "lf we con reach the lift"])
    assert tracker.to_ask(2.0, True)[0].block.text == "If we can reach the lift"


def test_wrongly_read_text_is_asked_again_when_the_readings_agree_on_another():
    tracker = CaptionTracker()
    readings(tracker, ["love can reach the lift", "love can reach the lift"])
    caption = tracker.to_ask(0.5, True)[0]
    caption.answer, caption.asked_text = Answer("Aşk asansöre ulaşabilir", False, 0.5, final=False), caption.block.text
    readings(tracker, ["If we can reach the lift"] * 4, 0.5)
    again = tracker.to_ask(1.6, True)
    assert [c.block.text for c in again] == ["If we can reach the lift"]


def test_nearly_the_same_reading_is_not_asked_again():
    tracker = CaptionTracker()
    readings(tracker, ["If we can reach the lift before they lock it"] * 2)
    caption = tracker.to_ask(0.5, True)[0]
    caption.answer, caption.asked_text = Answer("Asansöre yetişirsek", False, 0.5, final=False), caption.block.text
    readings(tracker, ["If we can reach the lift before they lock it."] * 5, 0.5)
    assert tracker.to_ask(2.0, True) == []


def test_answer_read_from_the_picture_is_final():
    tracker = CaptionTracker()
    readings(tracker, ["love can reach the lift"] * 2)
    caption = tracker.to_ask(0.5, True)[0]
    caption.answer, caption.asked_text = Answer("Asansöre ulaşırsak", False, 0.5), caption.block.text
    readings(tracker, ["If we can reach the lift"] * 5, 0.5)
    assert tracker.to_ask(2.0, True) == []


def test_text_is_asked_again_only_twice():
    tracker, asked = CaptionTracker(), 0
    texts = ["red house in the dark wood", "blue horse on a park road", "new mouse for the last food",
             "old spouse from some past mood", "big louse with much fast flood"]
    for n, text in enumerate(texts):
        readings(tracker, [text] * 6, n * 1.5)
        for caption in tracker.to_ask(n * 1.5 + 1.4, True):
            asked += 1
            caption.answer, caption.asked_text = Answer("x", False, n * 1.5, final=False), caption.block.text
            caption.repeats += caption.repeats is not None and asked > 1
    assert asked <= 3
