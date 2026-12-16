# SPDX-License-Identifier: AGPL-3.0-only
import json

from altyazitr.measure import Stages


def test_each_stage_gets_its_median_and_slow_end():
    stages = Stages()
    for ms in (10, 20, 30, 40, 1000):
        stages.add("okuma", ms)
    found = stages.summary()["okuma"]
    assert found["kaç"] == 5 and found["orta_ms"] == 30 and found["yavaş_ms"] == 1000


def test_only_the_newest_times_are_kept():
    stages = Stages(most=3)
    for ms in (900, 900, 1, 2, 3):
        stages.add("çeviri", ms)
    assert stages.summary()["çeviri"]["orta_ms"] == 2


def test_engines_are_counted_and_the_memory_share_is_given():
    stages = Stages()
    for engine in ("Bellek", "Bellek", "Paket", "Gemini"):
        stages.count(engine)
    assert stages.summary()["motorlar"] == {"Bellek": 2, "Paket": 1, "Gemini": 1}
    assert stages.summary()["hazır_oranı"] == 0.75     # memory and pack need no question


def test_saved_file_holds_numbers_and_no_text(tmp_path):
    stages = Stages()
    stages.add("okuma", 12.5)
    stages.count("Gemini")
    path = tmp_path / "olcumler.json"
    stages.save(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["okuma"]["kaç"] == 1 and "tarih" in data
    assert "Grab" not in path.read_text(encoding="utf-8")


def test_an_empty_measurement_says_so():
    assert Stages().line() == "Henüz ölçüm yok."


def test_the_line_for_the_player_is_short_and_plain():
    stages = Stages()
    stages.add("okuma", 40)
    stages.add("çeviri", 600)
    stages.count("Bellek")
    stages.count("Gemini")
    assert stages.line() == "Okuma 40 ms, çeviri 600 ms; hazır cevap %50."
