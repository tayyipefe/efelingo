# SPDX-License-Identifier: AGPL-3.0-only
"""How long each step of the loop takes, and which engine answered. Only numbers; no text, no picture.

The numbers stay on this computer: kept in memory while the program runs and written to
olcumler.json in the settings folder when it ends, so a slow step can be found later.
"""
import json
import threading
from collections import Counter, deque
from datetime import datetime
from pathlib import Path
from statistics import median

MOST = 500                     # newest times kept per stage
READY = ("Bellek", "Paket")    # answers that need no question


class Stages:
    def __init__(self, most: int = MOST):
        self._lock, self._most = threading.Lock(), most
        self._times: dict[str, deque] = {}
        self._engines: Counter = Counter()

    def add(self, stage: str, ms: float) -> None:
        with self._lock:
            self._times.setdefault(stage, deque(maxlen=self._most)).append(max(0.0, ms))

    def count(self, engine: str) -> None:
        with self._lock:
            self._engines[engine] += 1

    def summary(self) -> dict:
        with self._lock:
            out = {}
            for stage, times in self._times.items():
                ordered = sorted(times)
                out[stage] = {"kaç": len(ordered), "orta_ms": round(median(ordered), 1),
                              "yavaş_ms": round(ordered[min(len(ordered) - 1, int(0.9 * len(ordered)))], 1)}
            engines = dict(self._engines)
        total = sum(engines.values())
        out["motorlar"] = engines
        out["hazır_oranı"] = round(sum(engines.get(e, 0) for e in READY) / total, 3) if total else 0.0
        return out

    def line(self) -> str:
        """One sentence for the check page."""
        found = self.summary()
        parts = [f"{name} {found[name]['orta_ms']:.0f} ms"
                 for name in ("okuma", "çeviri", "toplam") if name in found]
        if not parts:
            return "Henüz ölçüm yok."
        text = ", ".join(parts).capitalize()
        if found["motorlar"]:
            text += f"; hazır cevap %{found['hazır_oranı'] * 100:.0f}"
        return text + "."

    def save(self, path: Path) -> None:
        data = {"tarih": datetime.now().isoformat(timespec="seconds"), **self.summary()}
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


STAGES = Stages()
