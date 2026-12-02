"""Talks of the game as whole sentences, shown one after another.

The English comes in pieces and goes whenever the game likes. The Turkish comes whole, stays as
long as its English stayed and waits for its turn, so nothing is lost.
"""
import difflib
import re
from dataclasses import dataclass, field

from .captions import READS_CLEAR, READS_UNCLEAR, Answer, Line, reading_time
from .language import real_word
from .screen_text import Block, Box, _union, group_indexes, overlap
from .talk import TalkPlaces
from .talks import same_talk
from .text_logic import split_speaker

SETTLE = 0.4         # seconds without a change before a sentence counts as whole
FORCED = 2.5         # a sentence that never stands still counts as whole after this time
GROWTH = 3           # letters that make a reading longer than the one before
GONE = 0.6           # seconds without the English before it is gone
BACK = 1.5           # English that comes back within this time is still the same talk
JOIN = 1.0           # lines that come later than this are the next talk (rolling subtitles)
SAME_PLACE = 0.2
ROW_GAP = 3.0        # line heights between two pieces of one row
EARLIER = 4.0        # seconds before it was known as a talk that still count
MARGIN = 0.25        # seconds between two looks at the screen
SHORTEST = 1.0       # seconds every Turkish stays at least
PATIENCE = 8.0       # seconds without an answer before the next talk may go first
CATCH_UP = 5.0       # when the next talk waits longer, reading time is enough
HELP_AFTER = (1.8, 5.0)  # seconds without an answer before another engine helps
FORGET = 20.0


@dataclass(eq=False)
class Speech:
    born: float                       # when its English was first and last on the screen
    seen: float
    changed: float
    lines: list = field(default_factory=list)
    ids: set = field(default_factory=set)
    block: Block | None = None
    gone: bool = False
    settled_at: float | None = None
    version: int = 0                  # goes up when the sentence grows after it was asked
    asked: bool = False
    answer: Answer | None = None
    shown_at: float | None = None
    over: bool = False
    help: int = 0
    piece: object = None              # newest picture of its English
    reading: str = ""                 # better reading from a closer look
    icons: tuple = ()
    source: str = ""                  # English as the engine read it
    told: bool = False

    @property
    def text(self) -> str:
        return self.block.text

    def take(self, answer: Answer, version: int) -> None:
        """A better answer may replace another one only before it is shown."""
        if version != self.version or self.shown_at is not None:
            return
        if self.answer is not None and (not self.answer.offline or not answer.text):
            return
        self.answer = answer

    def turn(self, now: float, following) -> float:
        """Seconds the English was the newest talk on the screen."""
        end = self.seen if self.gone else now
        if following is not None:
            end = min(end, max(following.born, self.born))
        return end - self.born + MARGIN


def same_reading(one: str, two: str) -> bool:
    """One sentence read twice. Another real word makes it another sentence."""
    if not same_talk(one, two):
        return False
    speakers = [split_speaker(x)[0] for x in (one, two)]
    if all(speakers) and speakers[0] != speakers[1] and all(x.isalpha() for x in speakers):
        return difflib.SequenceMatcher(None, *speakers).ratio() > 0.7
    a, b = ([w for w in re.findall(r"[\w'’]+", split_speaker(x)[1].lower())] for x in (one, two))
    for kind, i, j, k, m in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if kind == "replace" and all(map(real_word, a[i:j])) and all(map(real_word, b[k:m])):
            return False
    return True


def _in_row(a: Box, b: Box) -> bool:
    return abs(a[1] + a[3] / 2 - b[1] - b[3] / 2) < 0.5 * max(a[3], b[3])


def _rows(lines: list[Line]) -> list[Line]:
    """Top to bottom, and left to right inside a row."""
    rows: list[list[Line]] = []
    for line in sorted(lines, key=lambda x: x.block.box[1] + x.block.box[3] / 2):
        if rows and _in_row(rows[-1][0].block.box, line.block.box):
            rows[-1].append(line)
        else:
            rows.append([line])
    return [x for row in rows for x in sorted(row, key=lambda x: x.block.box[0])]


def _whole(lines: list[Line]) -> Block:
    box = lines[0].block.box
    for line in lines[1:]:
        box = _union(box, line.block.box)
    return Block(" ".join(x.block.text for x in lines), box, lines[0].block.background,
                 sum(x.block.line_height or x.block.box[3] for x in lines) / len(lines),
                 any(x.block.sure for x in lines), tuple(i for x in lines for i in x.block.icons))


