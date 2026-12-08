# SPDX-License-Identifier: AGPL-3.0-only
"""The same cases as DubTest.kt on the Android phone and DubTests.swift on the iPhone."""
import base64
import struct
import time

import pytest
from PySide6.QtWidgets import QApplication

from altyazitr import dub
from altyazitr.page_dub import NO_VOICE, DubPage
from altyazitr.settings import Settings


@pytest.fixture(autouse=True, scope="module")
def app():
    yield QApplication.instance() or QApplication([])


# what is said ---------------------------------------------------------------------------
def test_the_speakers_name_is_not_said():
    assert dub.words("KRATOS: Oğlum, dikkatli ol.", "KRATOS") == "Oğlum, dikkatli ol."
    assert dub.words("Kratos - Oğlum, dikkatli ol.", "KRATOS") == "Oğlum, dikkatli ol."


@pytest.mark.parametrize("turkish, said", [
    ("CAL: İyi denemeydi.", "İyi denemeydi."),
    ("Cal: İyi denemeydi.", "İyi denemeydi."),
    ("CAL - İyi denemeydi.", "İyi denemeydi."),
    ("BD-1: Bip bip, hadi.", "Bip bip, hadi."),
    ("Dikkat: köprü yıkılıyor!", "köprü yıkılıyor!"),
])
def test_a_name_is_not_said_even_when_the_english_had_none(turkish, said):
    assert dub.words(turkish, None) == said


@pytest.mark.parametrize("turkish", ["CAL\nİyi denemeydi.", "CAL İyi denemeydi.", "İyi denemeydi.\nCAL"])
def test_a_name_on_its_own_line_or_before_the_sentence_is_not_said(turkish):
    assert dub.words(turkish, None) == "İyi denemeydi."


def test_the_name_found_in_the_turkish_chooses_the_voice():
    assert dub.line("CAL: İyi denemeydi.", None) == ("CAL", "İyi denemeydi.")
    assert dub.line("KRATOS: Git.", "Kratos") == ("Kratos", "Git.")
    assert dub.line("Haydi gidelim!", None) == (None, "Haydi gidelim!")


def test_two_named_talkers_are_read_without_their_names():
    assert dub.words("CAL: Hadi.\nMERRIN: Geliyorum.", None) == "Hadi. Geliyorum."


def test_a_sentence_cut_over_two_lines_is_read_whole():
    assert dub.words("Oğlum, bu yolculuk\nçok uzun olacak.", None) == "Oğlum, bu yolculuk çok uzun olacak."


@pytest.mark.parametrize("turkish", ["Atla", "Devam et", "KRATOS", "3/10"])
def test_what_is_not_a_sentence_is_not_said(turkish):
    assert dub.words(turkish, None) is None


@pytest.mark.parametrize("turkish", ["HAYIR!", "Evet.", "Saat 10:30 oldu, gidelim."])
def test_short_lines_with_a_mark_of_a_sentence_are_said(turkish):
    assert dub.words(turkish, None) == turkish


def test_sound_notes_are_dropped():
    assert dub.words("[güler] Haydi gidelim!", None) == "Haydi gidelim!"
    assert dub.words("(fısıldayarak) Sessiz ol.", None) == "Sessiz ol."


@pytest.mark.parametrize("line", ["[Patlama]", "♪ müzik ♪", "...", ""])
def test_a_line_of_only_sounds_says_nothing(line):
    assert dub.words(line, None) is None


def test_two_talkers_on_one_line_are_read_one_after_the_other():
    assert dub.words("- Nereye?\n- Eve.", None) == "Nereye? Eve."


@pytest.mark.parametrize("turkish", ["Açmak için ✕ tuşuna bas, kaçmak için ○.", "△ ve □",
                                     "Nişan almak için L2'ye bas."])
def test_a_line_with_buttons_is_not_said(turkish):
    assert dub.words(turkish, None) is None


def test_only_the_line_with_a_button_is_left_out():
    assert dub.words("İyi denemeydi.\n□ Atla", None) == "İyi denemeydi."
    assert dub.words("R2-D2 nerede?", None) == "R2-D2 nerede?"


def test_the_computer_says_no_name_in_the_characters_voice():
    device = FakeDevice()
    dub.Dubber(DATA, device=device).say("CAL: İyi denemeydi.", None)
    assert device.said == [("İyi denemeydi.", dub.voice("CAL", dub.DEVICE_VOICES, True), 1.0)]


