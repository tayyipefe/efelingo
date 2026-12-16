import json

import pytest

from altyazitr.cache import TranslationCache
from altyazitr.settings import Settings
from altyazitr.translation import (BadKeyError, Budget, NoCreditError, QuotaError, ServerBusyError,
                                   TranslationService, build_prompt)


class FakeEngine:
    """Hand-written engine: answers from a script so no network is needed."""

    def __init__(self, prefix="TR ", error=None):
        self.prefix, self.error, self.calls = prefix, error, []

    def translate(self, text, context=()):
        self.calls.append(text)
        if self.error:
            raise self.error
        return self.prefix + text


class TurkishEngine(FakeEngine):
    """Answers in Turkish, as Gemini does: the English given back is no translation any more."""

    def __init__(self, answer="Sandığı al."):
        super().__init__()
        self.answer = answer

    def translate(self, text, context=()):
        self.calls.append(text)
        return self.answer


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
    online, offline = TurkishEngine(), FakeEngine("A ")
    result = TranslationService(online, offline, cache).translate("Grab the crate.")
    assert (result.text, result.offline) == ("Sandığı al.", False)
    assert offline.calls == []


def test_repeated_line_comes_from_the_cache(cache):
    online = TurkishEngine()
    service = TranslationService(online, FakeEngine(), cache)
    service.translate("Grab the crate.")
    result = service.translate("grab  the crate.")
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
    result = service.translate("Grab the crate.")
    assert (result.text, result.offline) == ("A Grab the crate.", True)


def test_offline_result_is_not_cached(cache):
    service = TranslationService(FakeEngine(error=OSError()), FakeEngine("A "), cache)
    service.translate("Grab the crate.")
    assert cache.get("", "Grab the crate.") is None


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
    result = TranslationService(None, FakeEngine("A "), cache).translate("Grab the crate.")
    assert (result.text, result.offline) == ("A Grab the crate.", True)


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
    result = TranslationService(online, FakeEngine("A "), cache).translate("Grab the crate.")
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


def test_account_without_credit_is_tried_rarely_and_reported_once():
    problems, clock = [], Clock()
    service = TranslationService(FakeEngine(error=NoCreditError()), FakeEngine(), NoCache(),
                                 clock=clock, on_problem=problems.append)
    for i in range(3):
        service.translate(f"Line {i}")
        assert service.offline_for() >= 900
        clock.now += service.offline_for() + 1
    assert len(problems) == 1 and "kredi" in problems[0]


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
    online.translate_many = lambda texts: ["tek"] if len(texts) > 1 else ["Üç."]
    service = TranslationService(online, FakeEngine("A "), cache)
    assert service.translate_many(["One.", "Two."])[0].offline is True
    assert service.translate_many(["Three."])[0].text == "Üç."


def test_two_slow_answers_pause_only_shortly(cache):
    clock, online = Clock(), FakeEngine(error=TimeoutError())
    service = TranslationService(online, FakeEngine("A "), cache, clock=clock)
    service.translate("One line.")
    service.translate("Another line.")
    assert service.online_ready() is False
    clock.now = 6
    assert service.online_ready() is True


@pytest.mark.parametrize("answer", ["Con Con Con Con", "ha ha ha ha ha"])
def test_stuttering_offline_answer_is_dropped(cache, answer):
    offline = FakeEngine()
    offline.translate = lambda text: answer
    assert TranslationService(None, offline, cache).translate("Con").text == ""


class PictureEngine(FakeEngine):
    """Answers pictures from a script: picture bytes -> (read text, Turkish)."""

    def __init__(self, script, error=None):
        super().__init__(error=error)
        self.script = script

    def read_many(self, pictures, context=()):
        self.calls.append(list(pictures))
        if self.error:
            raise self.error
        return [self.script[p] for p in pictures]


ROUGH = "Elnonö: Strange, Forz Orcs Co come"
RIGHT = ("Elrond: Strange, for Orcs to come", "Elrond: Orkların gelmesi tuhaf")


