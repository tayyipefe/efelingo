"""Counts today's free Gemini questions. Google does not tell how many are left."""
import json
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

LIMIT = 500           # free questions a day for one model
DAY_BEGINS = 8        # UTC; midnight at Google in winter, one hour later than in summer


def _utc() -> datetime:
    return datetime.now(timezone.utc)


class Usage:
    def __init__(self, path: Path, clock=_utc, limit: int = LIMIT):
        self._path, self._clock, self._limit = Path(path), clock, limit
        self._lock = threading.Lock()
        self._day, self._used = self._today(), 0
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            if data["day"] == self._day:
                self._used = max(0, int(data["used"]))
        except (OSError, ValueError, KeyError, TypeError):
            pass  # no count yet

    def take(self) -> None:
        with self._lock:
            self._turn_page()
            self._used += 1
            self._save()

    def used_up(self) -> None:
        with self._lock:
            self._turn_page()
            self._used = max(self._used, self._limit)
            self._save()

    def left(self) -> int:
        with self._lock:
            self._turn_page()
            return max(0, self._limit - self._used)

    def _today(self) -> str:
        return (self._clock() - timedelta(hours=DAY_BEGINS)).date().isoformat()

    def _turn_page(self) -> None:
        today = self._today()
        if today != self._day:
            self._day, self._used = today, 0

    def _save(self) -> None:
        try:
            self._path.write_text(json.dumps({"day": self._day, "used": self._used}),
                                  encoding="utf-8")
        except OSError:
            pass  # the count is only for information
