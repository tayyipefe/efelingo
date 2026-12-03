"""The sounds of the opening film, made of plain waves so that no file is needed."""
import io
import wave

import numpy as np

from .intro_script import CLICKS, KEYS, LENGTH, POPS, SCRATCHES, STEPS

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


def _bell(note: float, seconds: float) -> np.ndarray:
    t = _time(seconds)
    return sum(loud * np.sin(2 * np.pi * note * k * t) * np.exp(-t * fade)
               for k, loud, fade in ((1, 1, 1.4), (2.76, 0.5, 2.6), (5.4, 0.25, 4.5)))


def _wind(seconds: float) -> np.ndarray:
    t = _time(seconds)
    noise = np.random.default_rng(2).normal(size=len(t))
    smooth = np.convolve(noise, np.ones(24) / 24, mode="same")
    return smooth * (t / seconds) ** 3 * 3


def _tick(seed: int, seconds: float = 0.03, low: float = 900.0) -> np.ndarray:
    """A key or a button of the mouse."""
    t = _time(seconds)
    noise = np.random.default_rng(seed).normal(size=len(t)) * np.exp(-t * 260)
    return 0.6 * noise + np.sin(2 * np.pi * low * t) * np.exp(-t * 160)


def _pop(seconds: float = 0.12) -> np.ndarray:
    t = _time(seconds)
    pitch = 260 + 520 * np.minimum(1, t / 0.06)
    return np.sin(2 * np.pi * np.cumsum(pitch) / RATE) * np.exp(-t * 26) * np.minimum(1, t / 0.004)


def _pencil(seconds: float, seed: int) -> np.ndarray:
    """A pen on paper: bright noise in strokes."""
    t = _time(seconds)
    noise = np.random.default_rng(seed).standard_normal(len(t))
    bright = noise - np.convolve(noise, np.ones(7) / 7, "same")
    strokes = 0.35 + 0.65 * np.abs(np.sin(2 * np.pi * 4.6 * t)) ** 0.7
    return bright * strokes * np.minimum(1, t / 0.03) * np.minimum(1, (seconds - t) / 0.05)


def _pluck(note: float, seconds: float = 0.7) -> np.ndarray:
    """One bar of a marimba."""
    t = _time(seconds)
    return (np.sin(2 * np.pi * note * t) * np.exp(-t * 6)
            + 0.35 * np.sin(2 * np.pi * note * 3.93 * t) * np.exp(-t * 18)
            ) * np.minimum(1, t / 0.003)


def _slide(seconds: float) -> np.ndarray:
    t = _time(seconds)
    pitch = 240 + 420 * (t / seconds) ** 1.5
    return np.sin(2 * np.pi * np.cumsum(pitch) / RATE) * np.sin(np.pi * t / seconds) ** 0.8


BEAT = 0.25          # seconds
# C, A minor, F and G, one bar of eight beats each
TUNE = ((261.6, 329.6, 392.0, 523.3), (220.0, 261.6, 329.6, 440.0),
        (174.6, 261.6, 349.2, 440.0), (196.0, 293.7, 392.0, 493.9))
ORDER = (0, 2, 1, 3, 2, 1, 3, 2)


def _music(track: np.ndarray, start: float, end: float) -> None:
    for n in range(int((end - start) / BEAT)):
        chord = TUNE[n // 8 % len(TUNE)]
        loud = 0.5 + 0.5 * min(1.0, n / 12)
        _add(track, start + n * BEAT, _pluck(2 * chord[ORDER[n % 8]]), 0.13 * loud)
        if n % 4 == 0:
            _add(track, start + n * BEAT, _pluck(chord[0] / 2, 1.1), 0.3 * loud)
        if n % 4 == 2 and n >= 8:
            _add(track, start + n * BEAT, _tick(n, 0.05, 3200), 0.06)


def make_sound() -> bytes:
    """A WAV file in memory."""
    track = np.zeros(int(LENGTH * RATE))
    t = np.arange(len(track)) / RATE
    end = STEPS["color"].start
    _music(track, 0.3, end)
    for n, at in enumerate(KEYS):
        _add(track, at, _tick(n, low=700 + 40 * (n % 3)), 0.42)
    for n, at in enumerate(CLICKS):
        _add(track, at, _tick(20 + n, low=1500), 0.4)
        _add(track, at + 0.07, _tick(50 + n, low=1900), 0.25)
    for n, (at, until) in enumerate(SCRATCHES):
        _add(track, at, _pencil(until - at, n), 0.11)
    for at in POPS:
        _add(track, at, _pop(), 0.55)
    _add(track, STEPS["grow"].start, _slide(STEPS["grow"].end - STEPS["grow"].start), 0.2)
    for n in range(5):
        _add(track, STEPS["rings"].start + n * 0.05, _bell(1500 + 160 * n, 0.25), 0.1)
    for n, note in enumerate((261.6, 392.0, 523.3, 659.3, 784.0, 1046.5)):
        _add(track, end + 0.045 * n, _bell(note, 1.0), 0.16)
        _add(track, end + 0.045 * n, _pluck(note, 1.0), 0.22)
    _add(track, end, _drum(0.9, 50), 0.45)
    track *= np.minimum(1, (LENGTH - t) / 0.4)
    return _wav(track, PEAK)


WAY_OUT = 2.1        # seconds


def make_whoosh() -> bytes:
    """The notebook comes out of the name, lands and opens with the rustle of paper."""
    track = np.zeros(int(WAY_OUT * RATE))
    t = np.arange(len(track)) / RATE
    _add(track, 0, _wind(0.75), 0.4)
    _add(track, 0.76, _drum(0.6, 56), 0.4)
    for k, long in enumerate((0.34, 0.22, 0.16)):
        _add(track, 0.85 + 0.24 * k, _rustle(long, k), 0.3 - 0.07 * k)
    for k, note in enumerate((523.3, 784.0, 1046.5)):
        _add(track, 1.2 + 0.07 * k, _bell(note, 0.8), 0.22)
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
