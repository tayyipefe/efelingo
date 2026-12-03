"""What the icon on the desktop opens: the program with its own libraries and without a console."""
import os
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
room = {**os.environ, "__PYVENV_LAUNCHER__": str(here / ".venv" / "Scripts" / "pythonw.exe")}
subprocess.Popen([sys.executable, "-m", "altyazitr.app", *sys.argv[1:]], cwd=here, env=room)
