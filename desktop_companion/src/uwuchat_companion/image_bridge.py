"""Native save-dialog bridge for generated chat images."""

from __future__ import annotations

import base64
import os

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtGui import QGuiApplication, QImage
from PySide6.QtWidgets import QFileDialog

_DATA_URL_PREFIX = "data:image/png;base64,"
_MAX_IMAGE_BYTES = 15_000_000
_PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


class ImageBridge(QObject):
    """Copy or save generated images through native desktop dialogs."""

    saved = Signal(str)
    failed = Signal(str)

    @Slot(str, result=bool)
    def copyImage(self, data_url: str) -> bool:
        """Place a validated generated PNG on the system clipboard."""
        raw = decode_data_url(data_url)
        image = QImage.fromData(raw, "PNG") if raw is not None else QImage()
        if image.isNull():
            self.failed.emit("That image is no longer available.")
            return False
        QGuiApplication.clipboard().setImage(image)
        return True

    @Slot(str, str)
    def saveImage(self, data_url: str, filename: str) -> None:
        """Decode *data_url* and save it under a user-chosen path."""
        raw = decode_data_url(data_url)
        if raw is None:
            self.failed.emit("That image is no longer available.")
            return
        target, _selected = QFileDialog.getSaveFileName(
            None, "Save generated image", sanitize_filename(filename),
            "PNG image (*.png)",
        )
        if not target:
            return
        if not target.lower().endswith(".png"):
            target += ".png"
        if _write_bytes(target, raw):
            self.saved.emit(target)
        else:
            self.failed.emit("Could not save that image.")


def decode_data_url(data_url: str) -> bytes | None:
    """Return PNG bytes for one data URL, or None when invalid."""
    if not isinstance(data_url, str):
        return None
    if not data_url.startswith(_DATA_URL_PREFIX):
        return None
    try:
        raw = base64.b64decode(data_url[len(_DATA_URL_PREFIX):], validate=True)
    except ValueError:
        return None
    if len(raw) > _MAX_IMAGE_BYTES or not raw.startswith(_PNG_MAGIC):
        return None
    return raw


def sanitize_filename(filename: str) -> str:
    """Return a safe leaf PNG name for the save dialog default."""
    leaf = os.path.basename(str(filename or ""))
    stem = os.path.splitext(leaf)[0]
    cleaned = "".join(
        ch for ch in stem if ch.isalnum() or ch in ("-", "_", " ")
    ).strip()[:80]
    return (cleaned or "generated-image") + ".png"


def _write_bytes(target: str, raw: bytes) -> bool:
    """Write *raw* to *target*; return True on success."""
    try:
        with open(target, "wb") as handle:
            handle.write(raw)
    except OSError:
        return False
    return True


__all__ = ["ImageBridge", "decode_data_url", "sanitize_filename"]
