"""Instant loading window shown while the companion starts up."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from .window_chrome import ghost_pixmap


class LoadingSplash(QWidget):
    """Small titled window so startup never looks dead.

    Uses a normal window frame (not a splash flag) so the taskbar
    shows UwUchat during the slow Chromium initialization.
    """

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("UwUchat")
        self.setFixedSize(340, 170)
        self.setStyleSheet(
            "background: #17171f; color: #c8c8c8; font-size: 14px;"
        )
        self.name_label = QLabel("UwUchat")
        self.name_label.setStyleSheet("font-size: 20px; font-weight: 700;")
        self.status_label = QLabel("Loading…")
        self.status_label.setStyleSheet("color: #a0a0a8;")
        self._build()
        self._center()

    def _build(self) -> None:
        avatar = QLabel()
        avatar.setPixmap(ghost_pixmap(56))
        title_row = QHBoxLayout()
        title_row.addStretch(1)
        title_row.addWidget(avatar)
        title_row.addWidget(self.name_label)
        title_row.addStretch(1)
        layout = QVBoxLayout(self)
        layout.addStretch(1)
        layout.addLayout(title_row)
        layout.addWidget(self.status_label, 0,
                         Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch(1)

    def _center(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        point = screen.availableGeometry().center() - self.rect().center()
        self.move(point)

    def set_status(self, text: str) -> None:
        """Replace the one-line loading status."""
        self.status_label.setText(text)


__all__ = ["LoadingSplash"]
