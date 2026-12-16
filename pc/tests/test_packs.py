"""Game packs: texts that are known before the game shows them."""
import json

import pytest

from altyazitr.cache import TranslationCache
from altyazitr.packs import GamePack, PackLibrary, read_text_file
from altyazitr.translation import Translation, TranslationService, build_prompt

LINES = [("Elrond: Strange, for Orcs to come so close to our borders.", "Elrond: Orkların sınırımıza bu kadar yaklaşması tuhaf."),
         ("Elrond: Something, or someone, has drawn them near.", "Elrond: Onları bir şey ya da biri buraya çekmiş."),
         ("Thorin: Our business is no concern of Elves.", "Thorin: İşimiz Elfleri ilgilendirmez."),
         ("Press any button", "Herhangi bir düğmeye bas"), ("Extra Characters", "Ek Karakterler"),
         ("Level 12 reached", "12. seviyeye ulaşıldı"), ("Collect 5 bricks for the bridge", "Köprü için 5 tuğla topla"),
         ("I could not help overhearing one of our guests mention a food called chips, and I was curious to try them for myself.",
          "Konuklarımızdan birinin cips diye bir yiyecekten söz ettiğine kulak misafiri oldum, denemek istedim."),
         ("Supposedly they grow somewhere in the High Fells.", "Söylenene göre Yüksek Yaylalar'da bir yerde yetişiyorlarmış.")]


@pytest.fixture
def pack():
    return GamePack({"game": "Deneme", "lines": LINES})


@pytest.mark.parametrize("read, number", [
    ("Elnonö: Strange, Forz Orcs Co come so close Co our borzöeræs.", 0),   # really read by OCR
    ("Elreonö: SC range, Vora Orcs Co come so close Co oura boraöens.", 0),
    ("Elronö: Something, orz someone, has öræawn Chern near.", 1),
    ("El aonö.• Something, on someone, has ör2åcop them near", 1),
    ("Tho rain: ()ur2 business is no concern o V Eloes.", 2),
    ("press any button", 3), ("Praess an cy bat (on", 3), ("Extra Characters", 4)])
def test_misread_text_finds_its_line(pack, read, number):
    assert pack.find(read) == LINES[number][1]


@pytest.mark.parametrize("read", [
    "Gandalf: For goodness sake! Thorin, show him the map!", "Elrond: Gandalf!", "Press", "button", "",
    "Extra", "Level 13 reached", "Collect 7 bricks for the bridge", "Uzaktan Oynama bağlandı.",
    "Could you help me?", "Talk to the blacksmith", "Something"])
def test_other_texts_find_nothing(pack, read):
    assert pack.find(read) is None


def test_part_of_a_long_line_shows_the_whole_line(pack):
    assert pack.find("I coulön'C help ooenheaning one of our guests mention a Cooö") == LINES[7][1]


def test_window_over_two_lines_shows_both(pack):
    read = "and I was curious to try them for myself. Supposedly they grow somewhere in the High Fells."
    assert pack.find(read) == f"{LINES[7][1]} {LINES[8][1]}"


def test_two_lines_that_look_alike_are_not_guessed():
    pack = GamePack({"game": "x", "lines": [("Take the left path to the old tower", "Soldan git"),
                                            ("Take the last path to the old tower", "Son yoldan git")]})
    assert pack.find("Take the le5t path to the old towen") in ("Soldan git", None)
    assert pack.find("Take the lxxt path to the old tower") is None


def test_learned_line_is_found_again(pack):
    pack.learn("Might I ask for your assistance?", "Yardımınızı isteyebilir miyim?")
    assert pack.find("Might I ask Vora you r assistance?") == "Yardımınızı isteyebilir miyim?"


@pytest.mark.parametrize("source, turkish", [("ness", "Irmak"), ("", "x"), ("New Game", ""), ("Xqz vrt", "a")])
def test_rubbish_is_not_learned(pack, source, turkish):
    before = len(pack)
    pack.learn(source, turkish)
    assert len(pack) == before


