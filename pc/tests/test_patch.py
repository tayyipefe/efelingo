"""Translation patches of Unreal games: the Turkish is there, the English only as a number."""
import struct
import time
import zlib

import pytest

from altyazitr import patch_file
from altyazitr.cache import TranslationCache
from altyazitr.packs import GamePack, PackLibrary
from altyazitr.patch_file import PatchError, read_patch
from altyazitr.patch_texts import PatchTexts, fingerprint
from altyazitr.text_logic import split_speaker


def text(value):
    if not value.isascii():
        return struct.pack("<i", -len(value) - 1) + (value + "\0").encode("utf-16-le")
    return struct.pack("<i", len(value) + 1) + value.encode("latin-1") + b"\0"


def locres(rows, version=3):
    """rows: key, English, Turkish"""
    head = bytes.fromhex("0e147475674a03fc4a15909dc3377f1b") + bytes([version])
    body = struct.pack("<I", len(rows)) if version >= 2 else b""
    body += struct.pack("<i", 1)
    body += (struct.pack("<I", 7) if version >= 2 else b"") + text("UI")
    body += struct.pack("<i", len(rows))
    for i, (key, english, _) in enumerate(rows):
        body += (struct.pack("<I", 9) if version >= 2 else b"") + text(key)
        body += struct.pack("<Ii", fingerprint(english), i)
    strings = struct.pack("<i", len(rows))
    for _, _, turkish in rows:
        strings += text(turkish) + (struct.pack("<i", 1) if version >= 2 else b"")
    return head + struct.pack("<q", len(head) + 8 + len(body)) + body + strings


def pak(files, compress=True, encrypted=0):
    out, index = b"", text("../../../") + struct.pack("<i", len(files))
    for name, data in files.items():
        offset, blocks = len(out), []
        if compress:
            parts = [zlib.compress(data[i:i + 65536]) for i in range(0, len(data), 65536)]
            at = offset + 53 + 4 + 16 * len(parts)
            for part in parts:
                blocks.append((at, at + len(part)))
                at += len(part)
            stored = b"".join(parts)
        else:
            stored = data
        entry = struct.pack("<QQQI", 0, len(stored), len(data), int(compress)) + bytes(20)
        if compress:
            entry += struct.pack("<i", len(blocks))
            entry += b"".join(struct.pack("<QQ", *b) for b in blocks)
        entry += struct.pack("<BI", encrypted, 65536)
        out += entry + stored
        index += text(name) + struct.pack("<Q", offset) + entry[8:]
    end = struct.pack("<IIQQ", 0x5A6F12E1, 3, len(out), len(index)) + bytes(20)
    return out + index + end


NAME = "SwGame/Content/Localization/Game/en/Game.locres"
ROWS = [("a_cal", "Good catch.", "İyi yakaladın."),
        ("b_bode", "We got a fight ahead, Cal. I'm game if you are.", "Önümüzde dövüş var Cal."),
        ("c", "Save Game", "Oyunu Kaydet"), ("d", "Beep?", "Bip mi?"),
        ("e", "Hold {Attack} to strike.", "Vurmak için {Attack} basılı tut."),
        ("f", "Wait... what?", "Dur... ne?"), ("g", "You can't escape.", "Kaçamazsın."),
        ("h", "Survivors found here.", "Survivors found here.")]
USABLE = len(ROWS) - 2      # without the game marks and the text that stayed English


@pytest.fixture
def patch_path(tmp_path):
    path = tmp_path / "yama.pak"
    path.write_bytes(pak({"SwGame/Content/UI/Fonts/a.ufont": b"x" * 99, NAME: locres(ROWS)}))
    return path


def test_fingerprint_is_the_one_of_the_game_engine():
    assert fingerprint("Boop!") == 0xA9500D18
    assert fingerprint("Equipped") == 0xE28C58A1


# reading the file ------------------------------------------------------------
def test_texts_of_a_pak_file(patch_path):
    texts = read_patch(patch_path)
    assert texts[fingerprint("Good catch.")] == "İyi yakaladın."
    assert texts[fingerprint("Beep?")] == "Bip mi?"


def test_text_that_stayed_english_is_left_out(patch_path):
    assert fingerprint("Survivors found here.") not in read_patch(patch_path)


def test_texts_with_game_marks_are_left_out(patch_path):
    texts = read_patch(patch_path)
    assert fingerprint("Hold {Attack} to strike.") not in texts and len(texts) == USABLE


@pytest.mark.parametrize("version", [1, 2, 3])
def test_every_version_of_the_text_file(tmp_path, version):
    path = tmp_path / "Game.locres"
    path.write_bytes(locres(ROWS, version))
    assert read_patch(path)[fingerprint("Good catch.")] == "İyi yakaladın."


