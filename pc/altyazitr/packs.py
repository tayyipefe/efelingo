"""Game packs: names, terms and texts of a game that are known before the game shows them.

A text read badly from the screen still finds its line, so it needs no question to Google.
"""
import csv
import json
import re
import unicodedata
from collections import Counter, defaultdict
from difflib import SequenceMatcher, get_close_matches
from pathlib import Path

from .cache import TranslationCache
from .language import english_share
from .log import get_logger
from .patch_texts import PatchTexts, behind_label

SHIPPED = Path(__file__).resolve().parent.parent / "packs"
SHELF = "#paket"             # learned lines, kept in the translation cache
CANDIDATES = 12
MARGIN = 0.05                # a second line that fits nearly as well makes it a guess
MIN_PART = 18                # letters of a part that may stand for a longer line
PART_FITS = 0.72
WINDOW_FITS = 0.68
MIN_LEARN_ENGLISH = 0.6
NAME_LIKE = 0.7
log = get_logger()


def squeeze(text: str) -> str:
    """Only plain letters and digits: spaces and accents are what OCR gets wrong most."""
    plain = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in plain if c.isalnum() and c.isascii())


def _needed(length: int) -> float:
    return 0.66 if length >= 24 else 0.74 if length >= 14 else 0.86


def _grams(key: str) -> set[str]:
    return {key[i:i + 3] for i in range(len(key) - 2)}


def _numbers(text: str) -> list[str]:
    return re.findall(r"(?<!\S)\d+(?!\S)", text)


class GamePack:
    def __init__(self, data: dict | None = None, learned=(), remember=None,
                 patch: PatchTexts | None = None):
        data = data or {}
        self._patch = patch or PatchTexts()
        self.game: str = data.get("game", "")
        self.names: list[str] = list(data.get("names", []))
        self.terms: dict[str, str] = dict(data.get("terms", {}))
        self.notes: str = data.get("notes", "")
        self._remember = remember or (lambda source, turkish: None)
        self._lines: list[tuple[str, str, str]] = []      # key, English, Turkish
        self._exact: dict[str, int] = {}
        self._index: dict[str, list[int]] = defaultdict(list)
        self.prepared = 0
        for english, turkish in data.get("lines", []):
            self._add(english, turkish)
        self.prepared = len(self._lines)
        for english, turkish in learned:
            self._add(english, turkish)

    def __len__(self) -> int:
        return len(self._lines)

    @property
    def patched(self) -> int:
        return len(self._patch)

    @property
    def patch_texts(self) -> dict[int, str]:
        return self._patch.all()

    @property
    def pairs(self) -> list[list[str]]:
        return [[english, turkish] for _, english, turkish in self._lines]

    def _add(self, english: str, turkish: str) -> bool:
        key = squeeze(english)
        if not key or not turkish.strip() or key in self._exact:
            return False
        number = len(self._lines)
        self._lines.append((key, english, turkish.strip()))
        self._exact[key] = number
        for gram in _grams(key):
            self._index[gram].append(number)
        return True

    def learn(self, source: str, turkish: str) -> None:
        words = [w for w in re.findall(r"[^\W\d_]+", source) if len(w) > 1]
        if len(words) < 2 or english_share(source) < MIN_LEARN_ENGLISH:
            return
        if self._add(source, turkish):
            self._remember(source, turkish)

    def add_many(self, pairs) -> int:
        """Prepared lines from a file; returns how many are new."""
        new = 0
        for english, turkish in pairs:
            if self._add(english, turkish):
                self._remember(english, turkish)
                new += 1
        return new

    def has(self, english: str) -> bool:
        return squeeze(english) in self._exact

    # finding -------------------------------------------------------------------
    def find(self, text: str) -> str | None:
        key = squeeze(text)
        if key in self._exact:
            return self._lines[self._exact[key]][2]
        patched = self._from_patch(text)
        if patched is not None:
            return patched
        if len(key) < 8:
            return None
        near = self._near(key)
        whole = self._whole(text, key, near)
        if whole is not None:
            return whole or None  # "" means: two lines fit, so it would be a guess
        return self._parts(text, key, near)

    def _from_patch(self, text: str) -> str | None:
        if not self.patched:
            return None
        found, speaker = self._patch.find(text), ""
        if found is None:
            for label, body in behind_label(text):
                found = self._patch.find(body, repair=len(squeeze(body)) >= 8)
                if found is not None:
                    speaker = self._name_like(label)
                    break
        if found is None:
            return None
        turkish, english = found
        if len(squeeze(english)) >= 8 and self._add(english, turkish):
            self._remember(english, turkish)    # finds it even when it is read badly
        return f"{speaker}: {turkish}" if speaker else turkish

    def _name_like(self, label: str) -> str:
        names = {squeeze(n): n.upper() for n in (*self.names, "Stormtrooper")}
        near = get_close_matches(squeeze(label), list(names), 1, NAME_LIKE)
        return names[near[0]] if near else ""

    def _near(self, key: str) -> list[int]:
        votes = Counter(n for gram in _grams(key) for n in self._index.get(gram, ()))
        return [n for n, _ in votes.most_common(CANDIDATES)]

    def _whole(self, text: str, key: str, near: list[int]) -> str | None:
        scored = []
        for n in near:
            other, english, _ = self._lines[n]
            if 0.6 * len(other) <= len(key) <= 1.6 * len(other):
                scored.append((SequenceMatcher(None, key, other, autojunk=False).ratio(), n))
        scored.sort(reverse=True)
        if not scored:
            return None
        best, n = scored[0]
        if best < _needed(len(self._lines[n][0])):
            return None
        if _numbers(text) != _numbers(self._lines[n][1]) and _numbers(self._lines[n][1]):
            return None
        if any(best - s < MARGIN and self._lines[m][2] != self._lines[n][2]
               for s, m in scored[1:3]):
            return ""
        return self._lines[n][2]

    def _parts(self, text: str, key: str, near: list[int]) -> str | None:
        """The screen shows a part of a long line, or the end of one and the start of the next."""
        if len(key) < MIN_PART:
            return None
        found, covered = [], [False] * len(key)
        for n in near:
            other, english, turkish = self._lines[n]
            blocks = [b for b in SequenceMatcher(None, key, other, autojunk=False)
                      .get_matching_blocks() if b.size >= 3]
            if not blocks:
                continue
            start, end = blocks[0].a, blocks[-1].a + blocks[-1].size
            matched = sum(b.size for b in blocks)
            # the stretch of the screen text that this line explains, and how well
            if end - start < MIN_PART or matched < PART_FITS * (end - start):
                continue
            spread = blocks[-1].b + blocks[-1].size - blocks[0].b
            if not 0.6 <= spread / (end - start) <= 1.6 or len(other) < 0.8 * (end - start):
                continue
            if _numbers(english) and _numbers(text) != _numbers(english):
                continue
            found.append((start, matched, end, turkish))
        chosen = []
        found.sort(key=lambda p: -p[1])
        for part in found:
            rival = any(o is not part and o[3] != part[3] and min(o[2], part[2]) - max(o[0], part[0])
                        > 0.8 * (part[2] - part[0]) and part[1] - o[1] < 3 for o in found)
            if rival:
                return None
            if all(part[2] <= c[0] + 6 or part[0] >= c[2] - 6 for c in chosen):
                chosen.append(part)
        for start, _, end, _ in chosen:
            covered[start:end] = [True] * (end - start)
        if not chosen or sum(covered) < WINDOW_FITS * len(key):
            return None
        return " ".join(p[3] for p in sorted(chosen)[:3])


