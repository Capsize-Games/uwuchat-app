"""Private local profile-picture storage for the desktop companion."""

from __future__ import annotations

import base64
import os
from pathlib import Path

from PySide6.QtCore import QByteArray, QBuffer, QIODevice, Qt
from PySide6.QtGui import QImageReader

from .profile import companion_directory

_PICTURE_NAME = "profile-picture.png"
_MAX_SOURCE_BYTES = 10_000_000
_MAX_DATA_URL_BYTES = 1_500_000


def save_profile_picture(base_path: Path, source: Path) -> str:
    """Validate, scale, and privately save one image as PNG."""
    if source.stat().st_size > _MAX_SOURCE_BYTES:
        raise ValueError("Choose an image smaller than 10 MB.")
    reader = QImageReader(str(source))
    reader.setAutoTransform(True)
    image = reader.read()
    if image.isNull():
        raise ValueError("The selected file is not a supported image.")
    scaled = image.scaled(
        256, 256, Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    data = QByteArray()
    buffer = QBuffer(data)
    if not buffer.open(QIODevice.OpenModeFlag.WriteOnly):
        raise OSError("Could not prepare the profile picture.")
    try:
        if not scaled.save(buffer, "PNG"):
            raise OSError("Could not encode the profile picture.")
    finally:
        buffer.close()
    target = companion_directory(base_path) / _PICTURE_NAME
    target.write_bytes(bytes(data))
    if os.name == "posix":
        target.chmod(0o600)
    return _data_url(bytes(data))


def clear_profile_picture(base_path: Path) -> None:
    """Remove the private profile picture if one is set."""
    (companion_directory(base_path) / _PICTURE_NAME).unlink(missing_ok=True)


def profile_picture_data_url(base_path: Path) -> str:
    """Return a small PNG data URL for the offline transcript renderer."""
    path = companion_directory(base_path) / _PICTURE_NAME
    try:
        data = path.read_bytes()
    except OSError:
        return ""
    if len(data) > _MAX_DATA_URL_BYTES or not data.startswith(
        b"\x89PNG\r\n\x1a\n"
    ):
        return ""
    return _data_url(data)


def _data_url(data: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(data).decode("ascii")


__all__ = [
    "clear_profile_picture", "profile_picture_data_url",
    "save_profile_picture",
]
