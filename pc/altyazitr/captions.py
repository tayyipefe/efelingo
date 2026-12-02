"""Texts on the screen, followed line by line, and the translations that belong to them.

Games roll subtitles up, fade them and let them pulse. A line is recognised by its look, so it
keeps its identity while it moves. A caption is a group of lines that was translated together.
"""
from collections import Counter
from dataclasses import dataclass, field, replace

import numpy as np

from .language import english_share
from .screen_text import Block, Box, _union, group_indexes, overlap
from .text_logic import SIMILAR, similarity
from .text_looks import (CLEAR_STROKES, Look, letters_appeared, look_strength, numbers,
                         surroundings, take_look, track_look)

MAJORITY = 3              # equal readings that outvote another one
DIFFERENT = 0.9           # readings less alike than this are another text
MAX_REPEATS = 2
PUSHED = 1.2              # seconds an old translation may stay over a new text
READS_CLEAR = 2           # readings before real English is asked
READS_UNCLEAR = 4         # readings before a doubtful text is asked
KEEP_MISSED = 2           # pictures without a line before it counts as gone
OVERLAPS = 0.4
TOO_TALL = 0.75           # a same line this much lower has the better box
ROOM = 1.3                # room left and right of a cut text, in line heights
EXTRA_ROOM = 14           # and in pixels, because OCR boxes are tight
MORE = 0.3                # a box this much longer (in line heights) may hold more letters
JUMP_UP = 1.8             # how far a rolling line may jump up, in line heights
STRONG = 55.0             # stroke strength that reads well, even while it still fades in
GROWING = 0.4             # strength growth per second that means the line still fades in
REMAINS = 0.7             # a weaker text where a line just went is what is left of it
REMAINS_TIME = 3.0
LATE_ANSWER = 2.5         # seconds an answer may come after its text went
ASK_AGAIN = 5.0           # seconds before a rough offline translation is asked online again
MAX_PAST, PAST_CHECKED = 40, 10
MAX_CAPTIONS = 300
LOOSE = 0.9               # line heights between a text and a name above it
SIZE_PLAY = 14            # pixels two boxes around the same text may differ


@dataclass(frozen=True)
class Answer:
    text: str             # Turkish, "" when there is nothing to show
    offline: bool
    at: float
    final: bool = True    # False: made from a reading that may have been wrong


@dataclass(eq=False)
class Line:
    id: int
    block: Block
    look: Look
    strength: float = 0.0
    reads: int = 1
    missed: int = 0
    steady: bool = False           # no longer fading in
    odd_numbers: int = 0
    ancestors: frozenset = frozenset()  # shorter lines this one grew from
    typed: bool = False            # more letters appear beside it
    votes: Counter = field(default_factory=Counter)  # readings so far
    born: Box = (0, 0, 0, 0)       # box, strength and wide stroke picture when it was found
    born_strength: float = 1.0
    seen_at: float = 0.0
    peak: float = 0.0              # strongest it ever was
    wide: np.ndarray | None = None
    wide_left: int = 0
    first_at: float = 0.0          # when it was first on the screen


@dataclass(eq=False)
class Caption:
    key: tuple
    block: Block
    lines: list = field(default_factory=list)
    asked: bool = False
    not_before: float = 0.0
    answer: Answer | None = None
    ready_at: float | None = None  # when it was first good enough to ask
    shown_at: float | None = None
    gone_at: float | None = None
    rough: bool = False            # a rough translation was already tried
    icons: tuple = ()              # button pictures inside the English, in reading order
    pushed_at: float | None = None # when a new text came to its place
    looked_up: str = ""            # reading that was already searched in the pack
    reading: str = ""              # better reading from a closer look
    asked_text: str = ""           # reading that was asked
    quick_text: str = ""           # reading that got a quick translation
    repeats: int = 0               # how often it was asked again
    born: float = 0.0              # when the English was first seen
    source: str = ""               # English as the engine read it
    talk: bool | None = None       # said in the game, not a part of a menu

    @property
    def clear(self) -> bool:
        """Real English, or so many words that it must be a text."""
        words = [w for w in self.block.text.split() if any(c.isalpha() for c in w)]
        letters = sum(c.isalpha() for c in self.block.text)
        return self.block.sure or len(words) >= 3 and letters >= 12


