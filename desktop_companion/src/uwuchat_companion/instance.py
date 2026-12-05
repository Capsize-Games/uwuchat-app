"""Private single-instance commands for the desktop companion."""

from pathlib import Path

from PySide6.QtCore import QLockFile, QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

from .profile import companion_directory


class CompanionInstance(QObject):
    """Serialize startup and accept commands from the same OS user."""

    command_received = Signal(str)

    def __init__(self, base_path: Path) -> None:
        super().__init__()
        self._address = str(companion_directory(base_path) / "control.sock")
        self._lock = QLockFile(self._address + ".lock")
        self._server = QLocalServer(self)
        self._server.setSocketOptions(QLocalServer.UserAccessOption)
        self._server.newConnection.connect(self._accept)

    def start_or_send(self, command: str) -> bool:
        """Return true for the owner, or send a command to its window."""
        if not self._lock.tryLock(0):
            self._send(command)
            return False
        QLocalServer.removeServer(self._address)
        if not self._server.listen(self._address):
            self._lock.unlock()
            raise OSError(self._server.errorString())
        return True

    def _send(self, command: str) -> None:
        socket = QLocalSocket()
        socket.connectToServer(self._address)
        if not socket.waitForConnected(3000):
            raise OSError("Companion is starting; try again shortly.")
        socket.write((command + "\n").encode("ascii"))
        if not socket.waitForBytesWritten(3000):
            raise OSError("Cannot deliver companion command.")
        socket.disconnectFromServer()

    def _accept(self) -> None:
        while self._server.hasPendingConnections():
            socket = self._server.nextPendingConnection()
            socket.readyRead.connect(lambda s=socket: self._read(s))
            socket.disconnected.connect(socket.deleteLater)
            if socket.bytesAvailable():
                self._read(socket)

    def _read(self, socket: QLocalSocket) -> None:
        if socket.bytesAvailable() > 64:
            socket.abort()
            return
        if not socket.canReadLine():
            return
        command = bytes(socket.readLine(64)).decode("ascii", errors="ignore")
        if command.strip() in {"show", "toggle", "background", "quit"}:
            self.command_received.emit(command.strip())
        socket.disconnectFromServer()
