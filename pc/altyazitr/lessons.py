# SPDX-License-Identifier: AGPL-3.0-only
"""The game's lines and their words, kept only on this computer to learn English from, as LessonBook.kt on the
Android phone and LessonBook.swift on the iPhone: each word has its Turkish meaning and a box that says how well it is
known, as on flash cards. A meaning comes from the translator inside this computer, word by word, or from the English
teacher (Gemini, see teacher.py), who reads the whole line: a line it checked has a right Turkish and each word's
meaning in that line (Sense), and those meanings are "sure". The file Anki reads is made here too."""
import json
import random as randoms
import re
import threading
import time
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Callable

from .english_words import COMMON
from .packs import squeeze
from .text_logic import split_speaker


@dataclass(frozen=True)
class Sense:
    """The teacher's word on a word in a line: what it means there, its dictionary form, its kind and a short note."""
    meaning: str
    base: str = ""
    kind: str = ""
    note: str = ""


@dataclass(frozen=True)
class Line:
    english: str
    turkish: str
    game: str
    at: int
    checked: bool = False                       # the teacher read it: its Turkish and senses are the teacher's
    senses: dict[str, Sense] = field(default_factory=dict, hash=False)


@dataclass(frozen=True)
class Token:
    text: str
    key: str | None          # the word to learn; None for little words and names


@dataclass(frozen=True)
class Quiz:
    word: str
    line: Line
    options: list[str]
    answer: int


@dataclass(frozen=True)
class Card:
    """A word for Anki: its Turkish, and the last line of the game it came in with that line's Turkish."""
    word: str
    meaning: str
    english: str
    turkish: str
    base: str = ""          # its dictionary form, when it is another word
    kind: str = ""


@dataclass(frozen=True)
class Tally:
    lines: int
    words: int
    learned: int


class _Word:
    __slots__ = ("seen", "box", "due", "asked", "meaning", "sure")

    def __init__(self):
        self.seen, self.box, self.due, self.asked = 0, 0, 0, 0
        self.meaning: str | None = None   # None: not asked of the translator yet; "": it gave no meaning
        self.sure = False                 # the meaning is the teacher's, which the translator's does not replace


def _now() -> int:
    return int(time.time() * 1000)


_MARKS = ".!?,;:\"'"
_WORD = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)*")
_SENTENCE_END = re.compile(r"[.!?…][\"'”’)]*\s*$")

# little words that carry no meaning of their own to learn
_LITTLE = frozenset("""
a an the and or but if so of to in on at by for from with as is am are was were be been being do does did have has had
i you he she it we they me him her us them my your his its our their mine yours this that these those there here what who
which when where why how not no yes oh ok okay ah uh um hmm hey yeah just very too all any some can could will would
shall should may might must i'm you're he's she's it's we're they're i've you've we've they've i'll you'll he'll she'll
we'll they'll i'd you'd he'd she'd we'd they'd don't doesn't didn't can't won't isn't aren't wasn't weren't hasn't haven't
hadn't let's that's there's what's who's here's then than also s t ll re ve d
""".split())


def _turkish_lower(text: str) -> str:
    """Lower case as in Turkish: I is ı and İ is i."""
    return text.replace("I", "ı").replace("İ", "i").lower()


def plain(text: str) -> str:
    """A meaning as the book keeps it: small letters, no marks around it."""
    return _turkish_lower(text.strip().strip(_MARKS).strip())


