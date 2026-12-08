# SPDX-License-Identifier: AGPL-3.0-only
"""How the learning goes day by day, kept only on this computer like the lesson book (Progress.kt on the Android
phone): points for right answers, a daily goal of right answers, the streak of days the goal was met, and freezes that
save a missed day. Also the turns of the exercises (Drill.kt), the evening reminder (Reminder.kt) and what the Öğren
page says (LearnText.kt)."""
import json
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, tzinfo
from pathlib import Path
from typing import Callable

GOALS = (5, 10, 20)
XP = 10
FREEZE_EVERY = 7
MOST_FREEZES = 2
KEPT_DAYS = 60
HOUR = 20           # the evening reminder


@dataclass(frozen=True)
class Today:
    right: int
    goal: int
    streak: int
    best: int
    freezes: int
    xp: int


@dataclass(frozen=True)
class Week:
    right: int
    xp: int
    learned: int
    days: int


@dataclass
class _Day:
    answered: int = 0
    right: int = 0
    xp: int = 0
    learned: int = 0
    met: bool = False


def _now() -> int:
    return int(time.time() * 1000)


def day_of(millis: int, tz: tzinfo | None = None) -> int:
    """The day of the calendar where the computer is (or in `tz`), as a number."""
    return datetime.fromtimestamp(millis / 1000, tz).date().toordinal()


class Progress:
    def __init__(self, path: Path | None, clock: Callable[[], int] = _now, tz: tzinfo | None = None):
        self._path, self._clock, self._tz = Path(path) if path else None, clock, tz
        self._lock = threading.RLock()
        self._days: dict[int, _Day] = {}
        self._streak = self._best = self._freezes = 0
        self._last_met: int | None = None
        self._goal = GOALS[1]
        self._kept: list[str] = []      # the badges earned so far, in their order
        self._load()

    @property
    def goal(self) -> int:
        """Right answers a day asks for: 5, 10 or 20; any other number is not taken."""
        return self._goal

    @goal.setter
    def goal(self, value: int) -> None:
        with self._lock:
            if value in GOALS:
                self._goal = value
                self._save()

    def answered(self, right: bool, learned: bool = False) -> None:
        """One exercise answered; `learned` when the answer put the word among the learned ones."""
        with self._lock:
            today = self._today_number()
            day = self._days.setdefault(today, _Day())
            day.answered += 1
            if right:
                day.right += 1
                day.xp += XP
            if learned:
                day.learned += 1
            if not day.met and day.right >= self._goal:
                day.met = True
                self._reach(today)
            for old in sorted(self._days)[:max(0, len(self._days) - KEPT_DAYS)]:
                del self._days[old]
            self._save()

    def today(self) -> Today:
        with self._lock:
            today = self._today_number()
            day = self._days.get(today, _Day())
            return Today(day.right, self._goal, self._shown_streak(today), self._best, self._freezes, day.xp)

    def goal_met_today(self) -> bool:
        with self._lock:
            day = self._days.get(self._today_number())
            return day is not None and day.met

    def badges(self) -> set[str]:
        """The badges earned so far; once earned, a badge is not taken back."""
        with self._lock:
            return set(self._kept)

    def keep(self, ids: list[str]) -> None:
        with self._lock:
            new = [i for i in ids if i not in self._kept]
            if new:
                self._kept += new
                self._save()

    def week(self) -> Week:
        """The last seven days, today among them."""
        with self._lock:
            today = self._today_number()
            seven = [d for n, d in self._days.items() if today - 6 <= n <= today]
            return Week(sum(d.right for d in seven), sum(d.xp for d in seven), sum(d.learned for d in seven),
                        sum(1 for d in seven if d.met))

    def clear(self) -> None:
        with self._lock:
            self._days.clear()
            self._streak = self._best = self._freezes = 0
            self._last_met = None
            self._kept = []
            if self._path is not None:
                self._path.unlink(missing_ok=True)

    def _today_number(self) -> int:
        return day_of(self._clock(), self._tz)

    def _reach(self, day: int) -> None:
        """The goal was met on `day`: the streak grows, over missed days only when freezes cover them all."""
        last = self._last_met
        missed = -1 if last is None else day - last - 1
        if last is None:
            self._streak = 1
        elif missed == 0:
            self._streak += 1
        elif 1 <= missed <= self._freezes:
            self._freezes -= missed
            self._streak += 1
        else:
            self._streak = 1
        self._last_met = day
        self._best = max(self._best, self._streak)
        if self._streak % FREEZE_EVERY == 0:
            self._freezes = min(MOST_FREEZES, self._freezes + 1)

    def _shown_streak(self, today: int) -> int:
        """Yesterday's streak still stands today, and so does one whose missed days the freezes can cover."""
        if self._last_met is None:
            return 0
        return self._streak if today - self._last_met - 1 <= self._freezes else 0

    def _load(self) -> None:
        if self._path is None or not self._path.exists():
            return
        try:
            saved = json.loads(self._path.read_text(encoding="utf-8"))
            days = {int(k): _Day(int(a[0]), int(a[1]), int(a[2]), int(a[3]), a[4] == 1)
                    for k, a in saved.get("days", {}).items()}
            goal, streak = int(saved.get("goal", self._goal)), int(saved.get("streak", 0))
            best, freezes = int(saved.get("best", 0)), int(saved.get("freezes", 0))
            last = saved.get("last")
            last = None if last is None else int(last)
            kept = [str(i) for i in saved.get("badges", [])]     # missing before 2.4
        except (OSError, ValueError, TypeError, AttributeError, IndexError):
            return          # a broken file is started again rather than stopping the program
        self._days, self._streak, self._best, self._freezes, self._last_met = days, streak, best, freezes, last
        self._kept = kept
        if goal in GOALS:
            self._goal = goal

    def _save(self) -> None:
        if self._path is None:
            return
        saved = {"goal": self._goal, "streak": self._streak, "best": self._best, "freezes": self._freezes,
                 "last": self._last_met,
                 "days": {str(n): [d.answered, d.right, d.xp, d.learned, 1 if d.met else 0]
                          for n, d in self._days.items()}}
        if self._kept:
            saved["badges"] = self._kept
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            temp = self._path.with_suffix(".tmp")
            temp.write_text(json.dumps(saved), encoding="utf-8")
            temp.replace(self._path)
        except OSError:
            pass


