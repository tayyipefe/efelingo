import json

import pytest

from altyazitr.cache import TranslationCache
from altyazitr.settings import Settings
from altyazitr.translation import (BadKeyError, QuotaError, ServerBusyError, TranslationService,
                                   build_prompt)


class FakeEngine:
    """Hand-written engine: answers from a script so no network is needed."""

    def __init__(self, prefix="TR ", error=None):
        self.prefix, self.error, self.calls = prefix, error, []

    def translate(self, text):
        self.calls.append(text)
        if self.error:
            raise self.error
        return self.prefix + text


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


@pytest.fixture
def cache(tmp_path):
    cache = TranslationCache(tmp_path / "cache.db")
    yield cache
    cache.close()


def test_main_engine_is_used_first(cache):
    online, offline = FakeEngine("G "), FakeEngine("A ")
    result = TranslationService(online, offline, cache).translate("Hello there.")
    assert (result.text, result.offline) == ("G Hello there.", False)
    assert offline.calls == []


def test_repeated_line_comes_from_the_cache(cache):
    online = FakeEngine("G ")
    service = TranslationService(online, FakeEngine(), cache)
    service.translate("Hello there.")
    result = service.translate("hello  there.")
    assert result.cached is True
    assert len(online.calls) == 1


def test_cache_survives_a_restart(tmp_path):
    path = tmp_path / "cache.db"
    first = TranslationCache(path)
    first.put("hobbit", "Hello.", "Merhaba.")
    first.close()
    second = TranslationCache(path)
    assert second.get("hobbit", "Hello.") == "Merhaba."
    second.close()


def test_games_do_not_share_cached_lines(cache):
    cache.put("hobbit", "Hello.", "Merhaba.")
    assert cache.get("gta", "Hello.") is None


def test_offline_engine_takes_over_on_error(cache):
    service = TranslationService(FakeEngine(error=OSError("no net")), FakeEngine("A "), cache)
    result = service.translate("Hello there.")
    assert (result.text, result.offline) == ("A Hello there.", True)


def test_offline_result_is_not_cached(cache):
    service = TranslationService(FakeEngine(error=OSError()), FakeEngine("A "), cache)
    service.translate("Hello there.")
    assert cache.get("", "Hello there.") is None


def test_failing_engine_is_not_retried_during_the_pause(cache):
    clock, online = Clock(), FakeEngine(error=OSError())
    service = TranslationService(online, FakeEngine("A "), cache, clock=clock)
    service.translate("One line.")
    service.translate("Two lines.")
    assert len(online.calls) == 1
    clock.now = 16
    service.translate("Three lines.")
    assert len(online.calls) == 2


def test_quota_error_pauses_longer(cache):
    clock, online = Clock(), FakeEngine(error=QuotaError("429"))
    service = TranslationService(online, FakeEngine("A "), cache, clock=clock)
    service.translate("One line.")
    clock.now = 16
    service.translate("Two lines.")
    assert len(online.calls) == 1
    clock.now = 61
    service.translate("Three lines.")
    assert len(online.calls) == 2


def test_without_a_key_the_offline_engine_is_used(cache):
    result = TranslationService(None, FakeEngine("A "), cache).translate("Hello there.")
    assert (result.text, result.offline) == ("A Hello there.", True)


def test_offline_engine_never_translates_the_speaker_name(cache):
    offline = FakeEngine("A ")
    result = TranslationService(None, offline, cache).translate("Elrond: Come here.")
    assert offline.calls == ["Come here."]
    assert result.text == "Elrond: A Come here."


def test_no_engine_at_all_gives_no_text(cache):
    result = TranslationService(None, FakeEngine(error=RuntimeError()), cache).translate("Hi all.")
    assert result.text == ""


def test_empty_answer_counts_as_failure(cache):
    online = FakeEngine()
    online.translate = lambda text: "  "
    result = TranslationService(online, FakeEngine("A "), cache).translate("Hello there.")
    assert result.offline is True


def test_prompt_names_the_game_and_the_protected_names():
    prompt = build_prompt("LEGO The Hobbit", ["Gandalf", "Thorin"], "samimi")
    for part in ("LEGO The Hobbit", "Gandalf", "Thorin", "samimi"):
        assert part in prompt


def test_missing_settings_file_gives_defaults(tmp_path):
    settings = Settings.load(tmp_path / "settings.json")
    assert settings.profile["region"] == [0.0, 0.0, 1.0, 1.0]
    assert settings.gemini_key == ""


