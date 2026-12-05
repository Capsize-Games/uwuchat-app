"""Narrow native bridge used by the packaged renderer's copy buttons."""

from PySide6.QtCore import QObject, Slot
from PySide6.QtGui import QGuiApplication


class ClipboardBridge(QObject):
    @Slot(str, result=bool)
    def copyText(self, text: str) -> bool:
        QGuiApplication.clipboard().setText(text)
        return True


__all__ = ["ClipboardBridge"]