# the turns of the exercises ------------------------------------------------------------------

CARD, LISTEN, MATCH = "card", "listen", "match"


def drill_kind(n: int, can_speak: bool, can_match: bool) -> str:
    """Which exercise comes next in "Kelime sına": two cards, then listening, then matching, over and over; `n` counts
    the exercises of this sitting, and a kind the computer cannot do now becomes a card."""
    turn = n % 4
    if turn == 2:
        return LISTEN if can_speak else CARD
    if turn == 3:
        return MATCH if can_match else CARD
    return CARD


# the evening reminder --------------------------------------------------------------------------

def next_at(now: int, tz: tzinfo | None = None, hour: int = HOUR) -> int:
    """Eight this evening, or tomorrow evening when that has passed."""
    moment = datetime.fromtimestamp(now / 1000, tz)
    at = moment.replace(hour=hour, minute=0, second=0, microsecond=0)
    if at <= moment:
        at += timedelta(days=1)
    return round(at.timestamp() * 1000)


def reminder_offer(on: bool, asked: bool) -> bool:
    """Asked once, when the day's goal is first met and the reminder is still off."""
    return not on and not asked


def reminder_text(today: Today) -> str | None:
    """Nothing on a day the goal is already met."""
    if today.right >= today.goal:
        return None
    left = today.goal - today.right
    if today.streak > 0:
        return f"{today.streak} günlük serini koru: bugünkü hedefine {left} kelime kaldı."
    return f"Bugün {left} kelime bil, serin başlasın."


def evening_reminder(now: int, today: Today, rung_day: int | None, tz: tzinfo | None = None,
                     hour: int = HOUR) -> str | None:
    """What the computer says while the program runs, once an evening from eight on: None before eight, after it
    was said today (`rung_day`), or when the goal is met."""
    moment = datetime.fromtimestamp(now / 1000, tz)
    if moment.hour < hour or rung_day == moment.date().toordinal():
        return None
    return reminder_text(today)


# what the Öğren page says ---------------------------------------------------------------------

def today_text(t: Today) -> str:
    if t.streak == 0 and t.right == 0:
        return f"Seri yok. Kelime sına'da günde {t.goal} doğru yap, seri başlasın."
    streak = "Seri yok." if t.streak == 0 else f"Seri: {t.streak} gün" + (
        f" (en iyisi {t.best})." if t.best > t.streak else ".")
    day = (f"Bugünkü hedef tamam: {t.right} / {t.goal} doğru, {t.xp} puan." if t.right >= t.goal
           else f"Bugün {t.right} / {t.goal} doğru, {t.xp} puan.")
    freezes = f" Seri koruyucu: {t.freezes}." if t.freezes > 0 else ""
    return f"{streak} {day}{freezes}"


def week_text(w: Week, new_words: int) -> str:
    return f"Bu hafta: oyunda {new_words} yeni kelime gördün, {w.learned} kelime öğrendin, {w.xp} puan topladın."
