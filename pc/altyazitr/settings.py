"""User settings, kept outside the project so the API key never reaches git."""
import copy
import json
import os
from pathlib import Path

APP_NAME = "Efelingo"
# the same number as the phone (versionName) and the iPhone (MARKETING_VERSION); raise all three with every handover
VERSION = "2.9"
APP_DIR = Path(os.environ.get("APPDATA", Path.home())) / "AltyaziTR"

def version_label() -> str:
    """'Sürüm 2.6', as the phone writes it in the notebook's corner."""
    return f"Sürüm {VERSION}"


PRESET_REGIONS = {  # left, top, right, bottom (0-1)
    "Alt orta (çoğu oyun)": [0.10, 0.75, 0.90, 0.96],
    "Alt geniş": [0.02, 0.70, 0.98, 0.98],
    "Alt sol": [0.02, 0.70, 0.55, 0.96],
}

PROFILE_DEFAULTS = {
    "region": PRESET_REGIONS["Alt orta (çoğu oyun)"],
    "language": "both",         # both | tr | english_first (talks in full mode)
    "menus": "tr",              # tr | both | en
    "place": "up",              # up | down | own: where the Turkish stands beside the English
    "own_place": [0.5, 0.06],   # middle and fixed edge of the own place
    "first_wait": 2.0,          # seconds the English is alone in english_first
    "scale": 1.0,               # letter size in full mode
    "mode": "above",            # above | cover | full
    "style": "soft",            # soft: English is wiped away | box: filled | paper (full mode)
    "background": "auto",       # auto | siyah | koyu gri | lacivert | #rrggbb
    "opacity": 0.80,
    "font_family": "Segoe UI",
    "font_size": 30,
    "auto_fit": True,
    "text_color": "auto",       # auto | #rrggbb
    "name_color": "#ffd166",    # speaker names in the soft style: #rrggbb | text
    "bold": True,
    "outline": True,
    "shadow": True,
    "gap": 14,
    "offset": [0.0, 0.0],       # manual move, as picture ratios
    "tv_place": "below",        # below | above | fixed: the Turkish on a television
    "tv_moves": {"below": 0, "above": 0, "fixed": 84},   # -100 up .. 100 down, for each place
    "tone": "doğal ve samimi",
    "names": [],                # never translated
    "ocr_fixes": [],            # [pattern, replacement]
}

GENERAL = {"game": "Her oyun", "mode": "full", "region": [0.0, 0.0, 1.0, 1.0]}

HOBBIT = {
    "game": "LEGO The Hobbit", "mode": "full", "region": [0.0, 0.0, 1.0, 1.0],
    "names": ["Gandalf", "Bilbo", "Thorin", "Elrond", "Balin", "Dwalin", "Fili", "Kili",
              "Dori", "Nori", "Ori", "Oin", "Gloin", "Bifur", "Bofur", "Bombur",
              "Gollum", "Smaug", "Galadriel", "Saruman", "Radagast", "Azog", "Beorn",
              "Thranduil", "Legolas", "Tauriel", "Bard"],
    # letters this game's decorative font makes Windows OCR misread
    "ocr_fixes": [["ö", "d"], ["Ö", "D"], ["ræ|rz|r2", "r"],
                  [r"\bChe", "the"], [r"\bCo\b", "to"], [r"\bthern\b|\bChern\b", "them"]],
}

DEFAULTS = {
    "gemini_key": "",
    "gemini_model": "gemini-3.5-flash-lite",
    "engine": "gemini",         # gemini | local | offline
    "local_model": "qwen3.5:9b",  # Ollama model that helps out; "" for none
    "read_pictures": True,      # Gemini reads small pictures of the texts itself
    "private": [],              # texts with these names are never sent or translated
    "requests_per_minute": 15,  # the limit of free Gemini keys
    "window_title": "PS Remote Play",
    "intro": True,              # the opening film
    "remind": False,            # the evening reminder of the Öğren page
    "remind_asked": False,      # asked once about it, or it was turned on or off
    "meanings": "",             # Öğren's word meanings: gemini (the teacher) | computer; "" follows the engine
    "dub": "off",               # off | device | gemini: the Turkish read aloud (Dublaj)
    "dub_speed": "normal",      # normal | fast (Hızlı, 1.25) | faster (Çok hızlı, 1.5)
    "dub_voices": "many",       # many: each character its own voice | one
    "tv": {"address": "", "port": 8765, "name": "", "code": "", "send": False, "help": False,
           "token": ""},        # Efelingo on a television
    "active_profile": GENERAL["game"],
    "profiles": [GENERAL, HOBBIT],
}


# what a new game takes over from the one that is open
LOOK = ("language", "menus", "place", "own_place", "first_wait", "scale", "style", "background",
        "opacity", "font_family", "font_size", "auto_fit", "text_color", "name_color", "bold",
        "outline", "shadow", "gap", "tone")