def test_pak_without_compression(tmp_path):
    path = tmp_path / "x.pak"
    path.write_bytes(pak({NAME: locres(ROWS)}, compress=False))
    assert len(read_patch(path)) == USABLE


def test_other_languages_in_the_pak_are_left_out(tmp_path):
    german = locres([(k, e, "Deutsch " + e) for k, e, _ in ROWS * 4])
    path = tmp_path / "x.pak"
    path.write_bytes(pak({"Localization/Game/tr/Game.locres": locres(ROWS),
                          "Localization/Game/de/Game.locres": german}))
    assert read_patch(path)[fingerprint("Good catch.")] == "İyi yakaladın."


@pytest.mark.parametrize("make", [
    lambda: b"", lambda: b"nonsense" * 50, lambda: locres(ROWS)[:60],
    lambda: pak({"a.txt": b"hello"}), lambda: pak({"x/Game.locres": b"broken"}),
    lambda: pak({NAME: locres(ROWS)}, encrypted=1),
    lambda: bytes(99) + struct.pack("<IIQQ", 0x5A6F12E1, 3, 2 ** 60, 2 ** 60) + bytes(20),
    lambda: locres(ROWS)[:17] + struct.pack("<q", 2 ** 40) + locres(ROWS)[25:],
    lambda: pak({"x/Game.locres": locres([("k", "Hello", "Hello")])})])
def test_files_that_do_not_fit_are_refused(tmp_path, make):
    path = tmp_path / "bad.pak"
    path.write_bytes(make())
    with pytest.raises(PatchError):
        read_patch(path)


def test_a_small_file_cannot_fill_the_memory(tmp_path, monkeypatch):
    monkeypatch.setattr(patch_file, "BIGGEST", 100_000)
    path = tmp_path / "bomb.pak"
    path.write_bytes(pak({"x/Game.locres": b"\0" * 5_000_000}))
    with pytest.raises(PatchError):
        read_patch(path)


@pytest.mark.parametrize("compress", [True, False])
def test_many_texts_files_cannot_fill_the_memory_together(tmp_path, monkeypatch, compress):
    one = locres(ROWS)
    monkeypatch.setattr(patch_file, "BIGGEST", 3 * len(one))
    path = tmp_path / "many.pak"
    path.write_bytes(pak({f"x/{i}/Game.locres": one for i in range(3)}, compress))
    assert len(read_patch(path)) == USABLE
    path.write_bytes(pak({f"x/{i}/Game.locres": one for i in range(4)}, compress))
    with pytest.raises(PatchError):
        read_patch(path)


def test_one_part_cannot_be_unpacked_again_and_again(tmp_path):
    one = pak({NAME: locres(ROWS)})
    start = struct.unpack_from("<Q", one, len(one) - 36)[0]
    entry = one[start + 18:-44]
    index = text("../../../") + struct.pack("<i", 500) + entry * 500
    path = tmp_path / "again.pak"
    path.write_bytes(one[:start] + index + struct.pack(
        "<IIQQ", 0x5A6F12E1, 3, start, len(index)) + bytes(20))
    with pytest.raises(PatchError):
        read_patch(path)


# finding -----------------------------------------------------------------------
@pytest.fixture
def texts():
    return PatchTexts({fingerprint(e): t for _, e, t in ROWS})


@pytest.mark.parametrize("seen, turkish", [
    ("Good catch.", "İyi yakaladın."), ("Beep?", "Bip mi?"),
    ("You can’t escape.", "Kaçamazsın."), ("Wait… what?", "Dur... ne?"),
    ("SAVE GAME", "OYUNU KAYDET"), ("  Good   catch. ", "İyi yakaladın."),
    ("— Good catch.", "İyi yakaladın."), ("- - Good catch.", "İyi yakaladın.")])
def test_text_as_the_game_shows_it(texts, seen, turkish):
    assert texts.find(seen)[0] == turkish


@pytest.mark.parametrize("seen, turkish", [
    ("Good catch,", "İyi yakaladın."), ("Good catch", "İyi yakaladın."),
    ("We got a fight ahead, Cal. I'm game If you are.", "Önümüzde dövüş var Cal."),
    ("We got a fight ahead. Cal. I'm game if you are.", "Önümüzde dövüş var Cal."),
    ("We got a fightahead, Cal. I'm game if you are.", "Önümüzde dövüş var Cal."),
    ("We got a fiqht ahead, Cal. I'm game if you are.", "Önümüzde dövüş var Cal.")])
def test_one_wrong_letter_does_not_matter(texts, seen, turkish):
    assert texts.find(seen)[0] == turkish


def test_the_right_english_comes_with_it(texts):
    assert texts.find("Good catch,") == ("İyi yakaladın.", "Good catch.")


