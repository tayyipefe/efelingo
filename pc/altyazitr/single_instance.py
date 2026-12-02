"""One copy of the program; starting it again shows the window of the running one."""
import ctypes
from pathlib import Path

from PySide6.QtCore import QLockFile, QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

WAIT_MS = 1000
ANY_PROCESS = -1


class SingleInstance(QObject):
    asked = Signal()      # somebody started the program again

    def __init__(self, folder: Path, name: str = "AltyaziTR"):
        super().__init__()
        self._name = name
        self._lock = QLockFile(str(folder / "app.lock"))
        self._lock.setStaleLockTime(0)      # old is not dead: the program runs for hours
        self._server = QLocalServer(self)
        self._server.setSocketOptions(QLocalServer.UserAccessOption)
        self._server.newConnection.connect(self._hear)

    def take(self) -> bool:
        """True when this is the only copy; otherwise the other one is asked to show itself."""
        if self._lock.tryLock(100):
            self._server.listen(self._name)
            return True
        ctypes.windll.user32.AllowSetForegroundWindow(ANY_PROCESS)
        socket = QLocalSocket()
        socket.connectToServer(self._name)
        socket.waitForConnected(WAIT_MS)
        socket.abort()
        return False

    def _hear(self) -> None:
        while (socket := self._server.nextPendingConnection()) is not None:
            socket.deleteLater()
        self.asked.emit()

    def leave(self) -> None:
        self._server.close()
        self._lock.unlock()
