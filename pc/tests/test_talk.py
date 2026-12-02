"""Is a text on the screen something that is said, or a part of a menu?"""
import pytest

from altyazitr.talk import TalkPlaces, is_talk, spoken_line

SIZE = (1920, 1080)
MIDDLE = (560, 900, 800, 40)


@pytest.mark.parametrize("text", [
    "CAL - I need help!", "Gandalf: Show him the map!", "Better.",
    "We might be able to use that crane to get across the",
    "Using the Empire's tools against 'em.", "Another down,", "Right?", "STORMTROOPER - Yeah."])
def test_talks_in_the_lower_middle(text):
    assert is_talk(text, MIDDLE, SIZE)


@pytest.mark.parametrize("text", [
    "NEW OBJECTIVE", "Select", "Back", "Press [L2] to aim.", "[*] Close", "AREA DISCOVERED...",
    "Options menu", "CORUSCANT 37.8%", "05/09 COLLECTIBLES", "NEW: MAP"])
def test_labels_and_button_help_are_menu(text):
    assert not is_talk(text, MIDDLE, SIZE)


def test_speaker_with_a_button_is_still_a_talk():
    assert is_talk("BD-1: Press [L2] and look.", MIDDLE, SIZE) or \
        is_talk("CAL - Press [L2] and look.", MIDDLE, SIZE)


def test_sentence_at_the_top_is_menu():
    assert not is_talk("This door opens from the other side.", (560, 200, 800, 40), SIZE)


def test_sentence_at_the_side_is_menu():
    assert not is_talk("Deals more damage to strong enemies.", (40, 900, 420, 40), SIZE)


def test_long_line_that_starts_at_the_left_is_a_talk():
    assert is_talk("Word is there was an assassination attempt.", (330, 900, 1100, 40), SIZE)


def test_place_of_a_talk_stays_one_for_a_while():
    places = TalkPlaces()
    assert places.decide("CAL - Nice try.", MIDDLE, SIZE, 0.0)
    assert places.decide("Good eaten", (600, 902, 300, 38), SIZE, 3.0)
    assert not places.decide("Good eaten", (600, 902, 300, 38), SIZE, 20.0)


def test_button_help_never_takes_the_place_of_a_talk():
    places = TalkPlaces()
    places.decide("CAL - Nice try.", MIDDLE, SIZE, 0.0)
    assert not places.decide("[*] Close", MIDDLE, SIZE, 1.0)


def test_other_places_are_not_talks():
    places = TalkPlaces()
    places.decide("CAL - Nice try.", MIDDLE, SIZE, 0.0)
    assert not places.decide("Good eaten", (600, 700, 300, 38), SIZE, 1.0)


# letters that look like buttons ----------------------------------------------------
MIDDLE, MENU = (700, 900, 500, 34), (100, 200, 500, 34)
ICON = ((800, 900, 30, 30),)


@pytest.mark.parametrize("raw, marked, boxes, box, text, left", [
    ("How am I supposed to hit him?", "How am [*] supposed to hit him?", ICON, MIDDLE,
     "How am I supposed to hit him?", ()),
    ("CAL - I have heard that b fore.", "CAL - I have heard that [*] fore.", ICON, MIDDLE,
     "CAL - I have heard that b fore.", ()),
    ("Press A to open the old door", "Press [*] to open the old door", ICON, MIDDLE,
     "Press [*] to open the old door", ICON),
    ("A Open", "[*] Open", ICON, MIDDLE, "[*] Open", ICON),
    ("How am I supposed to hit him?", "How am [*] supposed to hit him?", ICON, MENU,
     "How am [*] supposed to hit him?", ICON),
    (".CAL - I have heard that.", ".CAL - I have heard that.", (), MIDDLE,
     "CAL - I have heard that.", ()),
    ("¯BODE - -Behind you!", "¯BODE - -Behind you!", (), MIDDLE, "BODE - -Behind you!", ()),
    ("...and then he left.", "...and then he left.", (), MIDDLE, "...and then he left.", ()),
    ("• All to the blacksmith", "• All to the blacksmith", (), MENU, "• All to the blacksmith", ())])
def test_no_buttons_and_no_dirt_in_what_is_said(raw, marked, boxes, box, text, left):
    assert spoken_line(raw, marked, boxes, box, (1920, 1080)) == (text, left)