def test_a_chance_hit_that_makes_no_english_is_refused():
    other = PatchTexts({fingerprint("Would not you mxnd this?"): "Yanlış"})
    assert other.find("Would not you mind this?") is None


def test_unknown_and_short_texts(texts):
    assert texts.find("Where is my lightsaber?") is None
    assert texts.find("Beep") is None       # too short to guess
    assert texts.find("") is None


def test_searching_is_quick(texts):
    started = time.perf_counter()
    for _ in range(20):
        texts.find("Nobody has ever said this sentence in any game, and nobody will say it now.")
    assert time.perf_counter() - started < 20 * 0.03


# with the game pack ------------------------------------------------------------
@pytest.fixture
def library(tmp_path):
    made = PackLibrary([tmp_path], TranslationCache(tmp_path / "c.db"), patches=tmp_path)
    made.save_patch("Jedi: Test", {fingerprint(e): t for _, e, t in ROWS[:4]})
    return made


def test_patch_answers_for_the_game(library):
    pack = library.load("Jedi: Test")
    assert pack.find("Good catch.") == "İyi yakaladın."
    assert pack.patched == 4
    assert library.load("Other").patched == 0
    assert "Jedi: Test" in library.games


def test_prepared_lines_come_before_the_patch():
    pack = GamePack({"game": "x", "lines": [["Good catch.", "Güzel yakaladın."]]},
                    patch=PatchTexts({fingerprint("Good catch."): "İyi yakaladın."}))
    assert pack.find("Good catch.") == "Güzel yakaladın."


def test_patch_comes_before_a_line_that_is_only_alike():
    pack = GamePack({"game": "x", "lines": [["Good catch, Cal, my friend.", "Uzun."]]},
                    patch=PatchTexts({fingerprint("Good catch, Cal, my friends."): "Yama."}))
    assert pack.find("Good catch, Cal, my friends.") == "Yama."


def test_found_lines_are_remembered_for_badly_read_texts(library):
    assert library.load("Jedi: Test").find("We got a fight ahead, Cal. I'm game if you are.")
    again = library.load("Jedi: Test")
    assert again.find("We gct a fght ahead, Cal. Im gme if you are.") == "Önümüzde dövüş var Cal."


@pytest.mark.parametrize("seen, turkish", [
    ("BODE • — Good catch.", "BODE: İyi yakaladın."),
    ("BOOE [*] — Good catch.", "BODE: İyi yakaladın."),
    ("STORMTRO •PER -v You can't escape.", "STORMTROOPER: Kaçamazsın."),
    ("CSF SERGEANT .6- You can't escape.", "Kaçamazsın."),
    ("CAL .-e You can't escape", "CAL: Kaçamazsın.")])
def test_badly_read_speaker_does_not_hide_the_talk(tmp_path, seen, turkish):
    texts = {fingerprint(e): t for _, e, t in ROWS}
    pack = GamePack({"game": "x", "names": ["Bode", "Cal", "Stormtrooper"]}, patch=PatchTexts(texts))
    assert pack.find(seen) == turkish


def test_short_talk_behind_a_badly_read_speaker():
    pack = GamePack({"game": "x", "names": ["Bode"]},
                    patch=PatchTexts({fingerprint("Dead end."): "Çıkmaz sokak."}))
    assert pack.find("BODE • — Dead end.") == "BODE: Çıkmaz sokak."
    assert pack.find("BODE • — Dead ena.") is None      # too short to guess


def test_capitals_of_the_talk_itself_are_kept():
    pack = GamePack({"game": "x", "names": ["Cal"]},
                    patch=PatchTexts({fingerprint("I am ready for it."): "Hazırım."}))
    assert pack.find("CAL • — I am ready for it.") == "CAL: Hazırım."


def test_second_patch_adds_to_the_first(library):
    library.save_patch("Jedi: Test", {fingerprint("Copy that."): "Anlaşıldı."})
    assert library.load("Jedi: Test").find("Copy that.") == "Anlaşıldı."
    assert library.load("Jedi: Test").find("Good catch.") == "İyi yakaladın."


def test_a_damaged_patch_shelf_does_not_stop_the_game(library, tmp_path):
    next(tmp_path.glob("*.yama")).write_text("{broken", encoding="utf-8")
    assert library.load("Jedi: Test").patched == 0


@pytest.mark.parametrize("seen, speaker, body", [
    ("STORMTROOPER -- Any sign of the Jedi?", "STORMTROOPER", "Any sign of the Jedi?"),
    ("BODE --Agreed.", "BODE", "Agreed."), ("BODE - - Weapons free.", "BODE", "Weapons free."),
    ("BODE - Copy that.", "BODE", "Copy that.")])
def test_speaker_before_one_or_two_dashes(seen, speaker, body):
    assert split_speaker(seen) == (speaker, body)
