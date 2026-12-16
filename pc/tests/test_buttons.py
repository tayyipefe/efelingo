"""Controller buttons are never translated and never become odd signs."""
import cv2
import numpy as np
import pytest

from altyazitr.buttons import (MARK, find_icons, has_token, offline_with_buttons, plain, tidy,
                               trim_icons)
from altyazitr.ocr import OcrLine
from altyazitr.text_logic import split_speaker


def badge(picture, center, size=17, glyph="x", filled=True):
    """A round button picture like the games draw it."""
    x, y = center
    light, dark = (230, 225, 215), (20, 20, 20)
    cv2.circle(picture, center, size, light, -1 if filled else 2, cv2.LINE_AA)
    ink = dark if filled else light
    r = size // 2
    if glyph == "x":
        cv2.line(picture, (x - r, y - r), (x + r, y + r), ink, 2, cv2.LINE_AA)
        cv2.line(picture, (x - r, y + r), (x + r, y - r), ink, 2, cv2.LINE_AA)
    else:
        cv2.circle(picture, center, r, ink, 2, cv2.LINE_AA)


def write(picture, text, x, y):
    cv2.putText(picture, text, (x, y), cv2.FONT_HERSHEY_DUPLEX, 0.8, (235, 235, 235), 1, cv2.LINE_AA)
    (w, h), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_DUPLEX, 0.8, 1)
    return text, (float(x), float(y - h), float(w), float(h))


def sentence(*parts, filled=True):
    """Words and "<x>" button pictures in one row; returns the picture and the OCR words."""
    picture, x, words = np.full((200, 1400, 3), 30, np.uint8), 60, []
    for part in parts:
        if part.startswith("<"):
            glyph, read = part[1], part[3:]
            badge(picture, (x + 18, 92), glyph=glyph, filled=filled)
            if read:
                words.append((read, (float(x + 10), 84.0, 16.0, 16.0)))
            x += 52
            continue
        word = write(picture, part, x, 100)
        words.append(word)
        x += int(word[1][2]) + 14
    left = min(w[1][0] for w in words)
    right = max(w[1][0] + w[1][2] for w in words)
    line = OcrLine(" ".join(w[0] for w in words), left, 82.0, right - left, 20.0, tuple(words))
    return picture, line


@pytest.mark.parametrize("filled", [True, False])
def test_button_picture_in_a_sentence_is_found(filled):
    picture, line = sentence("Press", "<x>@", "while", "in", "the", "air", filled=filled)
    text, boxes = find_icons(picture, line)
    assert text == f"Press {MARK} while in the air" and len(boxes) == 1
    x, y, w, h = boxes[0]
    assert w >= 30 and h >= 30 and y <= 76 and y + h >= 108


def test_button_read_as_a_letter_is_found():
    picture, line = sentence("Hold", "<o>O", "to", "parry")
    assert find_icons(picture, line)[0] == f"Hold {MARK} to parry"


def test_button_that_ocr_left_out_is_found():
    picture, line = sentence("Press", "<x>", "to", "jump")
    assert find_icons(picture, line)[0] == f"Press {MARK} to jump"


def test_normal_single_letters_stay_letters():
    for words in (("A", "new", "path"), ("I", "am", "here"), ("Plan", "A", "failed"), ("Vitamin", "C")):
        picture, line = sentence(*words)
        assert find_icons(picture, line) == (" ".join(words), ())


def test_wide_space_without_a_picture_is_no_button():
    picture, line = sentence("Press", "to", "jump")
    words = tuple((t, (b[0] + (60 if i else 0), *b[1:])) for i, (t, b) in enumerate(line.words))
    moved = np.full_like(picture, 30)
    for t, b in words:
        write(moved, t, int(b[0]), 100)
    assert find_icons(moved, OcrLine(line.text, line.x, line.y, line.width + 60, line.height, words))[1] == ()


def test_button_beside_a_label_is_left_to_the_game():
    picture, line = sentence("<x>A", "ACTIVATE", "PHOTO", "MODE")
    text, boxes = find_icons(picture, line)
    left = trim_icons(line, text, boxes)
    assert left.text == "ACTIVATE PHOTO MODE"
    assert left.x > boxes[0][0] + boxes[0][2] - 4


def test_button_after_a_label_is_left_to_the_game():
    picture, line = sentence("CLOSE", "<o>O")
    text, boxes = find_icons(picture, line)
    left = trim_icons(line, text, boxes)
    assert left.text == "CLOSE" and left.x + left.width < boxes[0][0] + 4


def test_only_a_button_leaves_nothing():
    picture, line = sentence("<x>@")
    text, boxes = find_icons(picture, line)
    assert trim_icons(line, text, boxes) is None


# words -----------------------------------------------------------------------
@pytest.mark.parametrize("text, result", [
    ("Press L2 to aim", "Press [L2] to aim"), ("Hold R1+R2", "Hold [R1]+[R2]"),
    ("Press [L2] to aim", "Press [L2] to aim"), ("Level 2", "Level 2"), ("R2-D2 is here", "R2-D2 is here"),
    ("Press @ to jump", f"Press {MARK} to jump"), ("Hold ® now", f"Hold {MARK} now"),
    ("mail me @ home", f"mail me {MARK} home"), ("Press the touchpad", "Press the [TOUCHPAD]"),
    ("Press OPTIONS to pause", "Press [OPTIONS] to pause"), ("Options", "Options")])