def reading_time(text: str) -> float:
    return min(3.5, 1.0 + 0.05 * len(text))


def room_for(block: Block) -> int:
    """Room beside a text that is cut out with it, for letters that OCR missed."""
    return int(ROOM * (block.line_height or block.box[3])) + EXTRA_ROOM


def _moved(block: Block, box: Box) -> Block:
    dx, dy = box[0] - block.box[0], box[1] - block.box[1]
    return replace(block, box=box, icons=tuple((x + dx, y + dy, w, h)
                                               for x, y, w, h in block.icons))


def _in_row(a: Box, b: Box) -> bool:
    return abs(a[1] + a[3] / 2 - b[1] - b[3] / 2) < 0.5 * max(a[3], b[3])


def _whole(lines: list[Line]) -> Block:
    box = lines[0].block.box
    for line in lines[1:]:
        box = _union(box, line.block.box)
    return Block(" ".join(x.block.text for x in lines), box, lines[0].block.background,
                 sum(x.block.line_height or x.block.box[3] for x in lines) / len(lines),
                 any(x.block.sure for x in lines),
                 tuple(i for x in lines for i in x.block.icons))


class CaptionTracker:
    def __init__(self):
        self._lines: list[Line] = []
        self._past: list[Line] = []              # lines that went, newest last
        self._captions: dict[tuple, Caption] = {}
        # groups on the screen: their own caption, and the line ids they came from
        self._now: list[tuple[Block, Caption | None, set]] = []
        self._ids = 0
        self._steady: np.ndarray | None = None  # the picture without moving scenery

    # lines -------------------------------------------------------------------
    def feed(self, picture: np.ndarray, blocks: list[Block] | None, now: float = 0.0,
             steady: np.ndarray | None = None) -> None:
        """blocks is None when the picture did not change since the last reading."""
        self._steady = picture if steady is None else steady
        if blocks is None:
            for line in self._lines:
                if line.missed:
                    line.missed += 1
                else:
                    line.reads, line.steady = line.reads + 1, True
        else:
            for line in self._lines:
                self._follow(picture, line, now)
            self._revive(picture, now)
            for block in blocks:
                self._place(picture, block, now)
        self._drop()
        self._regroup(now)

    def _follow(self, picture: np.ndarray, line: Line, now: float) -> None:
        box = line.block.box
        found = (track_look(line.look, picture, box)
                 or track_look(line.look, picture, box, up=int(JUMP_UP * box[3])))
        if found is None:
            line.missed += 1
            return
        line.block = _moved(line.block, found[0])
        growth = found[1] / max(1.0, line.strength) - 1
        line.steady = found[1] >= STRONG or growth <= max(0.03, GROWING * (now - line.seen_at))
        line.strength, line.seen_at, line.peak = found[1], now, max(line.peak, found[1])
        line.missed, line.reads = 0, line.reads + 1
        x, y, w, h = line.block.box
        line.typed = self._appeared(line, (x + w, y, 1.2 * h, h))

    def _appeared(self, line: Line, strip: Box) -> bool:
        return letters_appeared(self._steady, line.look.light, strip, line.wide,
                                line.born[0] - line.block.box[0] - line.wide_left,
                                max(1.0, line.strength / max(1.0, line.born_strength)))

    def _revive(self, picture: np.ndarray, now: float) -> None:
        """A text that pulses or comes back is known before OCR reads it."""
        for past in self._past[-PAST_CHECKED:]:
            if any(not x.missed and overlap(x.block.box, past.block.box) > OVERLAPS
                   for x in self._lines):
                continue
            found = track_look(past.look, picture, past.block.box)
            if found is not None:
                self._past.remove(past)
                past.block, past.strength = _moved(past.block, found[0]), found[1]
                past.missed, past.steady, past.reads = 0, True, max(past.reads, READS_UNCLEAR)
                past.seen_at = now
                self._lines.append(past)

    def _place(self, picture: np.ndarray, block: Block, now: float) -> None:
        here = [x for x in self._lines if overlap(x.block.box, block.box) > OVERLAPS
                and _in_row(x.block.box, block.box)]
        for line in here:
            if line.missed and similarity(line.block.text, block.text) >= SIMILAR:
                look = take_look(picture, line.block.box)  # a flash changed the look
                if look is not None:
                    line.look, line.missed, line.strength = look, 0, look_strength(look)
        seen = [x for x in here if not x.missed]
        if len(seen) == 1 and not self._is_new_text(picture, seen[0], block):
            self._improve(picture, seen[0], block)
            return
        if len(seen) > 1:
            left = min(x.block.box[0] for x in seen)
            right = max(x.block.box[0] + x.block.box[2] for x in seen)
            if block.box[2] < 0.9 * (right - left):
                return  # only a part of what is known already
        look = take_look(picture, block.box)
        if look is None:
            return
        if not seen and self._is_remains(block, look_strength(look), now):
            return
        line = Line(0, block, look, look_strength(look), seen_at=now, peak=look_strength(look),
                    first_at=min([now] + [x.first_at for x in seen]))
        line.votes[block.text] += 1
        line.steady = line.strength >= STRONG
        line.ancestors = frozenset().union(*({x.id} | x.ancestors for x in seen))
        self._note_birth(picture, line)
        for old in here:
            self._lines.remove(old)
            if old.missed:
                self._remember(old)
        self._name(picture, line)
        self._lines.append(line)

    def _is_remains(self, block: Block, strength: float, now: float) -> bool:
        """What OCR makes of a line that fades away."""
        return any(now - x.seen_at < REMAINS_TIME and strength < REMAINS * x.peak
                   and overlap(x.block.box, block.box) > OVERLAPS
                   and _in_row(x.block.box, block.box)
                   for x in self._past + [x for x in self._lines if x.missed])

    @staticmethod
    def _note_birth(picture: np.ndarray, line: Line) -> None:
        line.born, line.born_strength = line.block.box, line.strength
        line.wide, line.wide_left = surroundings(picture, line.block.box, room_for(line.block),
                                                 line.look.light)

    def _name(self, picture: np.ndarray, line: Line) -> None:
        """The identity of a line that was here before, or a new one."""
        size = line.look.picture.shape
        for past in reversed(self._past):
            old = past.look.picture.shape
            if (past.look.light == line.look.light
                    and abs(old[0] - size[0]) <= SIZE_PLAY and abs(old[1] - size[1]) <= SIZE_PLAY
                    and numbers(past.block.text) == numbers(line.block.text)
                    and track_look(past.look, picture, line.block.box, reach=8 + SIZE_PLAY)):
                self._past.remove(past)
                line.id, line.ancestors = past.id, line.ancestors | past.ancestors
                return
        self._ids += 1
        line.id = self._ids

    def _is_new_text(self, picture: np.ndarray, line: Line, block: Block) -> bool:
        old, new = line.block.box, block.box
        height = line.block.line_height or old[3]
        before, after = old[0] - new[0], new[0] + new[2] - old[0] - old[2]
        if max(before, after) > room_for(line.block):
            return True  # more than the cut picture showed
        if after > MORE * height and self._appeared(
                line, (old[0] + old[2], old[1], after, old[3])):
            return True  # still being typed
        if before > MORE * height and self._appeared(
                line, (new[0], old[1], before, old[3])):
            return True
        had, has = numbers(line.block.text), numbers(block.text)
        line.odd_numbers = line.odd_numbers + 1 if had and has and had != has else 0
        return line.odd_numbers >= 2

    def _improve(self, picture: np.ndarray, line: Line, block: Block) -> None:
        """A later reading may have the better words or the better box."""
        old = line.block
        line.votes[block.text] += 1
        most, votes = line.votes.most_common(1)[0]
        share = english_share(block.text)
        better = len(block.text) >= 0.8 * len(old.text) and (
            share > english_share(old.text)
            or votes >= MAJORITY and block.text == most and votes > line.votes[old.text]
            and share >= english_share(old.text) - 0.01)
        line.block = replace(old, text=block.text if better else old.text,
                             sure=old.sure or block.sure,
                             icons=block.icons if better else old.icons)
        if block.box[3] <= TOO_TALL * old.box[3] and block.box[2] >= 0.7 * old.box[2]:
            look = take_look(picture, block.box)
            if look is not None:
                line.look, line.strength = look, look_strength(look)
                line.block = replace(line.block, box=block.box, line_height=block.line_height)
                self._note_birth(picture, line)

    def _remember(self, line: Line) -> None:
        known = any(line.id in c.key and (c.answer is not None or c.asked or c.talk)
                    for c in self._captions.values())
        if known:
            self._past.append(line)
            del self._past[:-MAX_PAST]

    def _drop(self) -> None:
        for line in list(self._lines):
            twin = any(x is not line and x.id < line.id and not x.missed
                       and overlap(x.block.box, line.block.box) > 0.6
                       and _in_row(x.block.box, line.block.box) for x in self._lines)
            replaced = line.missed and any(
                not x.missed and overlap(x.block.box, line.block.box) > OVERLAPS
                and _in_row(x.block.box, line.block.box) for x in self._lines)
            if line.missed > KEEP_MISSED or replaced:
                self._lines.remove(line)
                self._remember(line)
            elif twin:
                self._lines.remove(line)

    # captions ----------------------------------------------------------------
    def _regroup(self, now: float) -> None:
        before = self._current()
        self._now = []
        there = [x for x in self._lines if x.missed < 2]
        for indexes in group_indexes([x.block for x in there]):
            lines = [there[i] for i in indexes]
            key = tuple(x.id for x in lines)
            block, own = _whole(lines), self._captions.get(key)
            if own is None or own.answer is None and not own.asked:
                own = None if self._covered(set(key)) else own or Caption(key, block, born=now)
            if own is not None:
                self._captions[key] = own
            family = set(key).union(*(x.ancestors for x in lines))
            if own is not None:
                own.block, own.lines = block, lines
            self._now.append((block, own, family))
        current = self._current()
        for caption in before.values():
            if id(caption) not in current:
                caption.gone_at = now
        for caption in current.values():
            if caption.gone_at is not None and now - caption.gone_at > 1.0:
                caption.shown_at = None
            caption.gone_at = caption.pushed_at = None
        new = [own.block.box for _, own, _ in self._now if own is not None and own.clear]
        for caption in self._captions.values():
            if (caption.gone_at is not None and caption.pushed_at is None
                    and any(overlap(caption.block.box, box) > 0.1 for box in new)):
                caption.pushed_at = now
        for key in list(self._captions)[:max(0, len(self._captions) - MAX_CAPTIONS)]:
            if id(self._captions[key]) not in current:
                del self._captions[key]

    def _show(self, own: Caption | None, family: set) -> Caption | None:
        """What to show for a group: its own answer, or one that shares a line with it."""
        return own if own is not None and own.answer is not None else self._newest(family)

    def _current(self) -> dict[int, Caption]:
        found = {}
        for _, own, family in self._now:
            for caption in (own, self._show(own, family)):
                if caption is not None:
                    found[id(caption)] = caption
        return found

    def _covered(self, ids: set) -> bool:
        """These lines are part of something that was asked together."""
        return any(ids <= set(c.key) and (c.asked or c.answer is not None)
                   for c in self._captions.values())

    def _newest(self, family: set) -> Caption | None:
        found = [c for c in self._captions.values()
                 if c.answer is not None and family & set(c.key)]
        return max(found, key=lambda c: c.answer.at, default=None)

    def visible(self) -> list[Line]:
        return [x for x in self._lines if x.missed < 2]

    def hand_over(self, ids: set[int]) -> None:
        """These lines are talks; the conversation looks after them."""
        for caption in self._captions.values():
            if ids & set(caption.key):
                caption.talk = True

    def to_ask(self, now: float, online: bool) -> list[Caption]:
        captions = [c for c in self._own() if self._may_ask(c, now, online)
                    and (c.answer is not None or self._is_ready(c))]
        for caption in captions:
            caption.ready_at = now if caption.ready_at is None else caption.ready_at
        return captions

    def coming(self) -> list[Caption]:
        """Clear captions that will be asked soon."""
        return [c for c in self._own() if c.clear and c.answer is None and not c.asked]

    def to_look_up(self) -> list[Caption]:
        """Captions without an answer whose reading was not searched in the pack yet."""
        return [c for c in self._own() if (c.answer is None or c.answer.offline)
                and c.looked_up != c.block.text and all(x.reads >= READS_CLEAR for x in c.lines)]

    def _own(self) -> list[Caption]:
        """Captions that are asked here; talks have their own way."""
        return [own for _, own, _ in self._now if own is not None and not own.talk]

    @staticmethod
    def _is_ready(caption: Caption) -> bool:
        needed = READS_CLEAR if caption.clear else READS_UNCLEAR
        return all(x.reads >= needed and x.steady and not x.typed for x in caption.lines)

    @staticmethod
    def _may_ask(caption: Caption, now: float, online: bool) -> bool:
        if caption.asked or now < caption.not_before or any(x.missed for x in caption.lines):
            return False
        if caption.answer is not None:
            misread = (not caption.answer.final and caption.repeats < MAX_REPEATS
                       and similarity(caption.asked_text, caption.block.text) < DIFFERENT)
            return online and (misread or caption.answer.offline
                               and now - caption.answer.at > ASK_AGAIN)
        return caption.clear or online

    def in_a_hurry(self, now: float, online: bool) -> bool:
        """Some clear text only waits for another reading."""
        return any(c.clear and c.answer is None and self._may_ask(c, now, online)
                   and not self._is_ready(c) for c in self._own())

    def waiting(self, now: float, seconds: float) -> list[Caption]:
        """Asked captions that still have nothing to show after some seconds."""
        return [c for c in self._own() if c.asked and c.answer is None and not c.rough
                and c.ready_at is not None and now - c.ready_at > seconds]

    def lively(self) -> bool:
        """Something is shown, or a clear text still waits for its first answer."""
        for _, own, family in self._now:
            show = self._show(own, family)
            if show is not None and show.answer.text:
                return True
            if own is not None and own.answer is None and own.clear:
                return True
        return False

    def shown(self, now: float = 0.0) -> list[Caption]:
        result: list[Caption] = []
        for block, own, family in self._now:
            caption = self._show(own, family)
            if caption is None or caption.talk or not caption.answer.text or caption in result:
                continue
            if caption is not own:
                caption.block = replace(block, text=caption.block.text)
            caption.shown_at = now if caption.shown_at is None else caption.shown_at
            result.append(caption)
        for caption in self._captions.values():
            if (caption.gone_at is not None and not caption.talk and caption not in result
                    and self._lingers(caption, now)
                    and not any(overlap(x.block.box, caption.block.box) > 0.2 for x in result)):
                caption.shown_at = now if caption.shown_at is None else caption.shown_at
                result.append(caption)
        return result

    def lines_at(self, box: Box) -> list[Box]:
        """Where English lines are visible now at this place."""
        return [x.block.box for x in self._lines if not x.missed and overlap(x.block.box, box) > 0]

    def loose_lines(self, box: Box, line: float, captions: list[Caption]) -> list[Box]:
        """English right above or below a text that belongs to no shown caption."""
        own = {x.id for c in captions for x in c.lines}
        x, y, w, h = box
        return [b for b in (x.block.box for x in self._lines if not x.missed and x.id not in own)
                if b[0] < x + w and x < b[0] + b[2]
                and b[1] < y + h + LOOSE * line and y - LOOSE * line < b[1] + b[3]]

    @staticmethod
    def _lingers(caption: Caption, now: float) -> bool:
        """A late or short-lived translation stays until it can be read."""
        if caption.answer is None or not caption.answer.text:
            return False
        if caption.pushed_at is not None and now - caption.pushed_at > PUSHED:
            return False
        if caption.shown_at is None:
            return now - caption.gone_at < LATE_ANSWER
        return now - caption.shown_at < reading_time(caption.answer.text)
