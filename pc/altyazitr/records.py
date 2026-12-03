"""What was read lately, who translated it and how long it took. It stays in memory only."""
import threading
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from statistics import median, median_low

MOST = 200
SLOW = 3.0          # seconds
LATELY = 12         # a text read again takes the place of one of the newest records
ENGINES = {"önbellek": "Bellek", "cevap yok": "Cevap yok", "Argos": "Argos (internetsiz)"}


def seconds(value: float) -> str:
    text = f"{value:.1f}" if value >= 10 else f"{value:.2f}"
    return text.rstrip("0").rstrip(".").replace(".", ",") + " sn"


@dataclass(frozen=True)
class Record:
    kind: str            # Konuşma, Yazı, Ekran or Altyazı
    read: str            # what was read on the screen
    corrected: str       # what the engine saw there, when it is something else
    turkish: str
    engine: str
    read_ms: float
    answer_s: float
    when: str

    @property
    def slow(self) -> bool:
        return self.answer_s > SLOW


class Records:
    """The game loop and the engines write here, the window reads."""

    def __init__(self):
        self._lock, self._records, self.version = threading.Lock(), [], 0

    def add(self, kind: str, read: str, source: str, turkish: str, engine: str, read_ms: float,
            answer_s: float) -> None:
        record = Record(kind, read, "" if source.strip() in ("", "-", read.strip()) else source,
                        turkish, ENGINES.get(engine, engine), read_ms, max(0.0, answer_s),
                        datetime.now().strftime("%H:%M:%S"))
        with self._lock:
            for old in self._records[-LATELY:]:
                if old.read == read and old.kind == kind:
                    self._records.remove(old)
                    break
            self._records.append(record)
            del self._records[:-MOST]
            self.version += 1

    def clear(self) -> None:
        with self._lock:
            self._records.clear()
            self.version += 1

    def all(self) -> list[Record]:
        """Newest first."""
        with self._lock:
            return self._records[::-1]

    def chosen(self, which: str) -> list[Record]:
        fits = {"talks": lambda r: r.kind in ("Konuşma", "Altyazı"), "slow": lambda r: r.slow,
                "none": lambda r: not r.turkish}.get(which, lambda r: True)
        return [r for r in self.all() if fits(r)]

    def summary(self) -> str:
        records = self.all()
        if not records:
            return "Henüz bir yazı okunmadı."
        text = f"Son {len(records)} yazı: okuma {seconds(median(r.read_ms for r in records) / 1000)}"
        # memory and the texts of a game need no answer
        answers = [r.answer_s for r in records if r.turkish and r.engine not in ("Bellek", "Paket")]
        if answers:
            text += f", cevap {seconds(median_low(answers))}"
        engines = Counter(r.engine for r in records).most_common()
        return f"{text}. " + ", ".join(f"{name} {count}" for name, count in engines) + "."
