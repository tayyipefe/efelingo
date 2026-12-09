# SPDX-License-Identifier: AGPL-3.0-only
"""Dublaj: the Turkish of the spoken lines read aloud, as Dub.kt and Voices.kt on the Android phone.

The computer's own Turkish voice (Windows, free and without internet) or Google's speech model with
the player's own key; only the Turkish text goes to Google. A character keeps the same voice on every
version of Efelingo. A line being said is always said to its end; the lines shown meanwhile wait and
are said a little faster.
"""
import base64
import json
import re
import struct
import threading
import time
import urllib.error
import urllib.request
from collections import OrderedDict
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QLocale, QObject, Signal

from .log import get_logger

OFF, DEVICE, GOOGLE = "off", "device", "gemini"
DEVICE_VOICES = 7       # how many voices the computer's speech makes out of its Turkish voices and pitches
FAST = 1.25             # the speed of "Hızlı"
FASTER = 1.5            # the speed of "Çok hızlı"
SAMPLE = "Merhaba! Ben Efelingo. Oyundaki konuşmaları Türkçe okuyacağım."
log = get_logger()


def speed(choice: str) -> float:
    """The Hız choice of the Dublaj page: normal | fast | faster."""
    return {"fast": FAST, "faster": FASTER}.get(choice, 1.0)


@dataclass(frozen=True)
class Turn:
    """A line to say now, how fast, and its number for DubQueue.done."""
    id: int
    line: tuple
    speed: float


class DubQueue:
    """The order of the said lines. A line being said is always said to its end; the lines shown
    meanwhile wait, at most WAITING of them (the oldest waiting one goes), and are said a little faster
    so that the voice catches up with the game. A line is (who, words), as line() gives it."""
    WAITING = 2
    CATCH_UP = 0.15     # each line behind the game makes the next one this much faster
    FASTEST = 2.0

    def __init__(self, speed: float, clock=time.monotonic):
        self._speed, self._clock = speed, clock
        self._lock = threading.Lock()
        self._saying: Turn | None = None
        self._since, self._count = 0.0, 0
        self._waiting: list[tuple] = []     # (line, key): key is the subtitle it belongs to, or None

    def add(self, said: tuple, key=None) -> Turn | None:
        """A new line of the subtitle key: the turn to start now, or None when it waits (or is said or
        waiting already). A newer Turkish of a waiting subtitle takes the older one's place."""
        with self._lock:
            now = self._clock()
            if self._saying is not None and now - self._since > self.longest(self._saying):
                self._saying = None         # its end never came
            if self._saying is None:
                return self._start(said, self._speed, now)
            if self._saying.line[1] == said[1] or any(w[0][1] == said[1] for w in self._waiting):
                return None
            for n, (_, their) in enumerate(self._waiting):
                if key is not None and their == key:
                    self._waiting[n] = (said, key)
                    return None
            self._waiting.append((said, key))
            del self._waiting[:-self.WAITING]
            return None

    def done(self, number: int) -> Turn | None:
        """The line of turn number ended: the next waiting one, a little faster; None when none waits
        (or the number is old)."""
        with self._lock:
            if self._saying is None or self._saying.id != number:
                return None
            self._saying = None
            if not self._waiting:
                return None
            said = self._waiting.pop(0)[0]
            faster = min(self._speed * (1 + self.CATCH_UP * (len(self._waiting) + 1)), self.FASTEST)
            return self._start(said, faster, self._clock())

    def clear(self) -> None:
        with self._lock:
            self._saying = None
            self._waiting.clear()

    def _start(self, said: tuple, how_fast: float, now: float) -> Turn:
        self._since, self._count = now, self._count + 1
        self._saying = Turn(self._count, said, how_fast)
        return self._saying

    @staticmethod
    def longest(turn: Turn) -> float:
        """Seconds after which a line still being said is taken as ended: its sound may be fetched first."""
        return 15.0 + len(turn.line[1]) / 8.0 / turn.speed