class PackLibrary:
    def __init__(self, folders: list[Path], cache: TranslationCache,
                 patches: Path | None = None):
        self._folders, self._cache, self._patches = folders, cache, patches

    def _files(self) -> dict[str, dict]:
        packs = {}
        for folder in self._folders:
            for path in sorted(Path(folder).glob("*.json")):
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                    packs[data["game"]] = data
                except (OSError, ValueError, KeyError, TypeError):
                    log.warning("Oyun paketi okunamadı: %s", path.name)
        return packs

    @property
    def games(self) -> list[str]:
        return list(dict.fromkeys([*self._files(), *self._patch_files()]))

    def _patch_files(self) -> dict[str, Path]:
        found = {}
        for path in sorted(self._patches.glob("*.yama")) if self._patches else ():
            data = self._read_patch(path)
            if data:
                found[data["game"]] = path
        return found

    @staticmethod
    def _read_patch(path: Path) -> dict | None:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return {"game": str(data["game"]),
                    "texts": {int(n): str(t) for n, t in data["texts"].items()}}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            log.warning("Yama okunamadı: %s", path.name)
            return None

    def _patch_path(self, game: str) -> Path:
        return self._patches / f"{squeeze(game) or 'oyun'}.yama"

    def save_patch(self, game: str, texts: dict[int, str]) -> None:
        path = self._patch_path(game)
        old = self._read_patch(path) if path.exists() else None
        texts = {**(old["texts"] if old else {}), **texts}
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps({"game": game, "texts": texts}, ensure_ascii=False),
                        encoding="utf-8")
        temp.replace(path)

    def load(self, game: str) -> GamePack:
        if not game:
            return GamePack()
        data = self._files().get(game, {"game": game})
        shelf = game + SHELF
        path = self._patch_path(game) if self._patches else None
        patch = self._read_patch(path) if path and path.exists() else None
        return GamePack(data, self._cache.all(shelf),
                        lambda source, turkish: self._cache.put(shelf, source, turkish),
                        PatchTexts(patch["texts"]) if patch else None)


# reading files ---------------------------------------------------------------
def _decode(raw: bytes) -> str:
    for encoding in ("utf-8-sig", "cp1254"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


def read_text_file(path: Path) -> list[tuple[str, str]]:
    """(English, Turkish or "") pairs of a .txt, .srt, .csv or .json file, without repeats."""
    text, kind = _decode(Path(path).read_bytes()), Path(path).suffix.lower()
    if kind == ".json":
        pairs = _from_json(json.loads(text))
    elif kind == ".csv":
        first = text.split("\n", 1)[0]
        rows = csv.reader(text.splitlines(), delimiter=";" if ";" in first else ",")
        pairs = [(r[0], r[1] if len(r) > 1 else "") for r in rows if r]
    elif kind == ".srt":
        pairs = []
        for part in re.split(r"\n\s*\n", text.replace("\r", "")):
            lines = [x for x in part.split("\n")
                     if "-->" not in x and not x.strip().isdigit() and x.strip()]
            pairs.append((re.sub(r"<[^>]+>", "", " ".join(lines)), ""))
    else:
        pairs = [(x, "") for x in text.splitlines()]
    result = {}
    for english, turkish in pairs:
        english = re.sub(r"\s+", " ", english).strip()
        if re.search(r"[^\W\d_]", english):
            result.setdefault(english, turkish.strip())
    return list(result.items())


def _from_json(data) -> list[tuple[str, str]]:
    if isinstance(data, dict):
        data = data["lines"] if isinstance(data.get("lines"), list) else list(data.items())
    return [(str(x), "") if not isinstance(x, (list, tuple))
            else (str(x[0]), str(x[1]) if len(x) > 1 else "") for x in data if x]
