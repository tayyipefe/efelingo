"""Permanent translation cache (SQLite)."""
import re
import sqlite3
import threading
from pathlib import Path

SHELF = "#paket"             # after a game's name: the lines its pack learned, which the memory keeps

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

    def count(self) -> int:
        """How many translations the memory keeps, without the lines the packs learned."""
        with self._lock:
            return self._db.execute("SELECT COUNT(*) FROM lines WHERE game NOT LIKE '%' || ?",
                                    (SHELF,)).fetchone()[0]

    def clear(self) -> None:
        """Forgets every translation; the lines the packs learned stay."""
        with self._lock:
            self._db.execute("DELETE FROM lines WHERE game NOT LIKE '%' || ?", (SHELF,))
            self._db.commit()

    def close(self) -> None:
        with self._lock:
            self._db.close()