_NOTES = re.compile(r"\[[^\]]*]|\([^)]*\)|♪[^♪]*♪?")
_DASH = re.compile(r"^[-–—]+\s*")
_SPACES = re.compile(r"\s+")
_BUTTON = re.compile(r"[✕✖⨯○◯△□▢◻]|(?<![^\W_])[LR][1-3](?![^\W_]|-)")   # a hint of the game, not said
_DASH_AFTER_NAME = re.compile(r" ?[-–—]+ ")
_ENDS = re.compile(r"[.!?…][\"'”’)»]*$")
_MARK = re.compile(r"[.!?…,;]")
_NAME_SIGNS = "'’.-"
_PITCHES = (1, 0.85, 1.15, 0.75, 1.25, 0.95, 1.08, 0.8, 1.2, 0.9)


def words(turkish: str, speaker: str | None) -> str | None:
    """The words to say of a line; None when nothing in it is a sentence."""
    said = line(turkish, speaker)
    return said[1] if said else None


def line(turkish: str, speaker: str | None) -> tuple[str | None, str] | None:
    """(who, words): only the subtitle, without the speaker's name (or a name the Turkish itself
    carries), without sound notes in brackets or parentheses, without lines that show the controller's
    buttons and without what is not a sentence ("Atla", a name alone). As DubText.line on Android."""
    given = speaker.strip() if speaker and speaker.strip() else None
    pieces: list[str] = []
    for raw in _NOTES.sub(" ", turkish).split("\n"):
        text = _SPACES.sub(" ", raw).strip()
        if not text or _BUTTON.search(text):
            continue
        dashed = bool(_DASH.search(text))
        body = _DASH.sub("", text)
        # a line that goes on with the sentence above it joins it ("Oğlum, bu yolculuk" / "çok uzun olacak.")
        if not pieces or dashed or _name(body, given)[0] is not None or _ENDS.search(pieces[-1]):
            pieces.append(body)
        else:
            pieces[-1] += " " + body
    who, said = given, []
    for piece in pieces:
        name, rest = _name(piece, given)
        who = who or name
        rest = rest.strip()
        if _sentence(rest):
            said.append(rest)
    return (who, " ".join(said)) if said else None


def _name(piece: str, given: str | None) -> tuple[str | None, str]:
    """The name at the start of a piece ("CAL:", "Cal:", "CAL -", "CAL İyi...") and what follows it."""
    if given:
        own = re.match(rf"^{re.escape(given)} ?(?::|[-–—]+) ?", piece, re.IGNORECASE)
        if own:
            return given, piece[own.end():]
    colon = piece.find(":")
    if colon > 0:
        head, after = piece[:colon], piece[colon + 1:]
        head = head[:-1] if head.endswith(" ") else head
        if (not after or after.startswith(" ")) and _is_name(head, caps=False):
            return head, after[1:]
    found = None
    for dash in _DASH_AFTER_NAME.finditer(piece):      # the longest name, as a greedy pattern would take
        if _is_name(piece[:dash.start()], caps=True):
            found = piece[:dash.start()], piece[dash.end():]
    if found:
        return found
    parts = piece.split(" ")
    for count in (3, 2, 1):
        if len(parts) > count:
            after = parts[count]
            if (_is_name(" ".join(parts[:count]), caps=True) and len(after) >= 2 and after[0].isupper()
                    and after[1].islower()):
                return " ".join(parts[:count]), " ".join(parts[count:])
    return None, piece


def _is_name(text: str, caps: bool) -> bool:
    """Up to three words of letters, digits and '’.-, capitalised; in capitals only when caps."""
    names = text.split(" ")
    if not 1 <= len(names) <= 3:
        return False
    for number, word in enumerate(names):
        if not word or not all(c.isalnum() or c in _NAME_SIGNS for c in word):
            return False
        if number == 0 and not (word[0].isalpha() and word[0].isupper()):
            return False
        if number > 0 and not (word[0].isupper() or word[0].isdigit()):
            return False
        if caps and (not all(c.isupper() or c.isdigit() or c in _NAME_SIGNS for c in word) or len(word) > 21
                     or number == 0 and len(word) < 2):
            return False
    return True


