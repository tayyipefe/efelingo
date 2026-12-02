"""A program without a window must leave a trace when it stops by itself."""
import logging
import subprocess
import sys
import threading

from altyazitr import log as module


def run(code, folder):
    start = (f"import sys; sys.path.insert(0, r'{module.LOG_DIR.parent}')\n"
             "from pathlib import Path\nfrom altyazitr.log import record_crashes\n"
             f"record_crashes(Path(r'{folder}'))\n")
    return subprocess.run([sys.executable, "-c", start + code], capture_output=True, timeout=60)


def test_a_crash_in_a_library_leaves_the_place_it_happened(tmp_path):
    done = run("import ctypes\ndef broken(): ctypes.string_at(0)\nbroken()", tmp_path)
    assert done.returncode != 0 or done.stderr
    run("import faulthandler\ndef very_broken(): faulthandler._sigabrt()\nvery_broken()", tmp_path)
    assert "very_broken" in (tmp_path / "cokme.log").read_text(encoding="utf-8", errors="replace")


def test_starting_again_keeps_the_trace(tmp_path):
    run("import faulthandler\ndef very_broken(): faulthandler._sigabrt()\nvery_broken()", tmp_path)
    run("pass", tmp_path)
    assert "very_broken" in (tmp_path / "cokme.log").read_text(encoding="utf-8", errors="replace")


def test_a_big_trace_file_is_put_aside(tmp_path):
    (tmp_path / "cokme.log").write_bytes(b"x" * (module.BIG_TRACE + 1))
    run("pass", tmp_path)
    assert (tmp_path / "cokme.log").stat().st_size < 1000
    assert (tmp_path / "cokme-eski.log").stat().st_size > module.BIG_TRACE


def test_errors_nobody_caught_are_logged(caplog, monkeypatch):
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    monkeypatch.setattr(threading, "excepthook", threading.excepthook)
    module.log_uncaught()
    with caplog.at_level(logging.ERROR, "AltyaziTR"):
        try:
            raise ValueError("first")
        except ValueError as error:
            sys.excepthook(type(error), error, error.__traceback__)

        def job():
            raise KeyError("second")
        thread = threading.Thread(target=job)
        thread.start()
        thread.join()
    assert "first" in caplog.text and "second" in caplog.text


def test_the_log_says_when_the_last_run_did_not_end_properly(tmp_path, caplog):
    with caplog.at_level(logging.INFO, "AltyaziTR"):
        module.note_start(tmp_path / "calisiyor")
        assert "kapanmamış" not in caplog.text
        module.note_end(tmp_path / "calisiyor")
        module.note_start(tmp_path / "calisiyor")
        assert "kapanmamış" not in caplog.text
        module.note_start(tmp_path / "calisiyor")
    assert "kapanmamış" in caplog.text