# which voice ----------------------------------------------------------------------------
def test_a_line_without_a_name_has_the_first_voice():
    assert dub.voice(None, 10, True) == 0


def test_a_character_keeps_one_voice_and_never_the_narrators():
    assert dub.voice("Kratos", 10, True) == dub.voice("KRATOS", 10, True)
    for name in ("ATREUS", "MIMIR", "FREYA", "Brok", "Sindri", "Odin"):
        assert 1 <= dub.voice(name, 10, True) < 10


def test_the_voices_are_those_of_the_phones():
    assert [dub.voice(n, 10, True) for n in ("ATREUS", "BROK", "ODIN", "KRATOS")] == [5, 9, 2, 1]


def test_characters_get_different_voices():
    assert len({dub.voice(n, 10, True) for n in ("ATREUS", "MIMIR", "FREYA", "BROK", "SINDRI", "ODIN")}) >= 4


def test_one_voice_for_all_when_chosen():
    assert dub.voice("KRATOS", 10, False) == 0
    assert dub.voice("KRATOS", 1, True) == 0


def test_each_voice_number_has_its_pitch():
    assert dub.pitch(0) == 1
    assert dub.pitch(1) != dub.pitch(2)
    assert all(0.7 <= dub.pitch(n) <= 1.3 for n in range(21))


# Google's speech --------------------------------------------------------------------------
def test_the_request_asks_for_audio_with_the_voice():
    asked = dub.body("Merhaba.", "Kore", "gemini-3.8-flash-lite-tts", True)
    assert asked["model"] == "gemini-3.8-flash-lite-tts"
    assert asked["input"] == [{"type": "user_input", "content": [{"type": "text", "text": "Merhaba."}]}]
    assert asked["response_format"] == {"type": "audio"}
    assert asked["generation_config"]["speech_config"] == [{"voice": "Kore"}]
    assert asked["store"] is False
    assert "store" not in dub.body("Merhaba.", "Kore", "m", False)


def _coded(sound: bytes) -> str:
    return base64.b64encode(sound).decode()


def test_the_audio_is_found_in_the_last_model_output():
    answer = {"steps": [{"type": "user_input", "content": [{"type": "text", "text": "Merhaba."}]},
                        {"type": "model_output", "content": [{"type": "audio", "data": _coded(b"\1\2\3\4")}]}]}
    assert dub.audio(answer) == b"\1\2\3\4"


def test_an_inline_answer_is_read_too():
    answer = {"candidates": [{"content": {"parts": [
        {"inlineData": {"mimeType": "audio/L16;rate=24000", "data": _coded(b"\x09\x08\x07")}}]}}]}
    assert dub.audio(answer) == b"\x09\x08\x07"


@pytest.mark.parametrize("answer", [{"steps": []}, {}, "not json", None])
def test_an_answer_without_audio_has_none(answer):
    assert dub.audio(answer) is None


def _wave(rate: int, channels: int, samples: bytes, extra: bool) -> bytes:
    head = b"RIFF" + struct.pack("<I", 0) + b"WAVE" + b"fmt " + struct.pack(
        "<IHHIIHH", 16, 1, channels, rate, rate * channels * 2, channels * 2, 16)
    if extra:
        head += b"LIST" + struct.pack("<I", 3) + b"\1\2\3\0"
    return head + b"data" + struct.pack("<I", len(samples)) + samples


def test_a_wave_gives_its_rate_and_samples():
    samples = b"\x0a\0\x14\0\x1e\0\x28\0"
    assert dub.pcm(_wave(22050, 1, samples, True)) == (22050, 1, samples)


def test_sound_without_a_header_is_googles_usual():
    assert dub.pcm(b"\1\0\2\0") == (24000, 1, b"\1\0\2\0")


def test_a_streamed_wave_without_its_length_is_read_to_the_end():
    sound = bytearray(_wave(24000, 1, b"\5\0\6\0", False))
    sound[40:44] = b"\xff\xff\xff\xff"
    assert dub.pcm(bytes(sound))[2] == b"\5\0\6\0"


