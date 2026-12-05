"""Plain window shown while UwUChat is not open yet."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QCloseEvent, QGuiApplication
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from .local_node import (
    default_origin,
    is_loopback_origin,
    launch_node,
    node_is_up,
)
from .window_chrome import app_icon, ghost_pixmap

_POLL_MS = 1000
_WAIT_TICKS = 120
_WITH_LAUNCHER = (
    "This window chats with the UwUChat app on this computer, "
    "and that app is not open yet."
)
_WITHOUT_LAUNCHER = (
    "Open the app called UwUChat Local Node, which is in the "
    "same folder where you got this app, and this window will "
    "carry on by itself once UwUChat is open."
)


class NodeWaitWindow(QWidget):
    """Say UwUChat is closed, and open it when we can."""

    ready = Signal(str)
    cancelled = Signal()

    def __init__(self, origin: str, launcher: Path | None) -> None:
        super().__init__()
        self._origin = origin
        self._launcher = launcher
        self._done = False
        self._ticks = 0
        self.setWindowTitle("UwUchat")
        self.setWindowIcon(app_icon())
        self.setFixedSize(420, 320)
        self._build()
        self._center()
        self._timer = QTimer(self)
        self._timer.setInterval(_POLL_MS)
        self._timer.timeout.connect(self._check)
        self._timer.start()

    def _build(self) -> None:
        self.heading = QLabel("UwUChat is not open yet")
        self.heading.setObjectName("pageTitle")
        self.body = QLabel(
            _WITH_LAUNCHER if self._launcher else _WITHOUT_LAUNCHER
        )
        self.body.setWordWrap(True)
        self.status = QLabel("")
        self.status.setObjectName("mutedText")
        self.status.setWordWrap(True)
        self._add_widgets()

    def _add_widgets(self) -> None:
        avatar = QLabel()
        avatar.setPixmap(ghost_pixmap(56))
        avatar.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.addWidget(avatar)
        layout.addWidget(self.heading, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(self.body)
        layout.addWidget(self.status)
        layout.addStretch(1)
        self._add_buttons(layout)

    def _add_buttons(self, layout: QVBoxLayout) -> None:
        self.open_button: QPushButton | None = None
        if self._launcher is not None:
            self.open_button = QPushButton("Open UwUChat")
            self.open_button.clicked.connect(self._open)
            layout.addWidget(self.open_button)
        self.close_button = QPushButton("Close")
        self.close_button.clicked.connect(self.close)
        layout.addWidget(self.close_button)

    def _center(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        point = screen.availableGeometry().center()
        self.move(point - self.rect().center())

    def _open(self) -> None:
        if self._launcher is None or self.open_button is None:
            return
        self.open_button.setEnabled(False)
        self._ticks = 0
        self.status.setText(
            "Opening UwUChat… this can take a little while."
        )
        try:
            launch_node(self._launcher)
        except OSError:
            self.status.setText(
                "UwUChat could not be opened from here. Open "
                "UwUChat Local Node yourself, then this window "
                "will carry on."
            )
            self.open_button.setEnabled(True)

    def _saved_origin(self) -> str | None:
        fresh = default_origin()
        if fresh == self._origin or not is_loopback_origin(fresh):
            return None
        return fresh

    def _check(self) -> None:
        if self._done:
            return
        if node_is_up(self._origin, timeout=0.5):
            self._finish_ready()
            return
        saved = self._saved_origin()
        if saved is not None and node_is_up(saved, timeout=0.5):
            self._origin = saved
            self._finish_ready()
            return
        if self.open_button is None or self.open_button.isEnabled():
            return
        self._ticks += 1
        if self._ticks >= _WAIT_TICKS:
            self._wait_gave_up()

    def _wait_gave_up(self) -> None:
        self.status.setText(
            "UwUChat did not open. Try Open UwUChat again, or "
            "open UwUChat Local Node yourself."
        )
        if self.open_button is not None:
            self.open_button.setEnabled(True)

    def _finish_ready(self) -> None:
        self._done = True
        self._timer.stop()
        self.ready.emit(self._origin)
        self.close()

    def closeEvent(self, event: QCloseEvent) -> None:
        """Stop checking, and say if the person gave up."""
        self._timer.stop()
        if not self._done:
            self.cancelled.emit()
        super().closeEvent(event)


__all__ = ["NodeWaitWindow"]
