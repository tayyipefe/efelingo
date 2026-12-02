"""One list of games: a game brings its pack, its look and its place together."""
import json

import pytest

from altyazitr.settings import Settings


@pytest.fixture
def settings(tmp_path):
    return Settings.load(tmp_path / "settings.json")


def old_file(tmp_path, **data):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return Settings.load(path)


def test_opening_a_new_game_keeps_the_look(settings):
    settings.profile.update(name_color="#9be36b", language="english_first", scale=1.2,
                            own_place=[0.3, 0.2])
    settings.open_game("Ghost of Tsushima")
    profile = settings.profile
    assert profile["game"] == "Ghost of Tsushima"
    assert (profile["name_color"], profile["language"], profile["scale"]) == (
        "#9be36b", "english_first", 1.2)


def test_games_do_not_share_lists(settings):
    settings.open_game("A")
    settings.profile["own_place"][0] = 0.9
    settings.open_game("B")
    settings.profile["own_place"][0] = 0.1
    settings.open_game("A")
    assert settings.profile["own_place"][0] == 0.9


def test_new_game_reads_the_whole_screen(settings):
    settings.profile.update(mode="cover", region=[0, 0.6, 1, 0.9])
    settings.open_game("A")
    assert settings.profile["mode"] == "full" and settings.profile["region"] == [0, 0, 1, 1]


def test_opening_a_known_game_changes_nothing_in_it(settings):
    settings.open_game("A")
    settings.profile["scale"] = 1.4
    settings.open_game("Her oyun")
    settings.open_game("A")
    assert settings.profile["scale"] == 1.4
    assert settings.profile_names.count("A") == 1


def test_hobbit_reads_the_whole_screen_on_a_new_computer(settings):
    settings.open_game("LEGO The Hobbit")
    assert settings.profile["mode"] == "full" and "Gandalf" in settings.profile["names"]


# settings of the older version ------------------------------------------------
def test_old_pack_becomes_the_game(tmp_path):
    settings = old_file(tmp_path, pack="Star Wars Jedi: Survivor", active_profile="Her oyun",
                        gemini_key="k", profiles=[{"game": "Her oyun", "mode": "full",
                                                   "region": [0, 0, 1, 1], "names": ["Efe"],
                                                   "name_color": "#7fd1ff"}])
    assert settings.profile["game"] == "Star Wars Jedi: Survivor"
    assert settings.profile["name_color"] == "#7fd1ff" and settings.profile["names"] == ["Efe"]
    assert settings.profile["mode"] == "full" and settings.gemini_key == "k"
    assert "pack" not in settings.data and "Her oyun" in settings.profile_names


def test_moving_over_happens_only_once(tmp_path):
    settings = old_file(tmp_path, pack="Jedi", active_profile="Her oyun",
                        profiles=[{"game": "Her oyun", "mode": "full"}])
    settings.open_game("Her oyun")
    settings.save()
    assert Settings.load(tmp_path / "settings.json").profile["game"] == "Her oyun"


def test_old_settings_without_a_pack_stay_at_their_game(tmp_path):
    settings = old_file(tmp_path, pack="", active_profile="Her oyun",
                        profiles=[{"game": "Her oyun", "mode": "full"}])
    assert settings.profile["game"] == "Her oyun"


def test_untouched_hobbit_profile_reads_the_whole_screen_now(tmp_path):
    settings = old_file(tmp_path, pack="", active_profile="Her oyun", profiles=[
        {"game": "Her oyun", "mode": "full"},
        {"game": "LEGO The Hobbit", "mode": "above", "region": [0.10, 0.75, 0.90, 0.96]}])
    settings.open_game("LEGO The Hobbit")
    assert settings.profile["mode"] == "full" and settings.profile["region"] == [0, 0, 1, 1]


def test_hobbit_profile_the_player_changed_stays(tmp_path):
    settings = old_file(tmp_path, pack="", active_profile="Her oyun", profiles=[
        {"game": "Her oyun", "mode": "full"},
        {"game": "LEGO The Hobbit", "mode": "above", "region": [0.2, 0.6, 0.8, 0.9]}])
    settings.open_game("LEGO The Hobbit")
    assert settings.profile["mode"] == "above" and settings.profile["region"][0] == 0.2


def test_hidden_names_start_empty(settings):
    assert settings.data["private"] == []


def test_local_model_has_a_default(settings):
    assert settings.data["local_model"] == "qwen3.5:9b"