def test_a_wave_is_made_for_the_player():
    made = dub.wave(24000, 1, b"\1\0\2\0\3\0")
    assert len(made) == 44 + 6 and made[:4] == b"RIFF"
    assert dub.pcm(made) == (24000, 1, b"\1\0\2\0\3\0")


def test_googles_answers_are_told_in_words():
    assert [dub.verdict(200), dub.verdict(400, "API_KEY_INVALID"), dub.verdict(403), dub.verdict(429),
            dub.verdict(402), dub.verdict(None), dub.verdict(500)] == [
        "works", "wrong", "wrong", "quota", "credit", "offline", "other"]
    assert dub.label("quota") == "kota doldu" and dub.label("offline") == "internet yok"
    assert dub.label("other") == "cevap vermedi"


def test_an_answer_without_sound_is_not_told_to_work(monkeypatch):
    class Answer:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def read(self):
            return b'{"steps": []}'

    monkeypatch.setattr(dub.urllib.request, "urlopen", lambda request, timeout: Answer())
    with pytest.raises(dub.SpeechProblem) as problem:
        dub.ask_google("anahtar", "Merhaba.", "Kore", dub.MODELS[0], True)
    assert dub.verdict(problem.value.status, problem.value.text) == "other"


def test_the_key_goes_only_in_the_header(monkeypatch):
    sent = []

    def answer(request, timeout):
        sent.append(request)
        raise dub.urllib.error.URLError("no network")

    monkeypatch.setattr(dub.urllib.request, "urlopen", answer)
    with pytest.raises(dub.SpeechProblem) as problem:
        dub.ask_google("gizli-anahtar", "Merhaba.", "Kore", dub.MODELS[0], True)
    assert problem.value.status is None and "gizli-anahtar" not in str(problem.value)
    assert sent[0].get_header("X-goog-api-key") == "gizli-anahtar"
    assert b"gizli-anahtar" not in sent[0].data and "gizli-anahtar" not in sent[0].full_url


# the voices together --------------------------------------------------------------------------
class FakeDevice(dub.DeviceVoice):
    def __init__(self):
        super().__init__(speech=object())
        self.said, self.stopped = [], 0

    def say(self, text, number, speed, done=None):
        self.said.append((text, number, speed))
        self.done = done

    def stop(self):
        self.stopped += 1


class FakePlayer:
    def __init__(self):
        self.played, self.stopped = [], 0

    def play(self, sound, speed, finished=None):
        self.played.append((sound, speed))
        self.finished = finished

    def stop(self):
        self.stopped += 1


def _wait(until, seconds=3.0):
    end = time.monotonic() + seconds
    while not until() and time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(0.01)
    return until()


DATA = {"dub": dub.DEVICE, "dub_speed": "normal", "dub_voices": "many", "gemini_key": ""}


def test_the_computers_voice_says_the_line_in_the_characters_voice():
    device = FakeDevice()
    dub.Dubber(DATA, device=device).say("ATREUS: Baba, bak!", "ATREUS")
    assert device.said == [("Baba, bak!", dub.voice("ATREUS", dub.DEVICE_VOICES, True), 1.0)]


def test_fast_is_a_quarter_faster_and_one_voice_is_the_first():
    device = FakeDevice()
    dub.Dubber({**DATA, "dub_speed": "fast", "dub_voices": "one"}, device=device).say("Kratos: Git.", "Kratos")
    assert device.said == [("Git.", 0, dub.FAST)]


def test_the_speeds_of_the_dublaj_page():
    assert (dub.speed("normal"), dub.speed("fast"), dub.speed("faster"), dub.speed("?")) == (1.0, 1.25, 1.5, 1.0)