def test_picture_is_read_and_translated(cache):
    service = TranslationService(PictureEngine({b"p": RIGHT}), FakeEngine(), cache)
    result = service.read_many([b"p"], [ROUGH])[0]
    assert (result.text, result.source, result.offline) == (RIGHT[1], RIGHT[0], False)


def test_same_reading_of_a_long_text_is_not_sent_twice(cache):
    online = PictureEngine({b"p": RIGHT})
    service = TranslationService(online, FakeEngine(), cache)
    service.read_many([b"p"], [ROUGH])
    result = service.read_many([b"p"], [ROUGH])[0]
    assert (result.text, result.cached) == (RIGHT[1], True)
    assert len(online.calls) == 1


def test_short_rough_reading_is_never_reused(cache):
    online = PictureEngine({b"p": ("I see.", "Anlıyorum."), b"q": ("I need.", "İhtiyacım var.")})
    service = TranslationService(online, FakeEngine(), cache)
    service.read_many([b"p"], ["I rees."])
    assert service.read_many([b"q"], ["I rees."])[0].text == "İhtiyacım var."


def test_only_unknown_pictures_are_sent(cache):
    online = PictureEngine({b"p": RIGHT, b"q": ("New Game", "Yeni Oyun")})
    service = TranslationService(online, FakeEngine(), cache)
    service.read_many([b"p"], [ROUGH])
    results = service.read_many([b"p", b"q"], [ROUGH, "Nem Game"])
    assert [r.text for r in results] == [RIGHT[1], "Yeni Oyun"]
    assert online.calls[-1] == [b"q"]


def test_old_translations_of_misread_text_are_not_used_for_pictures(cache):
    cache.put("", ROUGH, "Elnonö: Garip, Forz Orklar Co gel")
    service = TranslationService(PictureEngine({b"p": RIGHT}), FakeEngine(), cache)
    assert service.read_many([b"p"], [ROUGH])[0].text == RIGHT[1]


@pytest.mark.parametrize("read", [("Seçenekler", "Seçenekler"), ("Uzaktan Oynama bağlandı", "Uzak"),
                                  ("Gandalf", "gandalf"), ("", "Harita")])
def test_turkish_unchanged_and_empty_readings_show_nothing(cache, read):
    service = TranslationService(PictureEngine({b"p": read}), FakeEngine(), cache)
    result = service.read_many([b"p"], ["whatever"])[0]
    assert (result.text, result.offline) == ("", False)


def test_failed_picture_reading_gives_no_answer_and_pauses(cache):
    clock = Clock()
    service = TranslationService(PictureEngine({}, QuotaError()), FakeEngine(), cache, clock=clock)
    assert service.read_many([b"p", b"q"], [ROUGH, "Old road"]) == [None, None]
    assert service.online_ready() is False
    clock.now = 61
    assert service.online_ready() is True


def test_missing_picture_answers_give_no_answer(cache):
    online = PictureEngine({})
    online.read_many = lambda pictures, *_: [RIGHT]
    service = TranslationService(online, FakeEngine(), cache)
    assert service.read_many([b"p", b"q"], ["a", "b"]) == [None, None]


def test_pictures_are_not_sent_while_paused(cache):
    online = PictureEngine({b"p": RIGHT}, QuotaError())
    service = TranslationService(online, FakeEngine(), cache, clock=Clock())
    service.read_many([b"p"], [ROUGH])
    service.read_many([b"p"], [ROUGH])
    assert len(online.calls) == 1


@pytest.mark.parametrize("online, wanted, result", [(True, True, True), (True, False, False),
                                                    (False, True, False)])
def test_pictures_are_read_only_when_wanted_and_possible(cache, online, wanted, result):
    service = TranslationService(PictureEngine({}) if online else None, FakeEngine(), cache,
                                 pictures=wanted)
    assert service.reads_pictures is result


def test_prompt_explains_pictures():
    assert "resim" in build_prompt("Her oyun", [], "doğal").lower()