def complete_profile(profile: dict) -> dict:
    return {**copy.deepcopy(PROFILE_DEFAULTS), **copy.deepcopy(profile)}


class Settings:
    def __init__(self, path: Path, data: dict):
        self.path, self.data = path, data
        data["profiles"] = [complete_profile(p) for p in data["profiles"]]
        if GENERAL["game"] not in self.profile_names:  # settings from an older version
            data["profiles"].insert(0, complete_profile(GENERAL))
            data["active_profile"] = GENERAL["game"]
        if "pack" in data:
            self._move_pack(data.pop("pack"))

    def _move_pack(self, pack: str) -> None:
        """Older versions chose the pack and the profile apart from each other."""
        old_area = PRESET_REGIONS["Alt orta (çoğu oyun)"]
        for profile in self.data["profiles"]:
            if (profile["game"], profile["mode"], profile["region"]) == (
                    HOBBIT["game"], "above", old_area):
                profile.update(mode="full", region=list(HOBBIT["region"]))
        old = self.profile
        if pack and pack != old["game"]:
            known = pack in self.profile_names
            self.open_game(pack)
            if not known:
                self.profile.update(copy.deepcopy(
                    {k: old[k] for k in ("mode", "region", "names", "ocr_fixes")}))

    @classmethod
    def load(cls, path: Path | None = None) -> "Settings":
        path = path or APP_DIR / "settings.json"
        data = copy.deepcopy(DEFAULTS)
        saved = {}
        if path.exists():
            try:
                saved = json.loads(path.read_text(encoding="utf-8"))
                data.update(saved)
            except (ValueError, TypeError):
                saved = {}
                path.replace(path.with_name("settings.bozuk.json"))
        # "Hızlı" of the first Dublaj was a yes or no
        if data.pop("dub_fast", False) is True and "dub_speed" not in saved:
            data["dub_speed"] = "fast"
        kept = data["tv"] if isinstance(data["tv"], dict) else {}
        data["tv"] = {**DEFAULTS["tv"], **kept}      # an older file lacks the newer choices
        return cls(path, data)

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(".tmp")
        temp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(self.path)

    @property
    def gemini_key(self) -> str:
        return self.data["gemini_key"]

    @property
    def meanings(self) -> str:
        """Where Öğren's word meanings come from: "gemini" (the teacher reads the line) or "computer"."""
        chosen = self.data.get("meanings")
        if chosen in ("gemini", "computer"):
            return chosen
        return "gemini" if self.data["engine"] == "gemini" else "computer"

    @property
    def teacher_on(self) -> bool:
        return self.meanings == "gemini" and bool(self.gemini_key)

    @property
    def profile(self) -> dict:
        profiles = self.data["profiles"]
        return next((p for p in profiles if p["game"] == self.data["active_profile"]),
                    profiles[0])

    @property
    def profile_names(self) -> list[str]:
        return [p["game"] for p in self.data["profiles"]]

    def select_profile(self, game: str) -> None:
        if game in self.profile_names:
            self.data["active_profile"] = game

    def open_game(self, game: str) -> None:
        if game in self.profile_names:
            self.select_profile(game)
        else:
            self.add_profile(game)

    def add_profile(self, game: str) -> str:
        game = game.strip()
        if not game:
            raise ValueError("Oyun adı boş olamaz")
        base, number = game, 2
        while game in self.profile_names:
            game, number = f"{base} ({number})", number + 1
        look = {key: self.profile[key] for key in LOOK}
        self.data["profiles"].append(complete_profile(
            {**look, "game": game, "mode": "full", "region": list(GENERAL["region"])}))
        self.data["active_profile"] = game
        return game

    def reset_game(self) -> None:
        """The open game as it was at first; words the player wrote stay."""
        old = self.profile
        known = {p["game"]: p for p in (GENERAL, HOBBIT)}
        start = known.get(old["game"]) or {
            "game": old["game"], "mode": "full", "region": list(GENERAL["region"]),
            "names": old["names"], "ocr_fixes": old["ocr_fixes"]}
        fresh = complete_profile(start)
        old.clear()
        old.update(fresh)

    def reset_all(self) -> None:
        game = self.profile["game"]
        for name in self.profile_names:
            self.select_profile(name)
            self.reset_game()
        self.select_profile(game)
        for key in ("engine", "local_model", "read_pictures"):
            self.data[key] = DEFAULTS[key]

    def remove_profile(self, game: str) -> None:
        if game == GENERAL["game"]:  # the profile that works in every game always stays
            return
        self.data["profiles"] = [p for p in self.data["profiles"] if p["game"] != game]
        if self.data["active_profile"] == game:
            self.data["active_profile"] = self.profile_names[0]
