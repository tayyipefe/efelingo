"""Settings the player saved under a name. The key and the hidden texts are never in them."""
import copy
import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

from .settings import Settings, complete_profile

AUTO = "Geri al (otomatik)"      # what was there before the last load or reset
KEPT = ("active_profile", "engine", "local_model", "read_pictures")
LONGEST = 40


@dataclass
class Save:
    name: str
    when: str
    data: dict


class Saves:
    def __init__(self, path: Path):
        self._path, self._saves = Path(path), []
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
            if (isinstance(one, dict) and isinstance(one.get("name"), str)
                    and isinstance(one.get("data"), dict)):
                self._saves.append(Save(one["name"], str(one.get("when", "")), one["data"]))

    def all(self) -> list[Save]:
        """Newest first."""
        return self._saves[::-1]

    def has(self, name: str) -> bool:
        return any(s.name == name.strip() for s in self._saves)

    def add(self, name: str, settings: Settings) -> None:
        name = name.strip()[:LONGEST]
        if not name:
            raise ValueError("Kayıt adı boş olamaz")
        data = {key: settings.data[key] for key in (*KEPT, "profiles")}
        self._saves = [s for s in self._saves if s.name != name]
        self._saves.append(Save(name, datetime.now().isoformat(timespec="minutes"),
                                copy.deepcopy(data)))
        self._write()

    def load(self, name: str, settings: Settings) -> None:
        save = next((s for s in self._saves if s.name == name), None)
        if save is None:
            return
        data = copy.deepcopy(save.data)
        self.add(AUTO, settings)
        profiles = data.get("profiles") if isinstance(data.get("profiles"), list) else []
        saved = {p["game"]: complete_profile(p) for p in profiles
                 if isinstance(p, dict) and isinstance(p.get("game"), str)}
        newer = [p for p in settings.data["profiles"] if p["game"] not in saved]
        settings.data["profiles"] = [*saved.values(), *newer]
        for key in KEPT:
            if type(data.get(key)) is type(settings.data[key]):
                settings.data[key] = data[key]

    def remove(self, name: str) -> None:
        self._saves = [s for s in self._saves if s.name != name]
        self._write()

    def _write(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        temp = self._path.with_suffix(".tmp")
        temp.write_text(json.dumps([asdict(s) for s in self._saves], ensure_ascii=False, indent=1),
                        encoding="utf-8")
        temp.replace(self._path)