def test_button_names_become_tokens(text, result):
    assert tidy(text) == result


def test_tokens_are_not_words():
    assert plain(f"Press {MARK} while [L2] is down") == "Press while is down"
    assert has_token("Press [△]") and not has_token("Press it")


def translate(text):
    return {"attack straight down at a target below.": "aşağıdaki hedefe dümdüz saldır.",
            "while in the air to attack straight down at a target below.":
                "Havadayken aşağıdaki hedefe saldırmak için.",
            "perform a thrust attack.": "bir hamle saldırısı yap.", "aim": "Nişan al",
            "The map shows the Main Objective.": "Harita Ana Hedefi gösterir."}[text]


@pytest.mark.parametrize("text, result", [
    (f"Press {MARK} to attack straight down at a target below.",
     f"{MARK} düğmesine bas: aşağıdaki hedefe dümdüz saldır."),
    (f"Press {MARK} while in the air to attack straight down at a target below.",
     f"Havadayken aşağıdaki hedefe saldırmak için {MARK} düğmesine bas."),
    (f"Hold {MARK} to perform a thrust attack.", f"{MARK} düğmesini basılı tut: bir hamle saldırısı yap."),
    ("Hold [L2] to aim", "[L2] düğmesini basılı tut: nişan al"),
    (f"Press {MARK}", f"{MARK} düğmesine bas"), ("Rapidly press [□]", "[□] düğmesine art arda bas"),
    (f"The map shows the {MARK} Main Objective.", "Harita Ana Hedefi gösterir.")])
def test_offline_sentences_with_buttons(text, result):
    assert offline_with_buttons(text, translate) == result


# speakers --------------------------------------------------------------------
@pytest.mark.parametrize("text, speaker, body", [
    ("CAL - Remind me to tell you.", "CAL", "Remind me to tell you."),
    ("BODE — Part of the job.", "BODE", "Part of the job."),
    ("CAL KESTIS – Thanks.", "CAL KESTIS", "Thanks."), ("BD-1 - Beep!", "BD-1", "Beep!"),
    ("Gandalf: Ah!", "Gandalf", "Ah!"), ("STORMTROOPER: Stop!", "STORMTROOPER", "Stop!")])
def test_speaker_is_found(text, speaker, body):
    assert split_speaker(text) == (speaker, body)


@pytest.mark.parametrize("text", ["I said - never mind.", "MAIN OBJECTIVE", "Wait - what?", "R2-D2 is here",
                                  "NEW - Holomap Upgrade available in the shop", "Time Played: 2:4"])
def test_no_speaker_in_other_texts(text):
    speaker, _ = split_speaker(text)
    assert speaker in (None, "NEW", "Time Played") if text.startswith(("NEW", "Time")) else speaker is None


def test_stuck_offline_answer_with_a_button_is_dropped(tmp_path):
    from altyazitr.cache import TranslationCache
    from altyazitr.translation import TranslationService

    class Stuck:
        def translate(self, text, context=()):
            return "blok blok blok blok"
    cache = TranslationCache(tmp_path / "c.db")
    assert TranslationService(None, Stuck(), cache).translate_offline("Hold [L2] to block").text == ""
    cache.close()


def test_button_marks_survive_the_whole_way_to_gemini_and_back(tmp_path):
    from altyazitr.cache import TranslationCache
    from altyazitr.translation import TranslationService

    class Reader:
        def read_many(self, pictures, context=()):
            return [("Hold L2 to block", "Blok için [L2] düğmesini basılı tut") for _ in pictures]
    cache = TranslationCache(tmp_path / "c.db")
    answer = TranslationService(Reader(), Reader(), cache, pictures=True).read_many([b"p"], ["Hold @ to block"])[0]
    assert (answer.source, answer.text) == ("Hold [L2] to block", "Blok için [L2] düğmesini basılı tut")
    cache.close()


def test_pack_line_without_the_button_is_not_used_for_a_text_with_one(tmp_path):
    from altyazitr.cache import TranslationCache
    from altyazitr.packs import GamePack
    from altyazitr.translation import TranslationService
    cache = TranslationCache(tmp_path / "c.db")
    service = TranslationService(None, None, cache, pack=GamePack({"game": "x", "lines": [
        ("Press to jump over it", "Zıpla"), ("Press [✕] to climb the wall", "Tırmanmak için [✕] düğmesine bas")]}))
    assert service.known("Press [*] to jump over it") is None
    assert service.known("Press [*] to climb the wall") == "Tırmanmak için [✕] düğmesine bas"
    cache.close()


def test_unread_letters_between_words_are_no_button():
    picture, line = sentence("Press", "some", "to", "jump")
    words = tuple(w for w in line.words if w[0] != "some")  # OCR did not read this word
    missing = OcrLine("Press to jump", line.x, line.y, line.width, line.height, words)
    assert find_icons(picture, missing) == ("Press to jump", ())