def _sentence(text: str) -> bool:
    """Letters and a mark of a sentence, or at least three words; a name or a title in capitals is not one."""
    if not any(c.isalpha() for c in text):
        return False
    if not any(c.islower() for c in text) and not _ENDS.search(text):
        return False
    return bool(_MARK.search(text)) or len(text.split(" ")) >= 3


def voice(speaker: str | None, count: int, many: bool) -> int:
    """Lines without a name have voice 0; a name keeps one of the others, the same every time."""
    if not many or not speaker or not speaker.strip() or count <= 1:
        return 0
    key = "".join(c for c in speaker.upper() if c.isalnum())
    if not key:
        return 0
    return 1 + _fnv(key) % (count - 1)


def _fnv(text: str) -> int:
    """FNV-1a over the name's UTF-8 bytes, the same on every version of Efelingo."""
    h = 0x811C9DC5
    for b in text.encode("utf-8"):
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return h


def pitch(number: int) -> float:
    """The computer has few Turkish voices: a pitch of its own tells the talkers apart."""
    return _PITCHES[number % len(_PITCHES)]


# Google's speech model (Gemini TTS) ------------------------------------------------------------
ADDRESS = "https://generativelanguage.googleapis.com/v1beta/interactions"
MODELS = ("gemini-3.8-flash-lite-tts", "gemini-3.8-flash-tts", "gemini-3.1-flash-tts-preview")
VOICES = ("Charon", "Kore", "Puck", "Aoede", "Fenrir", "Leda", "Orus", "Zephyr", "Algenib", "Despina")
RATE = 24000            # Google's sound: 24 kHz, one channel, 16-bit little-endian samples
LABELS = {"works": "çalışıyor", "wrong": "anahtar yanlış", "quota": "kota doldu",
          "credit": "kredi bitti", "offline": "internet yok"}


def body(text: str, voice_name: str, model: str, keep_off: bool) -> dict:
    """keep_off asks Google not to keep the exchange; left out if the service does not know it."""
    asked = {"model": model,
             "input": [{"type": "user_input", "content": [{"type": "text", "text": text}]}],
             "response_format": {"type": "audio"},
             "generation_config": {"speech_config": [{"voice": voice_name}]}}
    if keep_off:
        asked["store"] = False
    return asked


def audio(answer) -> bytes | None:
    """The sound in Google's answer, wherever this version of the service puts it."""
    if not isinstance(answer, dict):
        return None
    data = (_from_steps(answer) or _from_outputs(answer.get("outputs")) or _from_candidates(answer)
            or (answer.get("output_audio") or {}).get("data"))
    if not data or not isinstance(data, str):
        return None
    try:
        sound = base64.b64decode(data)
    except ValueError:
        return None
    return sound or None


def _from_steps(answer: dict) -> str | None:
    last = None
    for step in answer.get("steps") or []:
        if isinstance(step, dict) and step.get("type") == "model_output":
            last = _from_outputs(step.get("content")) or last
    return last


def _from_outputs(items) -> str | None:
    last = None
    for item in items if isinstance(items, list) else []:
        if isinstance(item, dict) and item.get("type") == "audio" and item.get("data"):
            last = item["data"]
    return last


def _from_candidates(answer: dict) -> str | None:
    try:
        parts = answer["candidates"][0]["content"]["parts"]
    except (KeyError, IndexError, TypeError):
        return None
    for part in parts if isinstance(parts, list) else []:
        inline = part.get("inlineData") or part.get("inline_data") if isinstance(part, dict) else None
        if isinstance(inline, dict) and inline.get("data"):
            return inline["data"]
    return None


