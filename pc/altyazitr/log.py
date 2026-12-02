"""Logging setup shared by every module (tag: AltyaziTR)."""
import logging
import sys
from pathlib import Path

LOG_DIR = Path(__file__).resolve().parents[1] / "logs"


def get_logger() -> logging.Logger:
    log = logging.getLogger("AltyaziTR")
    if not log.handlers:
        LOG_DIR.mkdir(exist_ok=True)
        fmt = logging.Formatter("%(asctime)s %(name)s %(levelname)s %(message)s")
        file_handler = logging.FileHandler(LOG_DIR / "altyazitr.log", encoding="utf-8")
        file_handler.setFormatter(fmt)
        console = logging.StreamHandler(sys.stdout) if sys.stdout else logging.NullHandler()
        console.setFormatter(logging.Formatter("%(message)s"))
        log.addHandler(file_handler)
        log.addHandler(console)
        log.setLevel(logging.INFO)
    return log
