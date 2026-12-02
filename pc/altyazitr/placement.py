"""Places on the screen that stand still while the English in them rolls, fades or changes."""
from dataclasses import dataclass

from .screen_text import Box, _union, overlap

FORGET = 1.5          # seconds without a text before a place is forgotten
SAME_PLACE = 0.3
MAX_LINES = 3.4       # a place never grows taller than this many line pitches
PITCH = 1.45          # usual distance between two lines, in line heights
LONG = 10             # lines this long (in line heights) are sentences, not labels
NEAR_CENTER = 1.0     # line heights


@dataclass
class _Slot:
    box: Box
    line: float
    seen: float
    align: str | None = None


def _alignment(lines: list[Box], line: float) -> str | None:
    if len(lines) < 2:
        return None
    left = max(abs(x[0] - lines[0][0]) for x in lines)
    center = max(abs(x[0] + x[2] / 2 - lines[0][0] - lines[0][2] / 2) for x in lines)
    if min(left, center) > NEAR_CENTER * line or abs(left - center) < 2:
        return None
    return "left" if left < center else "center"


class Slots:
    def __init__(self):
        self._slots: list[_Slot] = []

    def place(self, box: Box, line: float, now: float, lines: list[Box] = (),
              picture_width: float = 0) -> tuple[Box, str]:
        """The steady box for a text that is now at box, and how to align it."""
        self._slots = [s for s in self._slots if now - s.seen <= FORGET]
        slot = next((s for s in self._slots if overlap(s.box, box) > SAME_PLACE
                     and 0.5 < line / s.line < 2), None)
        if slot is None:
            slot = _Slot(tuple(box), line, now)
            self._slots.append(slot)
        elif not self._inside(slot.box, box, line):
            together = _union(slot.box, box)
            tall = max(box[3], MAX_LINES * PITCH * line)
            # a text that moves away takes its place along instead of stretching it
            slot.box = tuple(box) if together[3] > tall else together
        slot.seen = now
        slot.align = _alignment(list(lines), line) or slot.align
        if slot.align is None and lines and lines[0][2] >= LONG * line:
            center = box[0] + box[2] / 2
            title = (box[2] < 0.5 * picture_width
                     and abs(center - picture_width / 2) < 0.03 * picture_width)
            return slot.box, "center" if title else "left"
        return slot.box, slot.align or "center"

    @staticmethod
    def _inside(outer: Box, box: Box, line: float) -> bool:
        play = 0.8 * line
        return (box[0] >= outer[0] - play and box[1] >= outer[1] - play
                and box[0] + box[2] <= outer[0] + outer[2] + play
                and box[1] + box[3] <= outer[1] + outer[3] + play)