def paused_for(error, problems=None):
    clock = Clock()
    service = TranslationService(FakeEngine(error=error), FakeEngine(), NoCache(), clock=clock,
                                 on_problem=(problems if problems is not None else []).append)
    service.translate("Grab the crate.")
    while not service.online_ready() and clock.now < 10_000:
        clock.now += 1
    return clock.now


class NoCache:
    def get(self, game, text):
        return None

    def put(self, game, text, translation):
        pass


def test_pause_is_as_long_as_google_asked():
    assert paused_for(QuotaError("dolu", seconds=20.0)) == 21


def test_used_up_day_is_reported_and_pauses_long():
    problems = []
    assert paused_for(QuotaError("dolu", seconds=20.0, daily=True), problems) == 21
    assert problems == []  # one such answer may be wrong, so it is tried again soon


def test_day_that_is_really_used_up_is_tried_less_and_less_and_reported_once():
    clock, problems, pauses = Clock(), [], []
    service = TranslationService(FakeEngine(error=QuotaError("dolu", seconds=20.0, daily=True)),
                                 FakeEngine(), NoCache(), clock=clock, on_problem=problems.append)
    for i in range(6):
        service.translate(f"Line {i}")
        pauses.append(service.offline_for())
        clock.now += service.offline_for() + 1
    assert pauses == sorted(pauses) and pauses[0] < 30 and pauses[-1] == 900
    assert len(problems) == 1 and "ücretsiz" in problems[0]


def test_a_good_answer_ends_the_long_pauses():
    clock, online = Clock(), FakeEngine(error=QuotaError("dolu", seconds=20.0, daily=True))
    service = TranslationService(online, FakeEngine(), NoCache(), clock=clock)
    for i in range(3):
        service.translate(f"Line {i}")
        clock.now += service.offline_for() + 1
    online.error = None
    service.translate("Good one")
    online.error = QuotaError("dolu", seconds=20.0, daily=True)
    clock.now += 70
    service.translate("Again")
    assert service.offline_for() == 21


def count_allowed(budget, clock, seconds, step=0.25):
    done = []
    end = clock.now + seconds
    while clock.now < end:
        if budget.ready():
            budget.take()
            done.append(clock.now)
        clock.now += step
    return done


def test_no_minute_ever_holds_more_questions_than_allowed():
    clock = Clock()
    done = count_allowed(Budget(15, clock), clock, 300)
    for start in done:
        assert sum(start <= t < start + 60 for t in done) <= 15
    assert len(done) >= 60  # and most of the allowance is used


def test_a_talk_with_a_new_line_every_five_seconds_never_waits():
    clock = Clock()
    budget, waits = Budget(15, clock), []
    for i in range(40):
        clock.now = max(clock.now, i * 5.0)
        asked = clock.now
        while not budget.ready():
            clock.now += 0.1
        budget.take()
        waits.append(clock.now - asked)
    assert max(waits) < 0.2


def test_a_few_questions_may_follow_each_other_at_once():
    clock = Clock()
    assert len(count_allowed(Budget(15, clock), clock, 2.0)) >= 6


def test_last_places_are_kept_for_clear_texts():
    clock = Clock()
    budget = Budget(15, clock)
    count_allowed(budget, clock, 2.0)
    clock.now += 10
    assert budget.ready() is True
    assert budget.ready(urgent=False) is False


def test_line_over_the_budget_is_translated_offline_without_a_pause():
    clock = Clock()
    online = TurkishEngine("Gemini satırı")
    service = TranslationService(online, FakeEngine("A "), NoCache(), clock=clock, per_minute=15)
    texts = [service.translate(f"Line {i}").text[:1] for i in range(20)]
    assert texts[0] == "G" and texts[-1] == "A"
    clock.now += 70
    assert service.translate("One more").text[:1] == "G"


