"""What was said lately, and the sentences the player saved. Both stay on this computer."""
import json
from dataclasses import asdict, dataclass
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path

from .packs import squeeze
from .text_logic import split_speaker

MOST = 200
NEAR = 3            # how many of the newest talks may be the same one, read again
SAME = 0.82         # likeness of two readings of one talk
MIN_PART = 10       # letters of a reading that may be a part of the other one


@dataclass
class Talk:
    key: str
    english: str
    turkish: str


@dataclass
class Note:
    english: str
    turkish: str
    game: str = ""
    when: str = ""


def _body(english: str) -> str:
    return squeeze(split_speaker(english)[1])


def same_talk(a: str, b: str) -> bool:
    short, long = sorted((_body(a), _body(b)), key=len)
    if not short:
        return False
    if len(short) >= MIN_PART and short in long:
        return True
    return SequenceMatcher(None, short, long, autojunk=False).ratio() >= SAME


class History:
    def __init__(self, most: int = MOST):
        self._most, self._talks = most, []

    def add(self, key: str, english: str, turkish: str) -> None:
        for number in range(len(self._talks) - 1, max(-1, len(self._talks) - 1 - NEAR), -1):
            old = self._talks[number]
            if old.key == key or same_talk(old.english, english):
                fuller = english if len(_body(english)) >= len(_body(old.english)) else old.english
                self._talks[number] = Talk(key, english if old.key == key else fuller, turkish)
                return
        self._talks.append(Talk(key, english, turkish))
        del self._talks[:-self._most]

    def last(self) -> Talk | None:
        return self._talks[-1] if self._talks else None

    def all(self) -> list[Talk]:
        return list(self._talks)


class Notebook:
    def __init__(self, path: Path):
        self._path, self._notes = Path(path), []
        if not self._path.exists():
            return
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            if not isinstance(data, list):
                raise ValueError
        except (OSError, ValueError):
            self._path.replace(self._path.with_name(self._path.stem + ".bozuk.json"))
            return
        for one in data:
            if isinstance(one, dict) and one.get("english") and one.get("turkish"):
                self._notes.append(Note(*(str(one.get(k, "")) for k in
                                          ("english", "turkish", "game", "when"))))

    def all(self) -> list[Note]:
        return list(self._notes)

    def add(self, english: str, turkish: str, game: str) -> bool:
        if any(squeeze(n.english) == squeeze(english) for n in self._notes):
            return False
        self._notes.append(Note(english, turkish, game,
                                datetime.now().isoformat(timespec="minutes")))
        self._save()
        return True

    def remove(self, note: Note) -> None:
        self._notes = [n for n in self._notes if n is not note]
        self._save()

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        temp = self._path.with_suffix(".tmp")
        temp.write_text(json.dumps([asdict(n) for n in self._notes], ensure_ascii=False, indent=1),
                        encoding="utf-8")
        temp.replace(self._path)
