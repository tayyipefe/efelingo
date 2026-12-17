"""Permanent translation cache (SQLite)."""
import re
import sqlite3
import threading
import time
from pathlib import Path

from .log import get_logger

SHELF = "#paket"             # after a game's name: the lines its pack learned, which the memory keeps
MOST = 20_000                # translations kept, as TextCache.MOST on the phones; the oldest go first
log = get_logger()

def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


class TranslationCache:
    def __init__(self, path: Path, most: int = MOST):
        path.parent.mkdir(parents=True, exist_ok=True)
        self._lock, self._most = threading.Lock(), most
        try:
            self._db = self._open(path)
        except sqlite3.DatabaseError:
            # a broken file must not stop the program: it is put aside and the memory starts again
            aside = path.with_name(f"{path.name}.bozuk-{time.strftime('%Y%m%d-%H%M%S')}")
            log.warning("Çeviri belleği bozuk, kenara alındı: %s", aside.name)
            path.replace(aside)
            self._db = self._open(path)

    @staticmethod
    def _open(path: Path) -> sqlite3.Connection:
        db = sqlite3.connect(path, check_same_thread=False)
        try:
            db.execute("CREATE TABLE IF NOT EXISTS lines (game TEXT, source TEXT, "
                       "target TEXT, PRIMARY KEY (game, source))")
            db.execute("SELECT COUNT(*) FROM lines").fetchone()
            db.commit()
        except sqlite3.DatabaseError:
            db.close()
            raise
        return db

    def get(self, game: str, source: str) -> str | None:
        with self._lock:
            row = self._db.execute("SELECT target FROM lines WHERE game=? AND source=?",
                                   (game, _normalize(source))).fetchone()
        return row[0] if row else None

    def put(self, game: str, source: str, target: str) -> None:
        with self._lock:
            self._db.execute("INSERT OR REPLACE INTO lines VALUES (?,?,?)",
                             (game, _normalize(source), target))
            if not game.endswith(SHELF):
                self._db.execute("DELETE FROM lines WHERE rowid IN (SELECT rowid FROM lines WHERE game "
                                 "NOT LIKE '%' || ? ORDER BY rowid DESC LIMIT -1 OFFSET ?)",
                                 (SHELF, self._most))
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