def test_budget_is_shared_by_every_kind_of_question(cache):
    online = PictureEngine({b"p": RIGHT})
    online.translate_many = lambda texts: ["G" for _ in texts]
    service = TranslationService(online, FakeEngine("A "), cache, clock=Clock(), per_minute=15)
    for i in range(16):
        service.translate_many([f"Text {i}"])
    assert service.read_many([b"p"], ["Old road"]) == [None]
    assert service.online_ready() is True and service.may_ask() is False


def test_known_game_words_need_no_question(cache):
    online = PictureEngine({b"p": RIGHT})
    service = TranslationService(online, FakeEngine(), cache)
    assert [r.text for r in service.read_many([b"x", b"p"], ["Select", ROUGH])] == ["Seç", RIGHT[1]]
    assert online.calls == [[b"p"]]
    assert service.translate("BACK").text == "GERİ"
    assert service.translate_many(["Options"])[0].text == "Seçenekler"
    assert online.calls == [[b"p"]]


@pytest.mark.parametrize("answer", ["Arka arka arka arka arka sırt", "ve ve ve", "Bir bir bir bir şey"])
def test_stuck_offline_answer_is_dropped(cache, answer):
    stuck = FakeEngine()
    stuck.translate = lambda text: answer
    assert TranslationService(None, stuck, cache).translate("Grab the crate.").text == ""


def test_normal_repetition_is_kept(cache):
    engine = FakeEngine()
    engine.translate = lambda text: "Hayır hayır, gel buraya"
    assert TranslationService(None, engine, cache).translate("No no, come").text != ""


def test_repeated_question_uses_the_budget(cache):
    online = PictureEngine({})
    service = TranslationService(online, FakeEngine(), cache, clock=Clock(), per_minute=15)
    allowed = [online.may_repeat() for _ in range(20)]
    assert allowed[0] is True and allowed[-1] is False
    assert service.may_ask() is False


def test_one_slow_answer_does_not_stop_gemini(cache):
    clock = Clock()
    service = TranslationService(PictureEngine({}, TimeoutError()), FakeEngine(), cache, clock=clock)
    service.read_many([b"p"], [ROUGH])
    assert service.online_ready() is True
    service.read_many([b"p"], [ROUGH])
    assert service.online_ready() is False


def test_slow_answers_with_a_good_one_between_do_not_stop_gemini(cache):
    online = PictureEngine({b"p": RIGHT}, TimeoutError())
    service = TranslationService(online, FakeEngine(), cache, clock=Clock())
    service.read_many([b"p"], ["a"])
    online.error = None
    service.read_many([b"p"], ["b"])
    online.error = TimeoutError()
    service.read_many([b"p"], ["c"])
    assert service.online_ready() is True


def test_service_tells_how_long_it_will_be_offline(cache):
    clock = Clock()
    assert TranslationService(None, FakeEngine(), cache).offline_for() > 1000
    service = TranslationService(PictureEngine({}, QuotaError("dolu", seconds=20.0)), FakeEngine(), cache,
                                 clock=clock)
    assert service.offline_for() == 0
    service.read_many([b"p"], [ROUGH])
    assert service.offline_for() == 21


def test_capitals_are_translated_like_normal_text_offline(cache):
    engine = FakeEngine()
    engine.translate = lambda text: {"New area unlocked": "Yeni bölge açıldı"}.get(text, "?")
    result = TranslationService(None, engine, cache).translate("NEW AREA UNLOCKED")
    assert result.text == "YENİ BÖLGE AÇILDI"


def test_a_note_of_the_model_is_not_shown_or_kept(cache):
    online = FakeEngine()
    online.translate = lambda text: "Üzgünüm, bu metni çeviremem."
    service = TranslationService(online, FakeEngine("Çevrimdışı: "), cache, game="g")
    result = service.translate("We need to find the boat.")
    assert result.offline is True
    assert cache.get("g", "We need to find the boat.") is None


