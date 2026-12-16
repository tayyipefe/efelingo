# SPDX-License-Identifier: AGPL-3.0-only
import pytest

from altyazitr.answer_check import problem


@pytest.mark.parametrize("english, turkish", [
    ("Grab the crate.", "Sandığı al."),
    ("Kratos: We must go.", "Kratos: Gitmeliyiz."),
    ("Press [X] to open the door.", "Kapıyı açmak için [X] tuşuna bas."),
    ("OK", "Tamam"),
    ("Atreus", "Atreus"),                       # a name alone stays a name
    ("Level 12", "Seviye 12"),
    # good lines of the Jedi Survivor pack that an earlier rule refused
    ("JEDI KNIGHT", "JEDI ŞÖVALYESİ"),
    ("LEVEL 2046", "2046. KAT"),
    ("SKILL LEARNED: LUNGING STRIKE", "YETENEK ÖĞRENİLDİ: HAMLELİ VURUŞ"),
    ("Quality: Highest resolution output", "Kalite: En yüksek çözünürlük"),
])
def test_good_answers_pass(english, turkish):
    assert problem(turkish, english) is None


def test_a_copy_of_the_english_is_no_translation():
    assert problem("We need to find the boat.", "We need to find the boat.") == "aynı"


def test_mostly_english_answer_is_no_translation():
    assert problem("We need to find the tekne quickly.", "We need to find the boat quickly.") == "İngilizce"


@pytest.mark.parametrize("turkish", [
    "Üzgünüm, bu metni çeviremem.",
    "I cannot translate this text.",
    "Çeviri: Sandığı al.",
    "İşte çevirisi: Sandığı al.",
    "As an AI language model, I can't help.",
])
def test_a_message_of_the_model_is_no_translation(turkish):
    assert problem(turkish, "Grab the crate.") == "model"


def test_a_lost_button_is_a_wrong_answer():
    assert problem("Kapıyı açmak için bas.", "Press [X] to open the door.") == "düğme"


def test_a_name_with_turkish_letters_is_still_the_name():
    assert problem("SENATÖR SEJAN", "SENATOR SEJAN", names=["Senator Sejan"]) is None
    assert problem("CAL'I ÖZELLEŞTİR", "CUSTOMIZE CAL", names=["Cal"]) is None


def test_a_translated_name_is_a_wrong_answer():
    assert problem("Kratos: Gitmeliyiz.", "Kratos: We must go.", names=["Kratos"]) is None
    assert problem("Kartal: Gitmeliyiz.", "Kratos: We must go.", names=["Kratos"]) == "isim"


def test_a_stuttering_answer_is_a_wrong_answer():
    assert problem("Git git git git git.", "Go now.") == "tekrar"


def test_garbled_answer_is_a_wrong_answer():
    assert problem("#@%& ¤¤ ~~~ |||", "Grab the crate.") == "bozuk"


def test_far_too_many_lines_is_a_wrong_answer():
    assert problem("Bir\nİki\nÜç\nDört\nBeş", "One line only.") == "satır"


def test_empty_answer_is_a_wrong_answer():
    assert problem("  ", "Grab the crate.") == "boş"


def test_no_line_of_the_shipped_packs_is_refused():
    """The packs hold checked translations: the rules must let every one of them through."""
    import json
    from pathlib import Path
    from altyazitr.packs import GamePack
    refused = []
    for path in (Path(__file__).resolve().parents[1] / "packs").glob("*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        names = GamePack(data).names
        for line in data.get("lines", []):
            english, turkish = (line.get("en"), line.get("tr")) if isinstance(line, dict) else line[:2]
            if english and turkish and problem(turkish, english, names):
                refused.append((path.stem, english, problem(turkish, english, names)))
    assert refused == []