def pcm(sound: bytes) -> tuple[int, int, bytes]:
    """(rate, channels, samples) of a WAV, or of bare samples (Google's usual sound)."""
    if len(sound) < 12 or sound[:4] != b"RIFF" or sound[8:12] != b"WAVE":
        return RATE, 1, sound
    rate, channels, at = RATE, 1, 12
    while at + 8 <= len(sound):
        start = at + 8
        kind, size = sound[at:at + 4], struct.unpack_from("<I", sound, at + 4)[0]
        if kind == b"fmt " and start + 8 <= len(sound):
            channels = max(1, struct.unpack_from("<H", sound, start + 2)[0])
            rate = struct.unpack_from("<I", sound, start + 4)[0] or RATE
        if kind == b"data":
            return rate, channels, sound[start:min(len(sound), start + size)]
        at = start + size + (size & 1)
    return rate, channels, b""


def wave(rate: int, channels: int, samples: bytes) -> bytes:
    """A WAV of the samples, for the player."""
    head = struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", 36 + len(samples), b"WAVE", b"fmt ", 16, 1,
                       channels, rate, rate * channels * 2, channels * 2, 16, b"data", len(samples))
    return head + samples


def verdict(status: int | None, text: str = "") -> str:
    """works | wrong | quota | credit | offline | other, from Google's error table."""
    if status is None:
        return "offline"
    if status == 200:
        return "works"
    if status in (401, 403) or (status == 400 and "API_KEY_INVALID" in text):
        return "wrong"
    return {429: "quota", 402: "credit"}.get(status, "other")


def label(said: str) -> str:
    return LABELS.get(said, "cevap vermedi")


class SpeechProblem(Exception):
    """Google gave no sound: its status (None without an answer) and the start of what it said."""

    def __init__(self, status: int | None, text: str = ""):
        super().__init__(f"Google sesi: {status}")
        self.status, self.text = status, text


