"""Logging setup shared by every module (tag: AltyaziTR)."""
import faulthandler
import logging
import os
import sys
import threading
from pathlib import Path

LOG_DIR = Path(__file__).resolve().parents[1] / "logs"
BIG_TRACE = 1_000_000
_trace = None       # must stay open as long as the program runs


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


def record_crashes(folder: Path = LOG_DIR) -> None:
    """A crash inside a library ends the program at once; this writes where it happened."""
    global _trace
    folder.mkdir(exist_ok=True)
    path = folder / "cokme.log"
    if path.exists() and path.stat().st_size > BIG_TRACE:
        os.replace(path, folder / "cokme-eski.log")
    _trace = open(path, "a", encoding="utf-8")
    faulthandler.enable(_trace)


def log_uncaught() -> None:
    """Without a console, errors nobody caught would disappear."""
    def main_error(kind, error, trace):
        get_logger().error("Beklenmeyen hata", exc_info=(kind, error, trace))

    def thread_error(info):
        get_logger().error("Beklenmeyen hata (arka plan)",
                           exc_info=(info.exc_type, info.exc_value, info.exc_traceback))
    sys.excepthook, threading.excepthook = main_error, thread_error


def note_start(mark: Path) -> None:
    if mark.exists():
        get_logger().warning("Program geçen sefer düzgün kapanmamış")
    mark.write_text(str(os.getpid()), encoding="utf-8")
    get_logger().info("Program açıldı")


def note_end(mark: Path) -> None:
    mark.unlink(missing_ok=True)
    get_logger().info("Program kapandı")