def test_settings_survive_save_and_load(tmp_path):
    path = tmp_path / "settings.json"
    settings = Settings.load(path)
    settings.data["gemini_key"] = "k"
    settings.save()
    assert Settings.load(path).gemini_key == "k"


def test_old_settings_file_is_completed_with_new_defaults(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"gemini_key": "k"}), encoding="utf-8")
    settings = Settings.load(path)
    assert settings.gemini_key == "k"
    assert settings.data["gemini_model"]


def test_broken_settings_file_is_kept_aside(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("{broken", encoding="utf-8")
    assert Settings.load(path).gemini_key == ""
    assert (tmp_path / "settings.bozuk.json").read_text(encoding="utf-8") == "{broken"


def test_rejected_key_is_reported_once(cache):
    problems = []
    service = TranslationService(FakeEngine(error=BadKeyError()), FakeEngine("A "), cache,
                                 on_problem=problems.append)
    service.translate("One line.")
    service.translate("Two lines.")
    assert problems == ["Gemini anahtarı kabul edilmedi"]


def test_rejected_key_is_not_tried_again(cache):
    clock, online = Clock(), FakeEngine(error=BadKeyError())
    service = TranslationService(online, FakeEngine("A "), cache, clock=clock)
    service.translate("One line.")
    clock.now = 10_000
    service.translate("Two lines.")
    assert len(online.calls) == 1


def test_busy_server_is_tried_again_soon(cache):
    clock, online = Clock(), FakeEngine(error=ServerBusyError())
    service = TranslationService(online, FakeEngine("A "), cache, clock=clock)
    service.translate("One line.")
    clock.now = 6
    service.translate("Two lines.")
    assert len(online.calls) == 2


class ManyEngine(FakeEngine):
    def translate_many(self, texts):
        self.calls.append(list(texts))
        if self.error:
            raise self.error
        return [self.prefix + t for t in texts]


def test_many_texts_go_in_one_request(cache):
    online = ManyEngine("G ")
    results = TranslationService(online, FakeEngine(), cache).translate_many(["One.", "Two."])
    assert [r.text for r in results] == ["G One.", "G Two."]
    assert online.calls == [["One.", "Two."]]


def test_only_unknown_texts_are_sent(cache):
    cache.put("", "One.", "Bir.")
    online = ManyEngine("G ")
    results = TranslationService(online, FakeEngine(), cache).translate_many(["One.", "Two."])
    assert [r.text for r in results] == ["Bir.", "G Two."]
    assert online.calls == [["Two."]]


def test_wrong_number_of_answers_falls_back(cache):
    online = ManyEngine("G ")
    online.translate_many = lambda texts: ["tek cevap"]
    results = TranslationService(online, FakeEngine("A "), cache).translate_many(["One.", "Two."])
    assert [r.text for r in results] == ["A One.", "A Two."]
    assert cache.get("", "One.") is None


def test_many_texts_use_the_offline_engine_on_error(cache):
    service = TranslationService(ManyEngine(error=OSError()), FakeEngine("A "), cache)
    results = service.translate_many(["One.", "Two."])
    assert [(r.text, r.offline) for r in results] == [("A One.", True), ("A Two.", True)]


def test_no_texts_send_nothing(cache):
    online = ManyEngine()
    assert TranslationService(online, FakeEngine(), cache).translate_many([]) == []
    assert online.calls == []


def test_bad_answer_does_not_pause_the_main_engine(cache):
    online = ManyEngine("G ")
    online.translate_many = lambda texts: ["tek"] if len(texts) > 1 else ["G " + texts[0]]
    service = TranslationService(online, FakeEngine("A "), cache)
    assert service.translate_many(["One.", "Two."])[0].offline is True
    assert service.translate_many(["Three."])[0].text == "G Three."


def test_slow_answer_pauses_only_shortly(cache):
    clock, online = Clock(), FakeEngine(error=TimeoutError())
    service = TranslationService(online, FakeEngine("A "), cache, clock=clock)
    service.translate("One line.")
    assert service.online_ready() is False
    clock.now = 6
    assert service.online_ready() is True


@pytest.mark.parametrize("answer", ["Con Con Con Con", "ha ha ha ha ha"])
def test_stuttering_offline_answer_is_dropped(cache, answer):
    offline = FakeEngine()
    offline.translate = lambda text: answer
    assert TranslationService(None, offline, cache).translate("Con").text == ""
