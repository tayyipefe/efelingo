"""Opening the program again shows the window of the one that already runs."""
import time
import uuid

import pytest
from PySide6.QtWidgets import QApplication

from altyazitr.single_instance import SingleInstance


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


def wait(app, until, seconds=2.0):
    end = time.monotonic() + seconds
    while not until() and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)


def test_first_one_may_run(app, tmp_path):
    one = SingleInstance(tmp_path, f"t{uuid.uuid4().hex}")
    assert one.take()
    one.leave()


def test_second_one_ends_and_the_first_shows_its_window(app, tmp_path):
    name, asked = f"t{uuid.uuid4().hex}", []
    one, two = SingleInstance(tmp_path, name), SingleInstance(tmp_path, name)
    assert one.take()
    one.asked.connect(lambda: asked.append(1))
    assert not two.take()
    wait(app, lambda: asked)
    assert asked == [1]
    one.leave()


def test_many_starts_at_once_leave_one_program(app, tmp_path):
    name, asked = f"t{uuid.uuid4().hex}", []
    one = SingleInstance(tmp_path, name)
    assert one.take()
    assert not any(SingleInstance(tmp_path, name).take() for _ in range(14))
    # a window that is asked for before the program is ready comes when it is
    one.asked.connect(lambda: asked.append(1))
    wait(app, lambda: asked)
    assert asked
    one.leave()


def test_next_start_after_the_first_ended(app, tmp_path):
    name = f"t{uuid.uuid4().hex}"
    one = SingleInstance(tmp_path, name)
    assert one.take()
    one.leave()
    two = SingleInstance(tmp_path, name)
    assert two.take()
    two.leave()


def test_start_after_the_first_was_killed(app, tmp_path):
    import subprocess
    import sys
    from pathlib import Path
    name, here = f"t{uuid.uuid4().hex}", Path(__file__).parents[1]
    code = (f"import sys, os; sys.path.insert(0, r'{here}')\nfrom pathlib import Path\n"
            "from PySide6.QtWidgets import QApplication\n"
            "from altyazitr.single_instance import SingleInstance\na = QApplication([])\n"
            f"print(SingleInstance(Path(r'{tmp_path}'), '{name}').take()); sys.stdout.flush(); os._exit(1)")
    assert "True" in subprocess.run([sys.executable, "-c", code], capture_output=True, text=True).stdout
    one = SingleInstance(tmp_path, name)
    assert one.take()
    one.leave()
