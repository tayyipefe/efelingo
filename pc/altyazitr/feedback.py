# SPDX-License-Identifier: AGPL-3.0-only
"""The player's own word on a translation: Daha iyi, Aynı or Daha kötü.

Kept only on this computer in geri-bildirim.json; nothing of it goes to Google or anywhere else. One record holds the
English, the Turkish that was shown, the engine, the game, the score, the date and the reading and answer times.
No picture, no key. Rating the same line again changes its score.
"""
import json
import threading
import time
from datetime import datetime
from pathlib import Path

from .log import get_logger
from .packs import squeeze

BETTER, SAME, WORSE = "Daha iyi", "Aynı", "Daha kötü"
SCORES = (BETTER, SAME, WORSE)
VERSION = 1
MOST = 2000
log = get_logger()


def _key(game: str, english: str, turkish: str) -> tuple[str, str, str]:
    return game, squeeze(english), turkish.strip()


def _usable(record) -> bool:
    return (isinstance(record, dict) and record.get("puan") in SCORES
            and all(isinstance(record.get(k), str) for k in ("kaynak", "ceviri", "oyun")))


class FeedbackBook:
    def __init__(self, path: Path | None):
        self._path, self._lock = path, threading.Lock()
        self._records: list[dict] = []
        self._newer = False          # a file of a later Efelingo is read but never written over
        if path is not None and path.exists():
            self._load(path)

    def _load(self, path: Path) -> None:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            aside = path.with_name(f"{path.name}.bozuk-{time.strftime('%Y%m%d-%H%M%S')}")
            log.warning("Geri bildirim dosyası bozuk, kenara alındı: %s", aside.name)
            try:
                path.replace(aside)
            except OSError:
                pass
            return
        if not isinstance(data, dict):
            return
        self._newer = isinstance(data.get("surum"), int) and data["surum"] > VERSION
        records = data.get("kayitlar")
        self._records = [r for r in records if _usable(r)] if isinstance(records, list) else []

    def rate(self, *, english: str, turkish: str, engine: str, game: str, score: str,
             read_ms: float | None = None, answer_s: float | None = None) -> None:
        if score not in SCORES:
            raise ValueError(f"bilinmeyen puan: {score}")
        key = _key(game, english, turkish)
        record = {"kaynak": english, "ceviri": turkish, "motor": engine, "oyun": game, "puan": score,
                  "tarih": datetime.now().isoformat(timespec="seconds")}
        if read_ms is not None:
            record["okuma_ms"] = round(read_ms, 1)
        if answer_s is not None:
            record["cevap_sn"] = round(answer_s, 2)
        with self._lock:
            self._records = [r for r in self._records
                             if _key(r["oyun"], r["kaynak"], r["ceviri"]) != key] + [record]
            del self._records[:-MOST]
        self._save()

    def score_of(self, game: str, english: str, turkish: str) -> str | None:
        key = _key(game, english, turkish)
        with self._lock:
            found = [r["puan"] for r in self._records if _key(r["oyun"], r["kaynak"], r["ceviri"]) == key]
        return found[-1] if found else None

    def all(self) -> list[dict]:
        with self._lock:
            return [dict(r) for r in self._records]

    def clear(self) -> None:
        with self._lock:
            self._records = []
        self._save()

    def _save(self) -> None:
        if self._path is None or self._newer:
            return
        with self._lock:
            text = json.dumps({"surum": VERSION, "kayitlar": self._records}, ensure_ascii=False, indent=1)
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            fresh = self._path.with_name(self._path.name + ".yeni")
            fresh.write_text(text, encoding="utf-8")
            fresh.replace(self._path)
        except OSError:
            log.warning("Geri bildirim yazılamadı")