def test_an_answer_left_in_english_is_not_kept(cache):
    online = FakeEngine("")      # gives the English back
    service = TranslationService(online, FakeEngine("Çevrimdışı: "), cache, game="g")
    assert service.translate("We need to find the boat.").offline is True
    assert cache.get("g", "We need to find the boat.") is None


def test_a_bad_answer_among_many_is_not_kept(cache):
    online = ManyEngine()
    online.translate_many = lambda texts: ["Sandığı al.", "I cannot translate this."]
    service = TranslationService(online, FakeEngine("A "), cache, game="g")
    results = service.translate_many(["Grab the crate.", "Open the door."])
    assert results[0].text == "Sandığı al." and not results[0].offline
    assert results[1].offline is True
    assert cache.get("g", "Open the door.") is None


class ContextEngine(TurkishEngine):
    """Keeps the earlier lines Gemini was given with every question."""

    def __init__(self):
        super().__init__("Türkçesi bu.")
        self.contexts = []

    def translate(self, text, context=()):
        self.contexts.append(list(context))
        return super().translate(text)

    def read_many(self, pictures, context=()):
        self.contexts.append(list(context))
        return [("Where is it?", "Nerede?") for _ in pictures]


def test_gemini_gets_the_earlier_lines_of_the_talk(cache):
    online = ContextEngine()
    service = TranslationService(online, FakeEngine("A "), cache, game="g")
    service.translate("We need to find the boat.", talk=True)
    service.translate("Where is it now?", talk=True)
    assert online.contexts == [[], ["We need to find the boat."]]


def test_menus_neither_get_nor_give_context(cache):
    online = ContextEngine()
    service = TranslationService(online, FakeEngine("A "), cache, game="g")
    service.translate("Continue the story mode", talk=False)
    service.translate("We need to find the boat.", talk=True)
    assert online.contexts == [[], []]


def test_a_new_game_starts_without_context(cache):
    online = ContextEngine()
    service = TranslationService(online, FakeEngine("A "), cache, game="g")
    service.translate("We need to find the boat.", talk=True)
    service.game_ended()
    service.game_started()
    service.translate("Where is it now?", talk=True)
    assert online.contexts[-1] == []


def test_a_line_with_a_hidden_name_is_never_context(cache):
    from altyazitr.private import PrivateWords
    online = ContextEngine()
    service = TranslationService(online, FakeEngine("A "), cache, game="g", private=PrivateWords(["Efe"]))
    service.translate("Efe, we need to find the boat.", talk=True)
    service.translate("Where is it now?", talk=True)
    assert online.contexts == [[]]


def test_without_gemini_no_line_goes_anywhere_with_context(cache):
    offline = FakeEngine("A ")
    service = TranslationService(None, offline, cache, game="g")
    service.translate("We need to find the boat.", talk=True)
    service.translate("Where is it now?", talk=True)
    assert offline.calls == ["We need to find the boat.", "Where is it now?"]


def test_pictures_of_a_talk_get_the_earlier_lines(cache):
    online = ContextEngine()
    service = TranslationService(online, FakeEngine("A "), cache, game="g", pictures=True)
    service.translate("We need to find the boat.", talk=True)
    service.read_many([b"jpeg"], ["Where is it?"], talk=True)
    assert online.contexts[-1] == ["We need to find the boat."]


def test_the_prompt_says_the_earlier_lines_are_not_translated():
    assert "Önceki satırlar" in build_prompt("Oyun", [], "doğal")


def test_a_hidden_name_gemini_read_is_never_context(cache):
    from altyazitr.private import PrivateWords

    class Reads(ContextEngine):
        def read_many(self, pictures, context=()):
            self.contexts.append(list(context))
            return [("Efe, find the boat now.", "Efe, tekneyi bul.") for _ in pictures]

    online = Reads()
    service = TranslationService(online, FakeEngine("A "), cache, game="g", pictures=True,
                                 private=PrivateWords(["Efe"]))
    service.read_many([b"jpeg"], ["Ffe, find the boat now."], talk=True)
    assert service.context.lines() == []
