"""Tells Turkish screen text apart from English, so it is not translated again."""
import re

from wordfreq import zipf_frequency

MARGIN = 1.0  # how much more common the words must be in Turkish (zipf scale)
_WORD = re.compile(r"[^\W\d_]{2,}")


def looks_turkish(text: str) -> bool:
    scores = []
    for word in _WORD.findall(text):
        english, turkish = zipf_frequency(word, "en"), zipf_frequency(word, "tr")
        if english or turkish:  # misread words are unknown to both and say nothing
            scores.append(turkish - english)
    return bool(scores) and sum(scores) / len(scores) > MARGIN


KNOWN = 3.0  # words at least this common count as real English
# letter groups Windows OCR mixes up, tried alone and then together
_MIXUPS = (("rn", "m"), ("Ch", "th"), ("vv", "w"), ("I", "l"), ("ö", "d"), ("Ö", "D"),
           ("rz", "r"), ("1", "l"), ("1", "i"), ("0", "o"))
_TOKEN = re.compile(r"[^\W_]{2,}")


def _repair(word: str) -> str:
    digits = any(c.isdigit() for c in word)  # wordfreq scores mixed words like "w1ll" too high
    if not any(c.isalpha() for c in word):
        return word
    if not digits and zipf_frequency(word, "en") >= KNOWN:
        return word
    tries = [word]
    for wrong, right in _MIXUPS:
        tries += [t.replace(wrong, right) for t in tries if wrong in t]
    tries = [t for t in tries if t.isalpha()]
    best = max(tries, key=lambda t: zipf_frequency(t, "en"), default=word)
    return best if best.isalpha() and zipf_frequency(best, "en") >= KNOWN else word


def real_word(word: str) -> bool:
    return zipf_frequency(word, "en") >= KNOWN


def english_share(text: str) -> float:
    """Share of the words that are real English; used to pick the better reading."""
    words = _WORD.findall(text)
    return sum(zipf_frequency(w, "en") >= KNOWN for w in words) / len(words) if words else 0.0


def repair_words(text: str) -> str:
    return _TOKEN.sub(lambda match: _repair(match.group()), text)