def test_library_reads_shipped_and_own_packs(tmp_path):
    shipped, own = tmp_path / "shipped", tmp_path / "own"
    shipped.mkdir()
    own.mkdir()
    (shipped / "a.json").write_text(json.dumps({"game": "Oyun A", "names": ["Bilbo"], "terms": {"Shire": "Shire"},
                                                "lines": [["Back", "Geri"]]}), encoding="utf-8")
    (own / "b.json").write_text(json.dumps({"game": "Oyun B"}), encoding="utf-8")
    (own / "broken.json").write_text("{", encoding="utf-8")
    cache = TranslationCache(tmp_path / "c.db")
    library = PackLibrary([shipped, own], cache)
    assert library.games == ["Oyun A", "Oyun B"]
    pack = library.load("Oyun A")
    assert (pack.names, pack.terms, len(pack)) == (["Bilbo"], {"Shire": "Shire"}, 1)
    assert len(library.load("")) == 0
    cache.close()


def test_learned_lines_survive_a_restart(tmp_path):
    cache = TranslationCache(tmp_path / "c.db")
    PackLibrary([], cache).load("Oyun").learn("Might I ask for your assistance?", "Yardım eder misiniz?")
    cache.close()
    cache = TranslationCache(tmp_path / "c.db")
    again = PackLibrary([], cache).load("Oyun")
    assert again.find("Might I ask for your assistance?") == "Yardım eder misiniz?"
    assert len(PackLibrary([], cache).load("Başka Oyun")) == 0
    cache.close()


# translating with a pack -----------------------------------------------------
class Engine:
    def __init__(self):
        self.pictures = []

    def read_many(self, pictures, context=()):
        self.pictures += pictures
        return [("Might I ask for your assistance?", "Yardımınızı isteyebilir miyim?") for _ in pictures]

    def translate(self, text, context=()):
        return "G " + text


def test_known_text_needs_no_question_and_new_text_is_learned(tmp_path, pack):
    cache, engine = TranslationCache(tmp_path / "c.db"), Engine()
    service = TranslationService(engine, Engine(), cache, "x", pictures=True, pack=pack)
    assert service.known("Elronö: Something, orz someone, has öræawn Chern near.") == LINES[1][1]
    assert service.read_many([b"p"], ["Elronö: Something, orz someone, has öræawn"])[0].text == LINES[1][1]
    assert engine.pictures == []
    service.read_many([b"p"], ["M i $JhC I ask For you r ossisconc:e?"])
    assert service.known("Might I ask Vora you r assistance?") == "Yardımınızı isteyebilir miyim?"
    cache.close()


def test_pack_terms_reach_the_prompt():
    prompt = build_prompt("Deneme", ["Bilbo"], "doğal", {"Rivendell": "Ayrıkvadi"}, "Masal havası var.")
    assert "Rivendell = Ayrıkvadi" in prompt and "Masal havası var." in prompt


# adding texts from a file ----------------------------------------------------
def test_plain_text_file(tmp_path):
    path = tmp_path / "a.txt"
    path.write_text("Hello there.\n\n  Come with me!  \nHello there.\n123\n", encoding="utf-8")
    assert read_text_file(path) == [("Hello there.", ""), ("Come with me!", "")]


def test_subtitle_file(tmp_path):
    path = tmp_path / "a.srt"
    path.write_text("1\n00:00:01,000 --> 00:00:02,000\nI could not help\noverhearing <i>you</i>.\n\n"
                    "2\n00:00:03,000 --> 00:00:04,000\nRun!\n", encoding="utf-8-sig")
    assert read_text_file(path) == [("I could not help overhearing you.", ""), ("Run!", "")]


def test_table_with_translations(tmp_path):
    path = tmp_path / "a.csv"
    path.write_text("New Game;Yeni Oyun\nOptions;Seçenekler\n", encoding="utf-8")
    assert read_text_file(path) == [("New Game", "Yeni Oyun"), ("Options", "Seçenekler")]


def test_json_lists_and_maps(tmp_path):
    path = tmp_path / "a.json"
    path.write_text('{"New Game": "Yeni Oyun", "Options": ""}', encoding="utf-8")
    assert read_text_file(path) == [("New Game", "Yeni Oyun"), ("Options", "")]
    path.write_text('["Run now!", ["Back off", "Geri çekil"]]', encoding="utf-8")
    assert read_text_file(path) == [("Run now!", ""), ("Back off", "Geri çekil")]


def test_old_turkish_windows_encoding(tmp_path):
    path = tmp_path / "a.csv"
    path.write_bytes("Options;Seçenekler, ığüş\n".encode("cp1254"))
    assert read_text_file(path) == [("Options", "Seçenekler, ığüş")]