def test_an_old_hizli_choice_stays_fast(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text('{"dub_fast": true}', encoding="utf-8")
    data = Settings.load(path).data
    assert data["dub_speed"] == "fast" and "dub_fast" not in data
    assert Settings.load(tmp_path / "none.json").data["dub_speed"] == "normal"


def test_a_line_being_said_is_said_to_its_end():
    device = FakeDevice()
    voice = dub.Dubber({**DATA, "dub_voices": "one"}, device=device)
    voice.say("Bir.", None)
    voice.say("İki.", None)
    assert device.said == [("Bir.", 0, 1.0)]          # "Bir." is not cut
    device.done()
    assert device.said[-1][:2] == ("İki.", 0) and device.said[-1][2] == pytest.approx(1.15)


A, B, C, D = ("CAL", "Bir."), ("CAL", "İki."), (None, "Üç."), (None, "Dört.")


def test_only_the_newest_two_lines_wait_and_are_said_a_little_faster():
    queue = dub.DubQueue(1.0, clock=lambda: 0.0)
    first = queue.add(A)
    assert first.line == A and first.speed == 1.0
    assert queue.add(B) is None and queue.add(C) is None and queue.add(D) is None
    second = queue.done(first.id)
    assert second.line == C and second.speed == pytest.approx(1.3)
    third = queue.done(second.id)
    assert third.line == D and third.speed == pytest.approx(1.15)
    assert queue.done(third.id) is None


def test_catching_up_is_never_faster_than_twice():
    queue = dub.DubQueue(1.5, clock=lambda: 0.0)
    first = queue.add(A)
    queue.add(B), queue.add(C)
    assert queue.done(first.id).speed == pytest.approx(1.95)
    fast = dub.DubQueue(1.8, clock=lambda: 0.0)
    one = fast.add(A)
    fast.add(B), fast.add(C)
    assert fast.done(one.id).speed == pytest.approx(2.0)


def test_a_late_end_of_an_old_line_changes_nothing():
    queue = dub.DubQueue(1.0, clock=lambda: 0.0)
    first = queue.add(A)
    assert queue.done(first.id) is None
    second = queue.add(B)
    assert queue.done(first.id) is None and queue.add(C) is None
    assert queue.done(second.id).line == C


def test_a_line_whose_end_never_came_is_taken_as_ended():
    now = [0.0]
    queue = dub.DubQueue(1.0, clock=lambda: now[0])
    queue.add(A)
    now[0] = 60.0
    assert queue.add(B).line == B


def test_a_newer_text_of_a_waiting_line_takes_its_place():
    queue = dub.DubQueue(1.0, clock=lambda: 0.0)
    first = queue.add(A, "talk 1")
    assert queue.add(B, "talk 2") is None and queue.add(C, "talk 3") is None and queue.add(D, "talk 2") is None
    second = queue.done(first.id)
    assert second.line == D and queue.done(second.id).line == C


def test_the_same_line_is_not_said_twice_and_stopping_forgets_what_waits():
    queue = dub.DubQueue(1.0, clock=lambda: 0.0)
    first = queue.add(A)
    assert queue.add(A) is None and queue.done(first.id) is None
    first = queue.add(A)
    queue.add(B)
    queue.clear()
    assert queue.done(first.id) is None and queue.add(C).line == C


def test_a_line_of_only_sounds_is_not_said():
    device = FakeDevice()
    dub.Dubber(DATA, device=device).say("[Patlama]", None)
    assert device.said == []


def test_googles_voice_plays_and_is_told_to_work():
    asked, heard, player = [], [], FakePlayer()

    def fetch(key, text, voice_name, model, keep_off):
        asked.append((key, text, voice_name, model, keep_off))
        return b"RIFF-sound"

    google = dub.GeminiVoice("anahtar", fetch, player)
    device = FakeDevice()
    voice = dub.Dubber({**DATA, "dub": dub.GOOGLE, "gemini_key": "anahtar"}, heard.append, device, google)
    voice.say("ODIN: Hoş geldin.", "ODIN")
    assert _wait(lambda: player.played)
    assert player.played == [(b"RIFF-sound", 1.0)] and heard == ["works"] and device.said == []
    assert asked == [("anahtar", "Hoş geldin.", dub.VOICES[2], dub.MODELS[0], True)]
    google.close()


def test_when_google_gives_no_sound_the_computer_reads_the_line():
    heard, player, device = [], FakePlayer(), FakeDevice()

    def fetch(*_):
        raise dub.SpeechProblem(429, "RESOURCE_EXHAUSTED")

    google = dub.GeminiVoice("anahtar", fetch, player)
    voice = dub.Dubber({**DATA, "dub": dub.GOOGLE, "gemini_key": "anahtar"}, heard.append, device, google)
    voice.say("Haydi.", None)
    assert _wait(lambda: device.said)
    assert heard == ["quota"] and device.said == [("Haydi.", 0, 1.0)] and player.played == []
    google.close()


def test_a_missing_model_hands_over_to_the_next_and_store_is_dropped_if_unknown():
    models = []

    def fetch(key, text, voice_name, model, keep_off):
        models.append((model, keep_off))
        if model == dub.MODELS[0]:
            raise dub.SpeechProblem(404, "not found")
        if keep_off:
            raise dub.SpeechProblem(400, 'Unknown name "store"')
        return b"sound"

    player = FakePlayer()
    google = dub.GeminiVoice("anahtar", fetch, player)
    google.play("Merhaba.", "Kore", 1.0, lambda why: None, lambda: None)
    assert _wait(lambda: player.played)
    assert models == [(dub.MODELS[0], True), (dub.MODELS[1], True), (dub.MODELS[1], False)]
    google.close()


def test_a_new_line_cuts_the_one_still_coming():
    player = FakePlayer()

    def fetch(key, text, *_):
        time.sleep(0.3 if text == "Bir." else 0)
        return text.encode()

    google = dub.GeminiVoice("anahtar", fetch, player)
    google.play("Bir.", "Kore", 1.0, lambda why: None, lambda: None)
    google.play("İki.", "Kore", 1.0, lambda why: None, lambda: None)
    assert _wait(lambda: player.played)
    time.sleep(0.4)
    QApplication.processEvents()
    assert [sound for sound, _ in player.played] == ["İki.".encode()]
    google.close()


def test_a_line_asked_ahead_is_asked_only_once():
    asked, player = [], FakePlayer()

    def fetch(key, text, *_):
        asked.append(text)
        return b"sound"

    google = dub.GeminiVoice("anahtar", fetch, player)
    google.prepare("Merhaba.", "Kore")
    google.play("Merhaba.", "Kore", 1.0, lambda why: None, lambda: None)
    assert _wait(lambda: player.played)
    assert asked == ["Merhaba."]
    google.close()


# the page -------------------------------------------------------------------------------------
@pytest.fixture
def page(tmp_path):
    made = []

    class Tester:
        def __init__(self, data, heard):
            self.data, self.heard, self.said, self.closed = dict(data), heard, [], False
            made.append(self)

        def say(self, text, speaker):
            self.said.append(text)

        def close(self):
            self.closed = True

    settings = Settings.load(tmp_path / "settings.json")
    shown = DubPage(settings, make_dubber=Tester, has_voice=lambda: True)
    shown.made = made
    return shown


def test_dubbing_is_off_at_first_and_its_choices_are_hidden(page):
    assert page.settings.data["dub"] == dub.OFF and page.kind.value() == dub.OFF
    assert not page.speed.isVisibleTo(page) and not page.sample.isEnabled()


def test_choosing_a_voice_is_saved_and_shows_its_choices(page):
    heard = []
    page.changed.connect(heard.append)
    page.kind.button(dub.DEVICE).click()
    page.speed.button("faster").click()
    page.voices.button("one").click()
    data = page.settings.data
    assert (data["dub"], data["dub_speed"], data["dub_voices"]) == (dub.DEVICE, "faster", "one")
    assert heard and page.speed.isVisibleTo(page) and page.sample.isEnabled()


def test_the_sample_is_said_in_the_voice_chosen(page):
    page.kind.button(dub.DEVICE).click()
    page.sample.click()
    assert page.made[-1].said == [dub.SAMPLE]
    page.speed.button("fast").click()
    assert page.made[-1].closed
    page.sample.click()
    assert page.made[-1].data["dub_speed"] == "fast"


def test_googles_voice_needs_the_key(page):
    page.kind.button(dub.GOOGLE).click()
    assert page.key_state.text() == "Girilmedi" and not page.sample.isEnabled()
    page.settings.data["gemini_key"] = "anahtar"
    page.reload()
    assert page.key_state.text() == "Kayıtlı" and page.sample.isEnabled()


def test_googles_answer_is_shown_in_words(page):
    page.kind.button(dub.GOOGLE).click()
    page.show_verdict("quota")
    assert page.google_says.isVisibleTo(page) and "kota doldu" in page.google_says.text()


def test_a_computer_without_a_turkish_voice_is_told_how_to_add_one(tmp_path):
    settings = Settings.load(tmp_path / "settings.json")
    settings.data["dub"] = dub.DEVICE
    shown = DubPage(settings, make_dubber=lambda *a, **k: None, has_voice=lambda: False)
    assert shown.kind_note.text() == NO_VOICE
