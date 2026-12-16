# SPDX-License-Identifier: AGPL-3.0-only
"""Tells a translation that must not be shown or kept: a copy, a note of the model, lost buttons or names.

The phones do the same with differs() in Translator.kt and Translation.swift; this one also knows the
notes a language model writes instead of a translation.
"""
import re

from .buttons import TOKEN, plain
from .packs import squeeze
from .text_logic import split_speaker

MAX_LEFT_ENGLISH = 0.34   # share of words a translation may leave in English
MAX_GARBLED = 0.4         # share of signs that are neither letters, digits nor spaces
EXTRA_LINES = 2           # lines a translation may have more than the English
FEW_WORDS = 3             # a title this short may keep a term in English ("JEDI KNIGHT", "Film Grain")

# notes a model writes instead of the translation, in Turkish and in English
_NOTES = re.compile(
    r"^\s*(çeviri|türkçesi|işte çeviri\w*|translation)\s*:|"
    r"çeviremem|çevrilemez|çeviremiyorum|yardımcı olamam|"
    r"\b(i\s+can(not|'t)|i\s+am\s+unable|as\s+an\s+ai|language\s+model|sorry)\b",
    re.IGNORECASE)


def differs(turkish: str, english: str) -> bool:
    """A translation that leaves much of the English as it is is no translation."""
    if not turkish.strip() or squeeze(turkish) == squeeze(english):
        return False
    # names stay as they are: capital letters inside a normal sentence
    names = set() if english.isupper() else {
        squeeze(w) for w in english.split()[1:] if w[:1].isupper()}
    known = {squeeze(w) for w in english.split()} - names
    # numbers are no English: "LEVEL 2046" may well be "2046. KAT"
    words = [squeeze(w) for w in turkish.split() if len(squeeze(w)) >= 4 and not squeeze(w).isdigit()]
    left = sum(w in known for w in words)
    return not words or left <= MAX_LEFT_ENGLISH * len(words)


def _stutters(text: str) -> bool:
    words = [squeeze(w) for w in text.split() if squeeze(w)]
    return any(a == b == c for a, b, c in zip(words, words[1:], words[2:]))


def _garbled(text: str) -> bool:
    signs = [c for c in text if not c.isspace()]
    odd = sum(not (c.isalnum() or c in ".,;:!?'\"()-[]…") for c in signs)
    return bool(signs) and odd > MAX_GARBLED * len(signs)


def _holds(text: str, name: str) -> bool:
    """The name as whole words; accents and Turkish endings do not count: SENATÖR SEJAN holds
    Senator Sejan, CAL'I holds Cal."""
    def words(line: str) -> str:
        return " ".join(squeeze(re.split(r"['’]", w)[0]) for w in line.split())
    found = words(name)
    return bool(found) and f" {found} " in f" {words(text)} "


def problem(turkish: str, english: str, names=()) -> str | None:
    """Why the answer is no good, in one word; None when it may be shown and kept."""
    if not turkish.strip():
        return "boş"
    if _NOTES.search(turkish):
        return "model"
    if _garbled(turkish):
        return "bozuk"
    if _stutters(turkish):
        return "tekrar"
    if sorted(TOKEN.findall(english)) != sorted(TOKEN.findall(turkish)):
        return "düğme"
    if turkish.count("\n") > english.count("\n") + EXTRA_LINES:
        return "satır"
    # a label before a colon ("Quality:", "SKILL LEARNED:") is translated, so only known names are held
    for name in names:
        if _holds(english, name) and not _holds(turkish, name):
            return "isim"
    # the speaker's name is kept by the rule above; only what is said is judged
    english_words = plain(split_speaker(english)[1])
    turkish_words = plain(split_speaker(turkish)[1])
    if squeeze(english_words) == squeeze(turkish_words):
        # a name or a number alone may stay as it is; a sentence may not
        return "aynı" if len(english_words.split()) > 2 else None
    if len(english_words.split()) > FEW_WORDS and not differs(turkish_words, english_words):
        return "İngilizce"
    return None
