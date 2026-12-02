"""Short everyday lines, translated by hand: shown at once in every game."""
import re
from difflib import SequenceMatcher
from pathlib import Path

from .packs import squeeze

FILE = Path(__file__).resolve().parent.parent / "phrases" / "ortak.txt"
FUZZY_LENGTH = 11      # shorter lines must match letter by letter
FUZZY = 0.9
MARGIN = 0.06


def _load() -> list[tuple[str, str]]:
    pairs = []
    for row in FILE.read_text(encoding="utf-8").splitlines():
        if row.strip() and not row.startswith("#"):
            english, turkish = row.split(" = ", 1)
            pairs.append((english.strip(), turkish.strip()))
    return pairs


def _same(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("’", "'")).strip().lower()


PHRASES = _load()
_EXACT = {_same(english): turkish for english, turkish in PHRASES}
_LETTERS: dict[str, str] = {}
for _english, _turkish in PHRASES:
    _LETTERS.setdefault(squeeze(_english), _turkish)


def _ending(text: str, turkish: str) -> str:
    """An exclamation stays one; a question never becomes a statement."""
    if text.rstrip().endswith("!") and turkish.endswith("."):
        return turkish[:-1] + "!"
    return turkish


def common_phrase(text: str) -> str | None:
    """Turkish of an everyday line, or None. Menu words without a sentence are left alone."""
    if text.isupper() or not (re.search(r"[.!?…]['\"”’]?\s*$", text) or len(text.split()) >= 3):
        return None
    found = _EXACT.get(_same(text))
    if found:
        return found
    key = squeeze(text)
    found = _LETTERS.get(key)
    if found:
        return _ending(text, found)
    if len(key) < FUZZY_LENGTH:
        return None
    best = second = 0.0
    answer = None
    for other, turkish in _LETTERS.items():
        if abs(len(other) - len(key)) > 2:
            continue
        alike = SequenceMatcher(None, key, other, autojunk=False).ratio()
        if alike > best:
            if turkish != answer:
                second = best
            best, answer = alike, turkish
        elif alike > second and turkish != answer:
            second = alike
    return _ending(text, answer) if best >= FUZZY and best - second >= MARGIN else None