def ask_google(key: str, text: str, voice_name: str, model: str, keep_off: bool) -> bytes:
    """The WAV of a line. The key goes only into the header and never into the log."""
    request = urllib.request.Request(
        ADDRESS, data=json.dumps(body(text, voice_name, model, keep_off)).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": key}, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=10) as answer:
            sound = audio(json.loads(answer.read().decode("utf-8")))
    except urllib.error.HTTPError as error:
        raise SpeechProblem(error.code, error.read(4096).decode("utf-8", "replace")) from None
    except (urllib.error.URLError, OSError):
        raise SpeechProblem(None) from None
    except ValueError:
        raise SpeechProblem(0, "not json") from None
    if sound is None:
        raise SpeechProblem(0, "no sound")    # an answer without sound is no success
    return wave(*pcm(sound))


# the voices ------------------------------------------------------------------------------------
class DeviceVoice:
    """The computer's own Turkish voice: free and without internet, a little robotic."""

    def __init__(self, speech=None, voices: list | None = None):
        self._speech, self._voices = speech, voices or []
        self._done, self._speaking = None, False    # what hears that the line said last ended
        if speech is None:
            self._find()
            if self._speech is not None:
                self._speech.stateChanged.connect(self._state)

    def _find(self) -> None:
        try:
            from PySide6.QtTextToSpeech import QTextToSpeech
            for engine in ("winrt", "sapi"):
                if engine not in QTextToSpeech.availableEngines():
                    continue
                speech = QTextToSpeech(engine)
                turkish = [v for v in speech.availableVoices() if v.locale().language() == QLocale.Turkish]
                if turkish:
                    self._speech, self._voices = speech, sorted(turkish, key=lambda v: v.name())
                    return
        except Exception:
            log.exception("Türkçe ses açılamadı")

    @property
    def ready(self) -> bool:
        return self._speech is not None

    def say(self, text: str, number: int, speed: float, done=None) -> None:
        """Says a line; done hears once that it ended (or could not be said)."""
        if self._speech is None:
            if done:
                done()
            return
        self._done, self._speaking = None, False
        self._speech.stop()
        if self._voices:
            self._speech.setVoice(self._voices[number % len(self._voices)])
        self._speech.setPitch(max(-1.0, min(1.0, (pitch(number) - 1) * 2)))
        self._speech.setRate(max(-1.0, min(1.0, speed - 1)))
        self._done = done
        self._speech.say(text)

    def _state(self, state) -> None:
        from PySide6.QtTextToSpeech import QTextToSpeech
        if state == QTextToSpeech.State.Speaking:
            self._speaking = True
        elif state in (QTextToSpeech.State.Ready, QTextToSpeech.State.Error) and self._speaking and self._done:
            done, self._done, self._speaking = self._done, None, False
            done()

    def stop(self) -> None:
        self._done, self._speaking = None, False
        if self._speech is not None:
            self._speech.stop()


def has_turkish_voice() -> bool:
    return DeviceVoice().ready


class GeminiVoice(QObject):
    """Google's speech model with the player's own key. Sounds are asked off the window's thread
    and played on it; the last six are kept, so a line asked ahead plays at once."""
    _arrived = Signal(int, object)      # the turn and its Future, on the window's thread

    def __init__(self, key: str, fetch=None, player=None):
        super().__init__()
        self._key, self._fetch_one = key, fetch or ask_google
        self._lock, self._ready = threading.Lock(), OrderedDict()
        self._pool = ThreadPoolExecutor(2, thread_name_prefix="dublaj")
        self._turn, self._model, self._keep_off = 0, 0, True
        self._waiting: dict[int, tuple] = {}
        self._player = player
        self._arrived.connect(self._play_arrived)

    def prepare(self, text: str, voice_name: str) -> None:
        self._pending(text, voice_name)

    def play(self, text: str, voice_name: str, speed: float, failed, played, finished=None) -> None:
        """Plays a line (the Dubber starts one only when the one before ended); failed hears the verdict
        when no sound came, played that it came, finished that it was played to its end."""
        with self._lock:
            self._turn += 1
            mine = self._turn
        future = self._pending(text, voice_name)
        self._waiting = {mine: (speed, failed, played, finished)}
        future.add_done_callback(lambda done: self._arrived.emit(mine, done))

    def stop(self) -> None:
        with self._lock:
            self._turn += 1
        self._waiting = {}
        self._stop_player()

    def close(self) -> None:
        self.stop()
        self._pool.shutdown(wait=False, cancel_futures=True)

    def _pending(self, text: str, voice_name: str) -> Future:
        name = f"{voice_name}|{text}"
        with self._lock:
            if name in self._ready:
                return self._ready[name]
            future = self._pool.submit(self._fetch, text, voice_name)
            self._ready[name] = future
            while len(self._ready) > 6:
                self._ready.popitem(last=False)
            return future

    def _fetch(self, text: str, voice_name: str) -> bytes:
        while True:
            with self._lock:
                model, keep = MODELS[min(self._model, len(MODELS) - 1)], self._keep_off
            try:
                return self._fetch_one(self._key, text, voice_name, model, keep)
            except SpeechProblem as problem:
                with self._lock:
                    moved = problem.status == 404 and self._model < len(MODELS) - 1
                    if moved:
                        self._model += 1
                    unkept = problem.status == 400 and self._keep_off and "store" in problem.text
                    if unkept:
                        self._keep_off = False
                if not moved and not unkept:
                    raise

    def _play_arrived(self, mine: int, future: Future) -> None:
        with self._lock:
            current = mine == self._turn
        waiting = self._waiting.pop(mine, None)
        if not current or waiting is None or future.cancelled():
            return
        speed, failed, played, finished = waiting
        problem = future.exception()
        if problem is not None:
            failed(verdict(problem.status, problem.text) if isinstance(problem, SpeechProblem) else "other")
            return
        self._start(future.result(), speed, finished)
        played()

    def _start(self, sound: bytes, speed: float, finished=None) -> None:
        if self._player is None:
            self._player = _Player()
        self._player.play(sound, speed, finished)

    def _stop_player(self) -> None:
        if self._player is not None:
            self._player.stop()


class _Player:
    """Plays a WAV from memory, faster without a higher voice."""

    def __init__(self):
        from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
        self._media, self._out = QMediaPlayer(), QAudioOutput()
        self._media.setAudioOutput(self._out)
        self._buffer: QBuffer | None = None
        self._finished = None       # what hears that the sound played to its end
        self._media.mediaStatusChanged.connect(self._status)
        self._media.errorOccurred.connect(lambda *_: self._end())

    def play(self, sound: bytes, speed: float, finished=None) -> None:
        self.stop()
        self._buffer = QBuffer()
        self._buffer.setData(QByteArray(sound))
        self._buffer.open(QIODevice.ReadOnly)
        self._media.setSourceDevice(self._buffer)
        self._media.setPlaybackRate(speed)
        if hasattr(self._media, "setPitchCompensation"):
            self._media.setPitchCompensation(True)
        self._finished = finished
        self._media.play()

    def _status(self, status) -> None:
        from PySide6.QtMultimedia import QMediaPlayer
        if status in (QMediaPlayer.MediaStatus.EndOfMedia, QMediaPlayer.MediaStatus.InvalidMedia):
            self._end()

    def _end(self) -> None:
        finished, self._finished = self._finished, None
        if finished:
            finished()

    def stop(self) -> None:
        self._finished = None
        self._media.stop()


class Dubber:
    """Reads the Turkish of the spoken lines aloud, as chosen on the Dublaj page.
    heard gets Google's verdict (works | wrong | quota | credit | offline | other)."""

    def __init__(self, data: dict, heard=lambda said: None, device: DeviceVoice | None = None,
                 google: GeminiVoice | None = None):
        self.many = data.get("dub_voices", "many") != "one"
        self.speed = speed(data.get("dub_speed", "normal"))
        self.queue = DubQueue(self.speed)     # a line is said to its end; those shown meanwhile wait
        self._heard = heard
        self.device = device or DeviceVoice()
        key = data.get("gemini_key", "")
        self.google = google if google is not None else (
            GeminiVoice(key) if data.get("dub") == GOOGLE and key else None)

    def prepare(self, turkish: str, speaker: str | None) -> None:
        """Google's sound is asked as soon as the Turkish is there."""
        found = line(turkish, speaker)
        if self.google is not None and found:
            self.google.prepare(found[1], self._google_voice(found[0]))

    def say(self, turkish: str, speaker: str | None, key=None) -> None:
        """Says a line of the subtitle key, after the one being said ends. Only the subtitle is said,
        in the voice of whoever says it."""
        found = line(turkish, speaker)
        if not found:
            return
        turn = self.queue.add(found, key)
        if turn is not None:
            self._start(turn)

    def _start(self, turn: Turn) -> None:
        who, said = turn.line
        own = voice(who, DEVICE_VOICES, self.many)

        def ended() -> None:
            after = self.queue.done(turn.id)
            if after is not None:
                self._start(after)

        if self.google is None:
            self.device.say(said, own, turn.speed, ended)
            return

        def failed(why: str) -> None:
            self._heard(why)
            self.device.say(said, own, turn.speed, ended)

        self.google.play(said, self._google_voice(who), turn.speed, failed, lambda: self._heard("works"), ended)

    def stop(self) -> None:
        self.queue.clear()
        if self.google is not None:
            self.google.stop()
        self.device.stop()

    def close(self) -> None:
        if self.google is not None:
            self.google.close()
        self.device.stop()

    def _google_voice(self, speaker: str | None) -> str:
        return VOICES[voice(speaker, len(VOICES), self.many)]
