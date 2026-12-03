"""One copy of the program; starting it again shows the window of the running one.

A newer version takes the place of an older one that still runs.
"""
import ctypes
import sys
from pathlib import Path

from PySide6.QtCore import QLockFile, QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

WAIT_MS = 1000
ANY_PROCESS = -1
LEAVE = b"leave"
GOING_MS = 20_000         # the older one ends its work first
HERE = Path(__file__).resolve().parent


def newest() -> int:
    """Tells an older version of the program from a newer one."""
    files = list(HERE.glob("*.py")) or [Path(sys.executable)]
    return max(int(f.stat().st_mtime) for f in files)


class SingleInstance(QObject):
    asked = Signal()      # somebody started the program again
    replaced = Signal()   # a newer version was started and waits for this one to end

    def __init__(self, folder: Path, name: str = "AltyaziTR", stamp: int | None = None):
        super().__init__()
        self._name = name
        self._stamp, self._note = newest() if stamp is None else stamp, folder / "app.stamp"
        self._lock = QLockFile(str(folder / "app.lock"))
        self._lock.setStaleLockTime(0)      # old is not dead: the program runs for hours
        self._server = QLocalServer(self)
        self._server.setSocketOptions(QLocalServer.UserAccessOption)
        self._server.newConnection.connect(self._hear)

    def take(self) -> bool:
        """True when this is the only copy; otherwise the other one is asked to show itself."""
        if self._lock.tryLock(100):
            return self._begin()
        ctypes.windll.user32.AllowSetForegroundWindow(ANY_PROCESS)
        newer = self._running_stamp() < self._stamp
        socket = QLocalSocket()
        socket.connectToServer(self._name)
        if socket.waitForConnected(WAIT_MS) and newer:
            socket.write(LEAVE)
            socket.waitForBytesWritten(WAIT_MS)
            if self._lock.tryLock(GOING_MS):
                return self._begin()
        socket.abort()
        return False

    def _begin(self) -> bool:
        self._note.write_text(str(self._stamp), encoding="utf-8")
        self._server.listen(self._name)
        return True

    def _running_stamp(self) -> int:
        try:
            return int(self._note.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return self._stamp       # unknown, so nobody is asked to leave

    def _hear(self) -> None:
        leave = False
        while (socket := self._server.nextPendingConnection()) is not None:
            socket.waitForReadyRead(50)
            leave = leave or bytes(socket.readAll()) == LEAVE
            socket.deleteLater()
        (self.replaced if leave else self.asked).emit()

    def leave(self) -> None:
        self._server.close()
        self._lock.unlock()
