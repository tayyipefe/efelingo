import json

import pytest

from altyazitr.settings import PRESET_REGIONS, Settings


@pytest.fixture
def settings(tmp_path):
    return Settings.load(tmp_path / "settings.json")


def test_new_profile_becomes_active(settings):
    settings.add_profile("Ghost of Tsushima")
    assert settings.profile["game"] == "Ghost of Tsushima"


def test_profiles_do_not_share_values(settings):
    settings.add_profile("A")
    settings.profile["region"][0] = 0.33
    settings.add_profile("B")
    assert settings.profile["region"][0] != 0.33


def test_new_profile_has_no_other_games_names_or_fixes(settings):
    settings.add_profile("A")
    assert settings.profile["names"] == [] and settings.profile["ocr_fixes"] == []


def test_same_name_is_numbered(settings):
    settings.add_profile("A")
    settings.add_profile("A")
    assert [p["game"] for p in settings.data["profiles"]][-2:] == ["A", "A (2)"]


def test_empty_name_is_refused(settings):
    with pytest.raises(ValueError):
        settings.add_profile("   ")


def test_removing_the_active_profile_picks_another(settings):
    settings.add_profile("A")
    settings.remove_profile("A")
    assert settings.profile["game"] == "Her oyun"


def test_old_profile_gets_the_new_options(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"active_profile": "X", "profiles": [
        {"game": "X", "region": [0, 0.5, 1, 1], "font_size": 44}]}), encoding="utf-8")
    settings = Settings.load(path)
    settings.select_profile("X")
    profile = settings.profile
    assert (profile["font_size"], profile["region"]) == (44, [0, 0.5, 1, 1])
    assert profile["mode"] == "above" and profile["background"] == "auto"


def test_switching_changes_region_and_look(settings):
    settings.add_profile("A")
    settings.profile.update(mode="cover", region=[0, 0.6, 1, 0.9])
    settings.select_profile("LEGO The Hobbit")
    assert settings.profile["mode"] == "full"
    settings.select_profile("A")
    assert settings.profile["mode"] == "cover" and settings.profile["region"] == [0, 0.6, 1, 0.9]


def test_preset_regions_are_valid():
    for left, top, right, bottom in PRESET_REGIONS.values():
        assert 0 <= left < right <= 1 and 0 <= top < bottom <= 1


def test_general_profile_is_active_on_a_new_computer(settings):
    assert settings.profile["game"] == "Her oyun"
    assert settings.profile["mode"] == "full"


def test_old_settings_get_the_general_profile_once(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"active_profile": "X", "profiles": [{"game": "X"}]}),
                    encoding="utf-8")
    settings = Settings.load(path)
    assert settings.profile["game"] == "Her oyun"
    settings.select_profile("X")
    settings.save()
    assert Settings.load(path).profile["game"] == "X"


def test_general_profile_cannot_be_removed(settings):
    settings.remove_profile("Her oyun")
    assert "Her oyun" in settings.profile_names


def test_reading_from_pictures_is_on_by_default_also_for_old_settings(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text('{"gemini_key": "x"}', encoding="utf-8")
    assert Settings.load(path).data["read_pictures"] is True


def test_questions_per_minute_start_at_the_free_limit(tmp_path):
    assert Settings.load(tmp_path / "settings.json").data["requests_per_minute"] == 15


def test_old_settings_get_new_choices_for_the_television(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"tv": {"address": "192.168.1.20", "send": True}}), encoding="utf-8")
    tv = Settings.load(path).data["tv"]
    assert tv["address"] == "192.168.1.20" and tv["send"] is True
    assert tv["code"] == "" and tv["port"] == 8765


def test_broken_settings_of_the_television_are_started_anew(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"tv": None}), encoding="utf-8")
    assert Settings.load(path).data["tv"]["send"] is False
