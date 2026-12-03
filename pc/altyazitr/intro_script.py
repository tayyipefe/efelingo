"""What the opening film does and when: a designer's cursor turns the name into pictures.

n becomes a gamepad, o a speech bubble, l a pencil that writes, and E the notebook that opens.
"""
from dataclasses import dataclass

WORD = "Efelingo"
BY = "Efe'nin İngilizce defteri"
ENGLISH, TURKISH = "Hi", "Selam"


@dataclass(frozen=True)
class Step:
    start: float
    end: float

    def part(self, at: float) -> float:
        return min(1.0, max(0.0, (at - self.start) / (self.end - self.start)))


STEPS = {
    "type": Step(0.35, 1.05),        # the letters come one after the other
    "pad left": Step(1.45, 1.85),    # n: its legs are pulled apart
    "pad right": Step(1.95, 2.35),
    "pad top": Step(2.4, 2.7),
    "cross": Step(2.85, 2.98),
    "button 1": Step(3.0, 3.12), "button 2": Step(3.1, 3.22),
    "button 3": Step(3.2, 3.32), "button 4": Step(3.3, 3.42),
    "tail": Step(3.75, 4.25),        # o: a pen draws the tail
    "tail fill": Step(4.25, 4.4),
    "hi": Step(4.45, 4.62),
    "selam": Step(4.95, 5.2),
    "grow": Step(5.5, 5.9),          # l: pulled up and pointed
    "tip": Step(6.0, 6.25),
    "lift": Step(6.35, 6.65),
    "line": Step(6.65, 7.1),
    "over": Step(7.1, 7.22),
    "by": Step(7.22, 7.85),
    "back": Step(7.85, 8.2),
    "cover": Step(8.2, 8.75),        # E: a pen draws a page around it
    "cover fill": Step(8.75, 8.9),
    "rings": Step(8.9, 9.2),
    "color": Step(9.2, 9.6),
}
LENGTH = 10.2
# where something is heard: the kind and the moment
CLICKS = tuple(STEPS[name].start for name in (
    "pad left", "pad right", "pad top", "cross", "button 1", "button 2", "button 3", "button 4",
    "grow", "tip"))
KEYS = tuple(STEPS["type"].start + n * (STEPS["type"].end - STEPS["type"].start) / len(WORD)
             for n in range(len(WORD)))
SCRATCHES = tuple((STEPS[name].start, STEPS[name].end) for name in ("tail", "line", "by", "cover"))
POPS = tuple(STEPS[name].start for name in ("tail fill", "hi", "selam", "cover fill"))


def soft(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def spring(x: float) -> float:
    """Goes a little too far and comes back."""
    x = min(1.0, max(0.0, x))
    return 1 + 2.7 * (x - 1) ** 3 + 1.7 * (x - 1) ** 2


def part(name: str, at: float) -> float:
    return STEPS[name].part(at)