class LessonBook:
    MOST_LINES = 400
    MOST_WORDS = 3000
    GROWS_WITHIN = 60_000   # a line read again within this time, longer and with the last one's letters first, grew
    GROWN_FROM = 8          # letters the start of a grown line needs, so that "Yes." and "Yes, sir." stay two lines
    LEARNED = 3
    # how long a word waits in each box before it is asked again: now, 10 minutes, 1, 3, 7 and 21 days
    WAITS = (0, 10 * 60_000, 86_400_000, 3 * 86_400_000, 7 * 86_400_000, 21 * 86_400_000)

    def __init__(self, path: Path | None, clock: Callable[[], int] = _now):
        self._path, self._clock = Path(path) if path else None, clock
        self._lock = threading.RLock()
        self._lines: list[Line] = []
        self._words: dict[str, _Word] = {}       # in the order first heard
        self._heard: set[str] = set()
        self._load()

    # the lines ------------------------------------------------------------------------
    def record(self, english: str, turkish: str, game: str = "") -> bool:
        """Keeps a line the game said with its Turkish; False when nothing changed or it has no word to learn. A newer
        Turkish of a kept line takes the old one's place, and so does a line that grew from the last one."""
        with self._lock:
            en = split_speaker(english.strip())[1].strip()
            tr = split_speaker(turkish.strip())[1].strip()
            keys = self.keys(en)
            if not tr or not keys:
                return False
            key = squeeze(en)
            if key in self._heard:
                # the same line again: its newer Turkish (the answer to the whole line, or a better one) is kept
                at = next((n for n in range(len(self._lines) - 1, -1, -1)
                           if squeeze(self._lines[n].english) == key), None)
                if at is None or self._lines[at].checked or squeeze(self._lines[at].turkish) == squeeze(tr):
                    return False        # the teacher's Turkish of a line stays
                old = self._lines[at]
                self._lines[at] = Line(old.english, tr, old.game, old.at)
                self._save()
                return True
            last = self._lines[-1] if self._lines else None
            start = squeeze(last.english) if last else ""
            lately = last is not None and self._clock() - last.at < self.GROWS_WITHIN
            if lately and len(key) < len(start) and start.startswith(key):
                return False        # a piece of the last line read once more is no line of its own
            if lately and len(start) >= self.GROWN_FROM and len(key) > len(start) and key.startswith(start):
                # the line grew on the screen ("Stay close to the" -> "Stay close to the ship."): it takes its start's place
                before = set(self.keys(last.english))
                self._lines[-1] = Line(en, tr, game, last.at)
                self._heard.discard(start)
                self._heard.add(key)
                for word in keys:
                    if word not in before:
                        self._word(word).seen += 1
                if len(self._words) > self.MOST_WORDS:
                    self._forget_rare_words()
                self._save()
                return True
            self._heard.add(key)
            self._lines.append(Line(en, tr, game, self._clock()))
            while len(self._lines) > self.MOST_LINES:
                self._heard.discard(squeeze(self._lines.pop(0).english))
            for key in keys:
                self._word(key).seen += 1
            if len(self._words) > self.MOST_WORDS:
                self._forget_rare_words()
            self._save()
            return True

    def lines(self) -> list[Line]:
        with self._lock:
            return list(self._lines)

    # the meanings -----------------------------------------------------------------------
    def meaning(self, key: str) -> str | None:
        with self._lock:
            return self._meaning_of(key)

    def _meaning_of(self, key: str) -> str | None:
        word = self._words.get(key)
        return word.meaning if word is not None and word.meaning else None

    def meaning_in(self, line: Line, key: str) -> str | None:
        """What a word means in this line: the teacher's meaning there, else the word's own."""
        sense = line.senses.get(key)
        return sense.meaning if sense is not None and sense.meaning else self.meaning(key)

    @staticmethod
    def sense(line: Line, key: str) -> Sense | None:
        """The teacher's word on a word of this line, when it read the line."""
        return line.senses.get(key)

    def define(self, key: str, answer: str) -> None:
        """The translator's answer for one word; an answer that is the word itself (a name, a made-up word) means
        none. A meaning the teacher gave stays."""
        with self._lock:
            word = self._words.get(key)
            if word is None or word.sure:
                return
            meaning = plain(answer)
            word.meaning = "" if meaning.lower() == key or not meaning.strip() else meaning
            self._save()

    def teach(self, english: str, turkish: str, senses: dict[str, Sense]) -> bool:
        """The teacher's answer for a line: its Turkish (a blank one keeps the old) and what its words mean in it. A
        word without a sure meaning takes the one it has here; False when the book has no such line."""
        with self._lock:
            key = squeeze(split_speaker(english.strip())[1])
            own = set(self.keys(english))
            kept = {k: replace(s, meaning=plain(s.meaning)) for k, s in senses.items() if k in own}
            found = False
            for n, line in enumerate(self._lines):
                if squeeze(line.english) == key:
                    self._lines[n] = replace(line, turkish=turkish.strip() or line.turkish, checked=True, senses=kept)
                    found = True
            if not found:
                return False
            for k, sense in kept.items():
                word = self._words.get(k)
                if word is None or (word.sure and word.meaning):
                    continue
                word.meaning, word.sure = sense.meaning, True
            self._save()
            return True

    def unchecked(self, count: int) -> list[Line]:
        """Lines the teacher did not read yet, the newest first."""
        with self._lock:
            return [line for line in reversed(self._lines) if not line.checked][:count]

    def lines_of(self, keys: list[str]) -> list[Line]:
        """For each of these words its last line the teacher did not read, each line once, in the book's order."""
        with self._lock:
            wanted, last = set(keys), {}
            for n, line in enumerate(self._lines):
                if not line.checked:
                    for k in self.keys(line.english):
                        if k in wanted:
                            last[k] = n
            return [self._lines[n] for n in sorted(set(last.values()))]

    def line_of(self, english: str) -> Line | None:
        """The kept line with this English, whatever its marks."""
        with self._lock:
            key = squeeze(split_speaker(english.strip())[1])
            return next((l for l in reversed(self._lines) if squeeze(l.english) == key), None)

    def unsure(self, keys: list[str]) -> list[str]:
        """Of these words, the ones in the book without the teacher's meaning."""
        with self._lock:
            return [k for k in keys if k in self._words and not self._words[k].sure]

    def undefined(self, count: int) -> list[str]:
        """Words still without a meaning, the most seen first."""
        with self._lock:
            waiting = [k for k, w in self._words.items() if w.meaning is None]
            return sorted(waiting, key=lambda k: -self._words[k].seen)[:count]

    def missing(self, keys: list[str]) -> list[str]:
        """Of these words, the ones in the book the translator was not asked about yet."""
        with self._lock:
            return [k for k in keys if k in self._words and self._words[k].meaning is None]

    # the answers ---------------------------------------------------------------------------
    def answer(self, key: str, right: bool) -> bool:
        """A right answer puts the word in the next box, which waits longer; a wrong one puts it back to the first.
        True when this answer made the word a learned one."""
        with self._lock:
            word = self._words.get(key)
            if word is None:
                return False
            word.asked += 1
            before = word.box
            word.box = min(word.box + 1, len(self.WAITS) - 1) if right else 0
            word.due = self._clock() + self.WAITS[word.box]
            self._save()
            return before < self.LEARNED <= word.box

    def box(self, key: str) -> int:
        with self._lock:
            word = self._words.get(key)
            return word.box if word else 0

    def due(self, key: str) -> int:
        with self._lock:
            word = self._words.get(key)
            return word.due if word else 0

    def quiz(self, random: randoms.Random, avoid: set[str] | frozenset[str] = frozenset()) -> Quiz | None:
        """A word to ask with its line and four meanings to choose from: first a word answered wrong or due again,
        then the most seen new word, else the one due soonest; the words in `avoid` (just asked) only when there is
        no other. None while fewer than four words have a meaning."""
        with self._lock:
            known = self._asked()
            if len(known) < 4:
                return None
            line_of = self._last_lines()
            now, w = self._clock(), self._words
            every = [k for k in known if k in line_of]
            asking = [k for k in every if k not in avoid] or every
            again = [k for k in asking if w[k].asked > 0 and w[k].due <= now]
            fresh = [k for k in asking if w[k].asked == 0]
            if again:
                pick = min(again, key=lambda k: (w[k].box, w[k].due))
            elif fresh:
                pick = min(fresh, key=lambda k: -w[k].seen)
            elif asking:
                pick = min(asking, key=lambda k: w[k].due)
            else:
                return None
            line = line_of[pick]
            right = self.meaning_in(line, pick)
            own = {right, self._meaning_of(pick)}      # the word's other meanings would be right as well
            others = list(dict.fromkeys(m for m in (self._meaning_of(k) for k in known if k != pick) if m not in own))
            random.shuffle(others)
            if len(others) < 3:
                return None
            options = others[:3] + [right]
            random.shuffle(options)
            return Quiz(pick, line, options, options.index(right))

    def pairs(self, random: randoms.Random, count: int = 5) -> list[tuple[str, str]] | None:
        """Five words to match with their meanings, all meanings different: the words answered wrong or due again
        first, then the most seen new ones, then those due soonest. None while fewer than four words have a
        meaning."""
        with self._lock:
            now, w = self._clock(), self._words

            def rank(k: str):
                turn = 0 if w[k].asked > 0 and w[k].due <= now else 1 if w[k].asked == 0 else 2
                return turn, w[k].box, -w[k].seen, w[k].due

            picked: dict[str, str] = {}          # meaning to word, so no meaning comes twice
            for key in sorted(self._asked(), key=rank):
                if len(picked) == count:
                    break
                picked.setdefault(self._meaning_of(key), key)
            if len(picked) < 4:
                return None
            found = [(key, meaning) for meaning, key in picked.items()]
            random.shuffle(found)
            return found

    # what the notebook shows --------------------------------------------------------------
    def new_words(self, since: int) -> int:
        """How many words were heard for the first time at `since` or later."""
        with self._lock:
            first: dict[str, int] = {}
            for line in self._lines:
                for key in self.keys(line.english):
                    first.setdefault(key, line.at)
            return sum(1 for at in first.values() if at >= since)

    def frequent(self, count: int) -> list[tuple[str, int]]:
        """The words heard most, with how many lines had them."""
        with self._lock:
            most = sorted(self._words, key=lambda k: -self._words[k].seen)[:count]
            return [(k, self._words[k].seen) for k in most]

    def frequent_fresh(self, count: int) -> list[tuple[str, int]]:
        """The words heard most that are not among the most common English words."""
        return [(k, n) for k, n in self.frequent(60) if k not in COMMON][:count]

    def known(self) -> int:
        """How many words have a meaning: the cards Anki would get."""
        with self._lock:
            return sum(1 for k in self._words if self._meaning_of(k))

    def cards(self) -> list[Card]:
        """Every word with a meaning, in the order first heard, with its meaning in the line shown."""
        with self._lock:
            last = self._last_lines()
            cards = []
            for k in self._words:
                if not self._meaning_of(k):
                    continue
                line = last.get(k)
                if line is None:
                    cards.append(Card(k, self._meaning_of(k), "", ""))
                    continue
                sense = line.senses.get(k)
                cards.append(Card(k, self.meaning_in(line, k), line.english, line.turkish,
                                  sense.base if sense and sense.base != k else "", sense.kind if sense else ""))
            return cards

    def _asked(self) -> list[str]:
        """The words to ask, those with a meaning: only the sure ones once four are sure, so that the translator's
        guesses are not asked beside the teacher's."""
        known = [k for k in self._words if self._meaning_of(k)]
        sure = [k for k in known if self._words[k].sure]
        return sure if len(sure) >= 4 else known

    def _last_lines(self) -> dict[str, Line]:
        """Each word's last line, a line the teacher read before one it did not."""
        last: dict[str, Line] = {}
        for line in self._lines:
            for key in self.keys(line.english):
                if line.checked or key not in last or not last[key].checked:
                    last[key] = line
        return last

    def tally(self) -> Tally:
        """Lines, words, and words in the fourth box or later: answered right three times in a row."""
        with self._lock:
            return Tally(len(self._lines), len(self._words),
                         sum(1 for w in self._words.values() if w.box >= self.LEARNED))

    def clear(self) -> None:
        with self._lock:
            self._lines.clear()
            self._words.clear()
            self._heard.clear()
            if self._path is not None:
                self._path.unlink(missing_ok=True)

    def _word(self, key: str) -> _Word:
        if key not in self._words:
            self._words[key] = _Word()
        return self._words[key]

    def _forget_rare_words(self) -> None:
        """Many words seen once are dropped first, never one being learned."""
        rare = sorted((k for k, w in self._words.items() if w.asked == 0), key=lambda k: self._words[k].seen)
        for key in rare[:len(self._words) - self.MOST_WORDS]:
            del self._words[key]

    # the file (kept only on this computer) -------------------------------------------------
    def _load(self) -> None:
        if self._path is None or not self._path.exists():
            return
        try:
            saved = json.loads(self._path.read_text(encoding="utf-8"))
            lines = [Line(str(one["e"]), str(one["t"]), str(one.get("g", "")), int(one["at"]), bool(one.get("c")),
                          {str(k): Sense(str(s.get("m", "")), str(s.get("b", "")), str(s.get("k", "")),
                                         str(s.get("n", ""))) for k, s in (one.get("s") or {}).items()})
                     for one in saved["lines"]]
            words = {str(one["k"]): (int(one["n"]), int(one["b"]), int(one["d"]), int(one["a"]), one.get("m"),
                                     bool(one.get("u"))) for one in saved["words"]}
        except (OSError, ValueError, KeyError, TypeError):
            return          # a broken file is started again rather than stopping the program
        self._lines = lines
        self._heard = {squeeze(line.english) for line in lines}
        for key, (seen, box, due, asked, meaning, sure) in words.items():
            word = self._word(key)
            word.seen, word.box, word.due, word.asked = seen, box, due, asked
            word.meaning = meaning if isinstance(meaning, str) else None
            word.sure = sure and word.meaning is not None

    def _save(self) -> None:
        if self._path is None:
            return
        def line(l: Line) -> dict:
            one = {"e": l.english, "t": l.turkish, "g": l.game, "at": l.at}
            if l.checked:
                one["c"] = True
            if l.senses:
                one["s"] = {k: {"m": s.meaning, "b": s.base, "k": s.kind, "n": s.note} for k, s in l.senses.items()}
            return one

        def word(k: str, w: _Word) -> dict:
            one = {"k": k, "n": w.seen, "b": w.box, "d": w.due, "a": w.asked, "m": w.meaning}
            if w.sure:
                one["u"] = True
            return one

        saved = {"lines": [line(l) for l in self._lines], "words": [word(k, w) for k, w in self._words.items()]}
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            temp = self._path.with_suffix(".tmp")
            temp.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
            temp.replace(self._path)
        except OSError:
            pass

    # words ---------------------------------------------------------------------------------
    @staticmethod
    def tokens(english: str) -> list[Token]:
        """Every word of a line in order; `Token.key` is the word to learn, None for little words and names."""
        text = english.replace("’", "'").replace("‘", "'")
        shouted = not any(c.islower() for c in text)
        found = []
        for match in _WORD.finditer(text):
            word, key = match.group(), match.group().lower()
            before = text[:match.start()]
            start = not before.strip() or _SENTENCE_END.search(before) is not None
            name = not shouted and word[0].isupper() and not start and key != "i"
            found.append(Token(word, None if name or key in _LITTLE or len(key) < 3 else key))
        return found

    @classmethod
    def keys(cls, english: str) -> list[str]:
        """The words to learn in a line, each once."""
        return list(dict.fromkeys(t.key for t in cls.tokens(english) if t.key))

    @classmethod
    def fresh(cls, english: str) -> list[str]:
        """The words to learn that are not among the most common English words."""
        return [k for k in cls.keys(english) if k not in COMMON]

    @classmethod
    def last_words(cls, english: str) -> list[str]:
        """Up to four words of a line to show with their meanings, the less common first."""
        return list(dict.fromkeys(cls.fresh(english) + cls.keys(english)))[:4]


def anki_file(cards: list[Card]) -> str:
    """The words learned from the games as a text file Anki reads by itself (Anki 2.1.54 and later read the
    # lines): the word on the front; its Turkish and the line of the game it came in on the back."""
    def clean(text: str) -> str:
        text = re.sub(r"\s+", " ", text).strip()
        return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    out = ["#separator:tab", "#html:true", "#deck:Efelingo", "#tags:efelingo"]
    for card in cards:
        row = clean(card.word) + "\t" + clean(card.meaning)
        if card.english.strip():
            row += "<br><i>" + clean(card.english) + "</i>"
        if card.turkish.strip():
            row += "<br>" + clean(card.turkish)
        out.append(row)
    return "\n".join(out) + "\n"
