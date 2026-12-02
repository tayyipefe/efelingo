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
