"""Profile-picture chooser embedded in native account settings."""

from __future__ import annotations

import base64
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFileDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton, QWidget,
)

from .profile_picture import clear_profile_picture, save_profile_picture


class ProfilePictureControls(QWidget):
    """Select, preview, or remove the user's local profile picture."""

    picture_changed = Signal(str)

    def __init__(self, base_path: Path | None, picture: str = "") -> None:
        super().__init__()
        self._base_path = base_path
        self._picture = picture
        self._build()

    def _build(self) -> None:
        self.preview = QLabel()
        self.preview.setFixedSize(48, 48)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.choose = QPushButton("Choose picture")
        self.remove = QPushButton("Remove")
        self.choose.setEnabled(self._base_path is not None)
        self.status = QLabel("Optional profile picture")
        self.status.setObjectName("mutedText")
        self.choose.clicked.connect(self._choose)
        self.remove.clicked.connect(self._remove)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.preview)
        layout.addWidget(self.choose)
        layout.addWidget(self.remove)
        layout.addWidget(self.status, 1)
        self._show_picture()

    def _show_picture(self) -> None:
        pixmap = QPixmap()
        if self._picture.startswith("data:image/png;base64,"):
            try:
                encoded = self._picture.split(",", 1)[1]
                pixmap.loadFromData(base64.b64decode(encoded))
            except ValueError:
                pass
        self.preview.setPixmap(pixmap.scaled(
            48, 48, Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        ))
        self.remove.setEnabled(
            self._base_path is not None and not pixmap.isNull()
        )

    def _choose(self) -> None:
        source, _selected = QFileDialog.getOpenFileName(
            self, "Choose profile picture", "",
            "Images (*.png *.jpg *.jpeg *.webp *.bmp)",
        )
        if not source:
            return
        if self._base_path is None:
            return
        try:
            self._picture = save_profile_picture(
                self._base_path, Path(source)
            )
        except (OSError, ValueError) as error:
            QMessageBox.warning(self, "Profile picture", str(error))
            return
        self._show_picture()
        self.status.setText("Saved")
        self.picture_changed.emit(self._picture)

    def _remove(self) -> None:
        if self._base_path is None:
            return
        clear_profile_picture(self._base_path)
        self._picture = ""
        self.preview.clear()
        self.remove.setEnabled(False)
        self.status.setText("Removed")
        self.picture_changed.emit("")


__all__ = ["ProfilePictureControls"]