def _beside(a: Box, b: Box) -> bool:
    gap = max(a[0], b[0]) - min(a[0] + a[2], b[0] + b[2])
    return _in_row(a, b) and gap < ROW_GAP * max(a[3], b[3])


def _under(a: Box, b: Box) -> bool:
    """Two rows of one centered subtitle."""
    tall = max(a[3], b[3])
    gap = max(a[1], b[1]) - min(a[1] + a[3], b[1] + b[3])
    return (abs(a[3] - b[3]) < 0.5 * tall and -0.5 * tall < gap < 0.8 * tall
            and abs(a[0] + a[2] / 2 - b[0] - b[2] / 2) < tall)


def parts(lines: list[Line]) -> list[list[Line]]:
    """Lines that are read as one text."""
    groups = [[lines[i] for i in g] for g in group_indexes([x.block for x in lines])]
    joined = True
    while joined:
        joined = False
        for i, one in enumerate(groups):
            for two in groups[i + 1:]:
                if any(_beside(x.block.box, y.block.box) or _under(x.block.box, y.block.box)
                       for x in one for y in two):
                    one += two
                    groups.remove(two)
                    joined = True
                    break
            if joined:
                break
    return [_rows(g) for g in groups]


class Conversation:
    def __init__(self):
        self.first_wait = 0.0         # seconds the English stands alone
        self._places = TalkPlaces()
        self._speeches: list[Speech] = []      # in the order they were said
        self._now: Speech | None = None        # the one that is shown

    # the English ---------------------------------------------------------------------
    def feed(self, lines: list[Line], now: float, size: tuple[int, int]) -> set[int]:
        """Follow the talks on the screen; gives the numbers of the lines that belong to them."""
        mine: set[int] = set()
        for part in parts(lines):
            block = _whole(part)
            talk = self._places.decide(block.text, block.box, size, now)
            homes: dict[int, tuple[Speech, list[Line]]] = {}
            free = []
            for line in part:
                home = self._home(line, now)
                if home is None:
                    free.append(line)
                else:
                    homes.setdefault(id(home), (home, []))[1].append(line)
            if not homes and not talk:
                continue
            mine |= {x.id for x in part}
            for speech, its in homes.values():
                free = self._join(speech, its, free, now)
            if free:
                self._begin(free, now)
        self._end_old(now)
        return mine

    def _home(self, line: Line, now: float) -> Speech | None:
        for speech in reversed(self._speeches):
            if now - speech.seen > BACK:
                continue
            if line.id in speech.ids:
                return speech
            if line.ancestors & speech.ids:
                # more of a text that was shown already is said again as a whole
                return None if speech.shown_at is not None and self._grown(speech, line) else speech
        return None

    @staticmethod
    def _grown(speech: Speech, line: Line) -> bool:
        old = next((x for x in speech.lines if x.id in line.ancestors), None)
        return old is not None and len(line.block.text) >= 1.3 * len(old.block.text)

    def _join(self, speech: Speech, its: list[Line], free: list[Line], now: float) -> list[Line]:
        """Put free lines into a talk that may still grow; gives back what is left."""
        bottom = max(x.block.box[1] + x.block.box[3] / 2 for x in its)
        rolled = speech.asked and now - speech.born > JOIN and all(x.block.box[1] > bottom for x in free)
        if free and speech.shown_at is None and not rolled:
            its, free = its + free, []
        self._update(speech, its, now)
        return free

    def _begin(self, lines: list[Line], now: float) -> None:
        block = _whole(lines)
        for speech in reversed(self._speeches):
            if (now - speech.seen <= BACK and overlap(speech.block.box, block.box) > SAME_PLACE
                    and same_reading(speech.text, block.text)
                    and not (speech.shown_at is not None
                             and len(block.text) >= 1.3 * len(speech.text))):
                self._update(speech, lines, now)
                return
        for speech in self._speeches:
            if (not speech.gone and speech.seen < now
                    and overlap(speech.block.box, block.box) > SAME_PLACE):
                speech.gone = True      # another talk took its place
        # a line that was taken for a menu text first was on the screen all the same
        speech = Speech(min(max(x.first_at, now - EARLIER) if x.first_at else now
                            for x in lines), now, now)
        self._speeches.append(speech)
        self._update(speech, lines, now)

    @staticmethod
    def _update(speech: Speech, lines: list[Line], now: float) -> None:
        new = {x.id for x in lines}
        replaced = new.union(*(x.ancestors for x in lines))
        kept = [x for x in speech.lines if x.id not in replaced
                and not any(overlap(x.block.box, y.block.box) > 0.4
                            and _in_row(x.block.box, y.block.box) for y in lines)]
        block = _whole(_rows(kept + list(lines)))
        old = speech.block
        # what counts are more letters: a reading that only flickers says nothing new
        grew = old is None or len(block.text) >= len(old.text) + GROWTH
        if speech.shown_at is None:
            if grew:
                speech.changed = now
                if speech.asked:
                    speech.version += 1
                    speech.asked, speech.answer, speech.settled_at, speech.help = (
                        False, None, None, 0)
            if grew or not speech.asked:
                speech.block = block
        speech.lines = _rows(kept + list(lines))
        speech.ids |= new
        speech.gone = False
        if any(not x.missed for x in lines):
            speech.seen = now

    def _end_old(self, now: float) -> None:
        for speech in self._speeches:
            if now - speech.seen > GONE:
                speech.gone = True
            if speech.settled_at is None and self._is_whole(speech, now):
                speech.settled_at = now
            if speech.gone and not speech.asked and not self._is_real(speech):
                speech.over = True
        self._speeches = [s for s in self._speeches if s is self._now or not (
            s.gone and now - s.seen > (BACK if s.over else FORGET))]

    @staticmethod
    def _is_real(speech: Speech) -> bool:
        return speech.block.sure or max(x.reads for x in speech.lines) >= READS_UNCLEAR

    def _is_whole(self, speech: Speech, now: float) -> bool:
        if speech.gone or now - speech.born > FORCED:
            return self._is_real(speech)
        needed = READS_CLEAR if speech.block.sure else READS_UNCLEAR
        return now - speech.changed >= SETTLE and all(
            x.reads >= needed and x.steady and not x.typed for x in speech.lines)

    # the questions --------------------------------------------------------------------
    def unasked(self) -> list[Speech]:
        return [s for s in self._speeches if not s.asked and not s.over]

    def to_ask(self, now: float) -> list[Speech]:
        found = [s for s in self.unasked() if s.settled_at is not None]
        for speech in found:
            speech.asked = True
        return found

    def overdue(self, now: float) -> list[Speech]:
        """Talks that wait too long for an answer, once for every step of help."""
        found = [s for s in self._speeches if s.asked and s.answer is None and not s.over
                 and s.help < len(HELP_AFTER) and now - s.settled_at >= HELP_AFTER[s.help]]
        for speech in found:
            speech.help += 1
        return found

    # the Turkish ----------------------------------------------------------------------
    @property
    def busy(self) -> bool:
        return any(not s.over or not s.gone for s in self._speeches)

    def on_screen(self) -> list[Speech]:
        return [s for s in self._speeches if not s.gone]

    def show(self, now: float) -> Speech | None:
        """The talk whose Turkish stands on the screen now."""
        if self._now is not None and self._is_over(self._now, now):
            self._now.over = True
            self._now = None
        if self._now is None:
            speech = self._next(now)
            if speech is not None:
                speech.shown_at = now
                self._now = speech
        if self._now is not None:
            return self._now
        if any(not s.over and s.shown_at is None for s in self._speeches):
            return None
        # its English stands there again or still
        return next((s for s in reversed(self._speeches) if not s.gone and s.shown_at is not None),
                    None)

    def _following(self, speech: Speech) -> Speech | None:
        return next((s for s in self._speeches if s.born > speech.born
                     and (s.asked or s.settled_at is not None) and not
                     (s.answer is not None and not s.answer.text)), None)

    def _next(self, now: float) -> Speech | None:
        for speech in self._speeches:
            if speech.over or speech.shown_at is not None:
                continue
            if speech.answer is not None and not speech.answer.text:
                speech.over = True
                continue
            if speech.answer is not None:
                waits = not speech.gone and now - speech.born < self.first_wait
                return None if waits else speech
            since = speech.born if speech.settled_at is None else speech.settled_at
            if now - since < PATIENCE:
                return None     # its turn comes first
        return None

    def _is_over(self, speech: Speech, now: float) -> bool:
        following = self._following(speech)
        if not speech.gone and following is None:
            return False
        shown = now - speech.shown_at
        need = max(SHORTEST, speech.turn(now, following))
        reading = reading_time(speech.answer.text)
        waiting = self._next(now)
        if waiting is None:
            return speech.gone and shown >= max(need, reading)
        if now - waiting.born > CATCH_UP:
            need = max(SHORTEST, min(need, reading))
        return shown >= need
