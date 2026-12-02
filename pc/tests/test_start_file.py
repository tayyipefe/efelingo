"""The start file must not open a black window: closing that one kills the program."""
import os
import shutil
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
START = ROOT / "Altyazi TR Baslat.bat"
LOOK = """import ctypes, sys
from pathlib import Path
Path(sys.argv[1]).write_text(f"{ctypes.windll.kernel32.GetConsoleWindow()}|{sys.prefix}|{sys.stdout}")
"""


def test_program_starts_without_a_console_and_with_its_own_libraries(tmp_path):
    (tmp_path / "pc" / "altyazitr").mkdir(parents=True)
    (tmp_path / "pc" / "altyazitr" / "__init__.py").write_text("")
    out = tmp_path / "seen.txt"
    (tmp_path / "pc" / "altyazitr" / "app.py").write_text(LOOK.replace("sys.argv[1]", f"r'{out}'"))
    venv = ROOT / "pc" / ".venv"
    (tmp_path / "pc" / ".venv").mkdir()
    shutil.copy(venv / "pyvenv.cfg", tmp_path / "pc" / ".venv")
    shutil.copytree(venv / "Scripts", tmp_path / "pc" / ".venv" / "Scripts",
                    ignore=lambda d, names: [n for n in names if not n.startswith("python")])
    shutil.copy(START, tmp_path)
    subprocess.run(["cmd", "/c", str(tmp_path / START.name)], timeout=30,
                   env={**os.environ, "PYTHONUTF8": "1"})
    end = time.monotonic() + 15
    while not out.exists() and time.monotonic() < end:
        time.sleep(0.1)
    time.sleep(0.2)
    console, prefix, stdout = out.read_text().split("|")
    assert console == "0"
    assert Path(prefix) == tmp_path / "pc" / ".venv"
    assert stdout == "None"
