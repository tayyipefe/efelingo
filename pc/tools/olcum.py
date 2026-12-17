# SPDX-License-Identifier: AGPL-3.0-only
"""Measures the steps of Efelingo on this computer and prints the numbers. Nothing goes to the internet.

Run from the pc folder:  .venv\\Scripts\\python.exe tools\\olcum.py
Gemini is not measured: that would need the key and the free daily questions.
"""
import json
import random
import sys
import tempfile
import time
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

from altyazitr.answer_check import problem  # noqa: E402
from altyazitr.cache import TranslationCache  # noqa: E402
from altyazitr.packs import GamePack  # noqa: E402

LOOKS_ALIKE = {"l": "I", "I": "l", "o": "0", "e": "c", "rn": "m", "m": "rn", "i": "í"}


def ms(work, times: int = 1) -> float:
    started = time.perf_counter()
    for _ in range(times):
        work()
    return (time.perf_counter() - started) * 1000 / times


def misread(text: str, rng: random.Random) -> str:
    """One mistake OCR often makes: two letters that look alike, or a lost letter."""
    for wrong, right in rng.sample(list(LOOKS_ALIKE.items()), len(LOOKS_ALIKE)):
        if wrong in text:
            at = rng.choice([i for i in range(len(text)) if text.startswith(wrong, i)])
            return text[:at] + right + text[at + len(wrong):]
    at = rng.randrange(len(text))
    return text[:at] + text[at + 1:]


def pack_lines(data: dict) -> list[tuple[str, str]]:
    found = []
    for line in data.get("lines", []):
        english, turkish = (line.get("en"), line.get("tr")) if isinstance(line, dict) else line[:2]
        if english and turkish:
            found.append((english, turkish))
    return found


def main() -> None:
    rng = random.Random(7)
    out = {}
    data = json.loads((HERE / "packs" / "jedi-survivor.json").read_text(encoding="utf-8"))
    lines = pack_lines(data)
    pack = GamePack(data)

    exact = [ms(lambda e=e: pack.find(e)) for e, _ in lines]
    out["paket_tam"] = {"satır": len(lines), "orta_ms": median(exact),
                        "bulunan": sum(pack.find(e) == t for e, t in lines)}

    right = wrong = missed = 0
    times = []
    for english, turkish in lines:
        bad = misread(english, rng)
        started = time.perf_counter()
        found = pack.find(bad)
        times.append((time.perf_counter() - started) * 1000)
        if found is None:
            missed += 1
        elif found == turkish:
            right += 1
        else:
            wrong += 1
    out["paket_ocr_hatalı"] = {"satır": len(lines), "orta_ms": median(times), "doğru": right,
                               "yanlış": wrong, "bulunamadı": missed}

    with tempfile.TemporaryDirectory() as folder:
        cache = TranslationCache(Path(folder) / "cache.db")
        for english, turkish in lines:
            cache.put("oyun", english, turkish)
        hits = [ms(lambda e=e: cache.get("oyun", e)) for e, _ in lines]
        out["bellek"] = {"satır": len(lines), "orta_ms": median(hits),
                         "bulunan": sum(cache.get("oyun", e) == t for e, t in lines)}
        cache.close()

    out["cevap_kontrolü"] = {"orta_ms": median(ms(lambda e=e, t=t: problem(t, e, pack.names))
                                               for e, t in lines),
                             "iyi_paket_satırı_reddedilen": sum(problem(t, e, pack.names) is not None
                                                                 for e, t in lines)}

    pictures = sorted((HERE / "out" / "real").glob("*.png"))
    if pictures:
        import cv2
        from altyazitr.ocr import read_lines
        read = []
        for path in pictures:
            image = cv2.imread(str(path))
            read_lines(image)                      # the first reading loads Windows OCR
            read.append(ms(lambda: read_lines(image), 5))
        out["windows_ocr"] = {"resim": len(pictures), "orta_ms": median(read), "en_yavaş_ms": max(read)}

    try:
        from altyazitr.translation import ArgosTranslator
        argos = ArgosTranslator()
        load = ms(argos.prepare)
        short = [e for e, _ in lines if 2 <= len(e.split()) <= 5][:10]
        long = [e for e, _ in lines if len(e.split()) > 12][:10]
        out["argos_internetsiz"] = {"yükleme_ms": load,
                                    "kısa_orta_ms": median(ms(lambda e=e: argos.translate(e)) for e in short),
                                    "uzun_orta_ms": median(ms(lambda e=e: argos.translate(e)) for e in long)}
    except Exception as error:   # the language pack may not be on this computer
        out["argos_internetsiz"] = {"ölçülemedi": type(error).__name__}

    rounded = {k: {n: round(v, 3) if isinstance(v, float) else v for n, v in part.items()} for k, part in out.items()}
    print(json.dumps(rounded, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
