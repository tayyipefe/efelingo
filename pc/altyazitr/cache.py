"""Permanent translation cache (SQLite)."""
import re
import sqlite3
import threading
from pathlib import Path


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


class TranslationCache:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.execute("CREATE TABLE IF NOT EXISTS lines (game TEXT, source TEXT, "
                         "target TEXT, PRIMARY KEY (game, source))")
        self._db.commit()

    def get(self, game: str, source: str) -> str | None:
        with self._lock:
            row = self._db.execute("SELECT target FROM lines WHERE game=? AND source=?",
                                   (game, _normalize(source))).fetchone()
        return row[0] if row else None

    def put(self, game: str, source: str, target: str) -> None:
        with self._lock:
            self._db.execute("INSERT OR REPLACE INTO lines VALUES (?,?,?)",
                             (game, _normalize(source), target))
            self._db.commit()

    def all(self, game: str) -> list[tuple[str, str]]:
        with self._lock:
            return self._db.execute("SELECT source, target FROM lines WHERE game=?",
                                    (game,)).fetchall()

    def close(self) -> None:
        with self._lock:
            self._db.close()
