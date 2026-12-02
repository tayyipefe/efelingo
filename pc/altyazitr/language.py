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
_MIXUPS = (("rn", "m"), ("Ch", "th"), ("vv", "w"), ("I", "l"))


def _repair(word: str) -> str:
    if zipf_frequency(word, "en") >= KNOWN:
        return word
    tries = [word]
    for wrong, right in _MIXUPS:
        tries += [t.replace(wrong, right) for t in tries if wrong in t]
    best = max(tries, key=lambda t: zipf_frequency(t, "en"))
    return best if zipf_frequency(best, "en") >= KNOWN else word


def repair_words(text: str) -> str:
    return _WORD.sub(lambda match: _repair(match.group()), text)
