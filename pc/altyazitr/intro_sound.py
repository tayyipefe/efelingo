"""The music of the opening film, made of plain waves so that no file is needed."""
import io
import wave

import numpy as np

from .intro_script import LENGTH, SCENES

RATE = 22050
PEAK, SOFT = 0.5, 0.3


def _add(track: np.ndarray, at: float, part: np.ndarray, loud: float) -> None:
    start = int(at * RATE)
    end = min(len(track), start + len(part))
    if end > start:
        track[start:end] += loud * part[:end - start]


def _time(seconds: float) -> np.ndarray:
    return np.arange(int(seconds * RATE)) / RATE


def _drum(seconds: float = 1.0, low: float = 46.0) -> np.ndarray:
    t = _time(seconds)
    pitch = low + 70 * np.exp(-t * 22)
    body = np.sin(2 * np.pi * np.cumsum(pitch) / RATE) * np.exp(-t * 4.5)
    noise = np.random.default_rng(1).normal(size=len(t)) * np.exp(-t * 45)
    return body + 0.25 * noise


def _brass(notes: list[float], seconds: float) -> np.ndarray:
    t = _time(seconds)
    sound = np.zeros(len(t))
    for note in notes:
        for k in range(1, 9):
            shade = 1 / k ** 1.3 * np.minimum(1, t * (7 - 0.5 * k))     # opens slowly, like a horn
            sound += shade * np.sin(2 * np.pi * note * k * t * (1 + 0.0007 * np.sin(5 * t + k)))
    return sound * np.minimum(1, t / 0.12) * np.minimum(1, (seconds - t) / 0.35) / len(notes)


def _bell(note: float, seconds: float) -> np.ndarray:
    t = _time(seconds)
    return sum(loud * np.sin(2 * np.pi * note * k * t) * np.exp(-t * fade)
               for k, loud, fade in ((1, 1, 1.4), (2.76, 0.5, 2.6), (5.4, 0.25, 4.5)))


def _wind(seconds: float) -> np.ndarray:
    t = _time(seconds)
    noise = np.random.default_rng(2).normal(size=len(t))
    smooth = np.convolve(noise, np.ones(24) / 24, mode="same")
    return smooth * (t / seconds) ** 3 * 3


def make_sound() -> bytes:
    """A WAV file in memory."""
    track = np.zeros(int(LENGTH * RATE))
    t = np.arange(len(track)) / RATE
    swell = 0.6 + 0.4 * np.sin(2 * np.pi * t / 5)
    track += 0.10 * swell * sum(np.sin(2 * np.pi * f * t) for f in (55.0, 82.4, 110.3))
    for at, notes in ((0.25, [146.8, 220.0, 293.7]), (1.05, [174.6, 261.6, 349.2]),
                      (1.8, [196.0, 293.7, 392.0, 493.9])):
        _add(track, at, _brass(notes, 1.0), 0.5)
        _add(track, at, _drum(), 0.6)
    for i, scene in enumerate(s for s in SCENES if s.kind == "credit"):
        _add(track, scene.start, _drum(low=52 if i % 2 else 44), 0.75)
        _add(track, scene.start, _bell(587.3 if i % 2 else 440.0, 0.9), 0.08)
        _add(track, scene.start, _brass([73.4, 110.0 + 5 * i], 0.7), 0.22)
    for scene in SCENES:
        if scene.kind == "star":
            _add(track, scene.start - 1.1, _wind(1.1), 0.5)
            _add(track, scene.start, _drum(1.4, 40), 1.1)
            _add(track, scene.start, _brass([146.8, 220.0, 349.2], 1.4), 0.45)
        if scene.kind == "title":
            _add(track, scene.start - 0.5, _wind(0.5), 0.4)
            _add(track, scene.start, _drum(2.0, 36), 1.3)
            _add(track, scene.start, _brass([146.8, 220.0, 293.7, 370.0, 440.0], 2.9), 0.75)
            for k, note in enumerate((587.3, 740.0, 880.0, 1174.7)):
                _add(track, scene.start + 0.25 + 0.16 * k, _bell(note, 2.2), 0.10)
    track *= np.minimum(1, (LENGTH - t) / 0.8)
    return _wav(track, PEAK)


WAY_OUT = 2.1        # seconds


def make_whoosh() -> bytes:
    """A notebook comes out of the film, lands and opens with the rustle of paper."""
    track = np.zeros(int(WAY_OUT * RATE))
    t = np.arange(len(track)) / RATE
    _add(track, 0, _wind(0.6), 0.5)
    _add(track, 0.7, _drum(0.7, 52), 0.45)
    for k, long in enumerate((0.34, 0.22, 0.16)):
        _add(track, 0.95 + 0.24 * k, _rustle(long, k), 0.3 - 0.07 * k)
    for k, note in enumerate((587.3, 880.0, 1174.7)):
        _add(track, 1.25 + 0.07 * k, _bell(note, 0.7), 0.24)
    return _wav(track * np.minimum(1, (WAY_OUT - t) / 0.4), SOFT)


def _rustle(seconds: float, seed: int) -> np.ndarray:
    """Paper: noise without its low tones that comes and goes."""
    noise = np.random.default_rng(seed + 3).standard_normal(int(seconds * RATE))
    bright = noise - np.convolve(noise, np.ones(9) / 9, "same")
    return bright * np.sin(np.pi * np.linspace(0, 1, len(bright))) ** 1.6 * 0.5


def _wav(track: np.ndarray, peak: float) -> bytes:
    track = track * (peak / np.abs(track).max())
    out = io.BytesIO()
    with wave.open(out, "wb") as sound:
        sound.setnchannels(1)
        sound.setsampwidth(2)
        sound.setframerate(RATE)
        sound.writeframes((track * 32767).astype("<i2").tobytes())
    return out.getvalue()
