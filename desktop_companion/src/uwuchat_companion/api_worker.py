"""Short-lived Qt thread for blocking UwUchat client requests."""

from __future__ import annotations

from threading import Event
from typing import Any

from PySide6.QtCore import QThread, Signal

from .api_service import execute


class ApiWorker(QThread):
    """Run one service operation off the GUI thread."""

    succeeded = Signal(str, object)
    failed = Signal(str, str)
    progress = Signal(str)
    stream = Signal(str)

    def __init__(self, action: str, values: dict[str, Any]) -> None:
        super().__init__()
        self._action = action
        self._values = values
        self._cancel_requested = Event()

    def cancel(self) -> None:
        """Ask an active chat stream to cancel on its WebSocket."""
        self._cancel_requested.set()

    def run(self) -> None:
        action = self._action
        values = self._values
        self._values = {}
        try:
            result = execute(
                action, values, self.progress.emit, self.stream.emit,
                self._cancel_requested,
            )
            self.succeeded.emit(action, result)
        except Exception as error:
            self.failed.emit(action, str(error))
        finally:
            values.clear()


__all__ = ["ApiWorker"]
