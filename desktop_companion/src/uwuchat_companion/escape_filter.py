"""Collapse the companion when Escape is pressed while focused."""

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QApplication


class EscapeFilter(QObject):
    """Collapse only when the companion owns keyboard focus."""

    def __init__(self, window) -> None:
        super().__init__(window)
        self._window = window

    def eventFilter(self, watched, event) -> bool:
        if (event.type() == QEvent.KeyPress
                and event.key() == Qt.Key_Escape
                and QApplication.activeWindow() == self._window):
            self._window.collapse()
            return True
        return False
