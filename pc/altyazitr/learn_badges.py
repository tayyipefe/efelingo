# SPDX-License-Identifier: AGPL-3.0-only
"""The badges of the Öğren page (Badges.kt on the Android phone, Badges.swift on the iPhone): from a streak of days,
learned words and words met in the games. Once earned a badge is kept in the progress file and stays, even when its
count falls back. Also the streak line of the tray, the computer's counterpart of the phone's home screen box. (The
program's icon is badge.py.)"""
from dataclasses import dataclass

from .progress import Today

STREAK, LEARNED, MET = "streak", "learned", "met"
KINDS = (STREAK, LEARNED, MET)


@dataclass(frozen=True)
class Badge:
    id: str
    kind: str
    need: int
    name: str       # the aim
    mark: str       # drawn inside the badge

    @property
    def done(self) -> str:
        """What is said once it is earned."""
        if self.kind == LEARNED:
            return f"{self.need} kelime öğrendin"
        if self.kind == MET:
            return f"oyunda {self.need} kelime gördün"
        return self.name


@dataclass(frozen=True)
class Stats:
    best: int       # the longest streak
    learned: int    # the words learned now
    met: int        # the words met in the games


ALL = (
    Badge("streak-3", STREAK, 3, "3 günlük seri", "3"),
    Badge("streak-7", STREAK, 7, "1 haftalık seri", "7"),
    Badge("streak-14", STREAK, 14, "2 haftalık seri", "14"),
    Badge("streak-30", STREAK, 30, "1 aylık seri", "30"),
    Badge("streak-100", STREAK, 100, "100 günlük seri", "100"),
    Badge("learned-10", LEARNED, 10, "10 kelime öğren", "10"),
    Badge("learned-50", LEARNED, 50, "50 kelime öğren", "50"),
    Badge("learned-100", LEARNED, 100, "100 kelime öğren", "100"),
    Badge("learned-250", LEARNED, 250, "250 kelime öğren", "250"),
    Badge("learned-500", LEARNED, 500, "500 kelime öğren", "500"),
    Badge("met-100", MET, 100, "oyunda 100 kelime gör", "100"),
    Badge("met-500", MET, 500, "oyunda 500 kelime gör", "500"),
    Badge("met-1000", MET, 1000, "oyunda 1000 kelime gör", "1000"),
)


def count(s: Stats, kind: str) -> int:
    return {STREAK: s.best, LEARNED: s.learned, MET: s.met}[kind]


def earned(s: Stats) -> list[Badge]:
    return [b for b in ALL if count(s, b.kind) >= b.need]


def fresh(s: Stats, kept: set[str]) -> list[Badge]:
    """Earned now but not kept yet: these are cheered once."""
    return [b for b in earned(s) if b.id not in kept]


def shown(s: Stats, kept: set[str]) -> list[Badge]:
    """A kept badge stays, even when its count falls back (a word answered wrong again)."""
    return [b for b in ALL if b.id in kept or count(s, b.kind) >= b.need]


def next_ones(s: Stats) -> list[tuple[Badge, int]]:
    """The nearest badge of each kind not earned yet, with the count of now."""
    found = []
    for kind in KINDS:
        badge = next((b for b in ALL if b.kind == kind and count(s, kind) < b.need), None)
        if badge is not None:
            found.append((badge, count(s, kind)))
    return found


def badges_text(s: Stats, kept: set[str]) -> str:
    """How many badges there are and the nearest one of each kind."""
    have = len(shown(s, kept))
    head = "Rozet yok." if have == 0 else f"Rozet: {have} / {len(ALL)}."
    coming = [f"{b.name} ({now} / {b.need}" + (" gün)" if b.kind == STREAK else ")") for b, now in next_ones(s)]
    return f"{head} Hepsi senin." if not coming else f"{head} Sıradaki: {', '.join(coming)}."


def cheer_text(new: list[Badge]) -> str:
    return "Yeni rozet: " + ", ".join(b.done for b in new) + "!"


def tray_text(t: Today) -> str:
    """The streak and today, under the program's name on the tray icon."""
    streak = f"{t.streak} günlük seri" if t.streak > 0 else "Seri yok"
    day = "bugün tamam" if t.right >= t.goal else f"bugün {t.right} / {t.goal}"
    return f"{streak}, {day}"
