"""Reads the texts of a translation patch for Unreal Engine games (.pak or .locres).

The file comes from the internet: it is only read as data, and every size in it is checked.
"""
import struct
import zlib
from pathlib import Path

from .patch_texts import fingerprint

BIGGEST = 200_000_000        # bytes of all unpacked text files together
MOST_FILES = 60              # text files in one patch, at most one for each language and part
PAK_MAGIC = struct.pack("<I", 0x5A6F12E1)
PAK_VERSIONS = range(3, 8)   # later versions keep their index in another form
LOCRES_MAGIC = bytes.fromhex("0e147475674a03fc4a15909dc3377f1b")
PLAIN, ZLIB = 0, 1
TURKISH_LETTERS = set("çğışöüİÇĞŞÖÜ")
ENOUGH = 0.2                 # share of Turkish texts, next to the best file of the patch


class PatchError(Exception):
    """The message is shown to the player."""


class _Reader:
    def __init__(self, data: bytes, at: int = 0, end: int | None = None):
        self.data, self.at = data, at
        self.end = len(data) if end is None else end

    def take(self, size: int) -> bytes:
        if size < 0 or self.at + size > self.end:
            raise PatchError("Dosya yarım ya da bozuk")
        self.at += size
        return self.data[self.at - size:self.at]

    def unpack(self, form: str) -> tuple:
        return struct.unpack(form, self.take(struct.calcsize(form)))

    def number(self, form: str = "<i") -> int:
        return self.unpack(form)[0]

    def count(self, least: int) -> int:
        """How many things follow, when each of them needs at least so many bytes."""
        value = self.number()
        if value < 0 or value * least > self.end - self.at:
            raise PatchError("Dosya bozuk")
        return value

    def text(self) -> str:
        length = self.number()
        if length >= 0:
            return self.take(length)[:-1].decode("latin-1")
        return self.take(-2 * length)[:-2].decode("utf-16-le", errors="replace")


def read_patch(path: Path) -> dict[int, str]:
    """Number of the English text -> Turkish text."""
    data = Path(path).read_bytes()
    files = [data] if data.startswith(LOCRES_MAGIC) else _text_files(data)
    if not files:
        raise PatchError("Bu yamanın içinde yazı dosyası (locres) yok")
    found = [_read_locres(file) for file in files]
    shares = [_turkish_share(texts) for texts in found]
    best = max(shares)
    result: dict[int, str] = {}
    for texts, share in zip(found, shares):
        if best > 0 and share >= ENOUGH * best:
            result.update(texts)
    if not result:
        raise PatchError("Bu yamanın içinde Türkçe yazı bulunamadı")
    return result


def _turkish_share(texts: dict[int, str]) -> float:
    with_letters = sum(bool(TURKISH_LETTERS & set(t)) for t in texts.values())
    return with_letters / len(texts) if texts else 0.0


# pak ---------------------------------------------------------------------------
def _text_files(data: bytes) -> list[bytes]:
    at = data.rfind(PAK_MAGIC)
    if at < 0:
        raise PatchError("Bu bir Unreal yaması (.pak) değil")
    version, start, size = _Reader(data, at + 4).unpack("<IQQ")
    if version not in PAK_VERSIONS:
        raise PatchError(f"Bu yamanın biçimi (sürüm {version}) henüz okunamıyor")
    if start + size > len(data):
        raise PatchError("Dosya yarım ya da bozuk")
    index = _Reader(data, start, start + size)
    index.text()
    files, left = [], BIGGEST
    for _ in range(index.count(60)):
        name = index.text()
        offset, stored, full, method = index.unpack("<QQQI")
        index.take(20)
        blocks = [index.unpack("<QQ") for _ in range(index.count(16))] if method else []
        encrypted, _ = index.unpack("<BI")
        if not name.lower().endswith(".locres"):
            continue
        if encrypted:
            raise PatchError("Bu yama şifreli")
        if method not in (PLAIN, ZLIB):
            raise PatchError("Bu yamanın sıkıştırması okunamıyor")
        if len(files) == MOST_FILES or max(full, 0 if method else stored) > left:
            raise PatchError("Bu yama çok büyük")
        head = 53 + (4 + 16 * len(blocks) if method else 0)
        if version >= 5:             # from here on the blocks count from the entry itself
            blocks = [(offset + a, offset + b) for a, b in blocks]
        files.append(_unpack(data, blocks, full) if method
                     else _Reader(data, offset + head).take(stored))
        left -= len(files[-1])
    return files


def _unpack(data: bytes, blocks: list[tuple[int, int]], full: int) -> bytes:
    parts, left = [], full
    for start, end in blocks:
        try:
            part = zlib.decompressobj().decompress(_Reader(data, start).take(end - start), left + 1)
        except zlib.error as error:
            raise PatchError("Dosya bozuk") from error
        left -= len(part)
        if left < 0:
            raise PatchError("Dosya bozuk")
        parts.append(part)
    return b"".join(parts)


# locres --------------------------------------------------------------------------
def _read_locres(data: bytes) -> dict[int, str]:
    reader = _Reader(data)
    if reader.take(16) != LOCRES_MAGIC:
        raise PatchError("Yazı dosyasının biçimi tanınmadı")
    version, start = reader.unpack("<Bq")
    if version not in (1, 2, 3):
        raise PatchError(f"Yazı dosyasının sürümü ({version}) henüz okunamıyor")
    if not 0 <= start <= len(data):
        raise PatchError("Dosya bozuk")
    numbered = version >= 2          # every name has its own number before it
    shelf = _Reader(data, start)
    strings = []
    for _ in range(shelf.count(4)):
        strings.append(shelf.text())
        if numbered:
            shelf.take(4)            # how often it is used
    if numbered:
        reader.take(4)
    result: dict[int, str] = {}
    for _ in range(reader.count(8)):
        _name(reader, numbered)
        for _ in range(reader.count(12)):
            _name(reader, numbered)
            number, place = reader.unpack("<Ii")
            if not 0 <= place < len(strings):
                raise PatchError("Dosya bozuk")
            turkish = " ".join(strings[place].split())
            # marks of the game are filled in later, so such a text is never on the screen
            if turkish and not set("{}<>") & set(turkish) and fingerprint(turkish) != number:
                result.setdefault(number, turkish)
    return result


def _name(reader: _Reader, numbered: bool) -> None:
    if numbered:
        reader.take(4)
    reader.text()
