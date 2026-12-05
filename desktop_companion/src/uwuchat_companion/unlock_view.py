"""Native password prompt for unlocking Capsize-linked chat history."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout,
    QWidget,
)

from .window_chrome import ghost_pixmap


class UnlockView(QWidget):
    """Unlock existing encrypted chat data without replacing its identity."""

    unlock_requested = Signal(str, bool)
    back_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.status = QLabel("Enter your UwUchat password to unlock chat history.")
        self.status.setWordWrap(True)
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.remember_password = QCheckBox("Remember password")
        self.remember_password.setToolTip(
            "Save this password in the operating system keyring."
        )
        self.password.returnPressed.connect(self._submit)
        self.unlock = QPushButton("Unlock chat")
        self.unlock.clicked.connect(self._submit)
        self._build()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        identity = QHBoxLayout()
        avatar = QLabel()
        avatar.setPixmap(ghost_pixmap(56))
        identity.addWidget(avatar)
        identity.addWidget(QLabel("Unlock your chat"), 1)
        form = QFormLayout()
        form.addRow("UwUchat password", self.password)
        form.addRow("", self.remember_password)
        layout.addStretch(1)
        layout.addLayout(identity)
        layout.addWidget(self.status)
        layout.addLayout(form)
        layout.addWidget(self.unlock)
        back = QPushButton("Back to sign in")
        back.clicked.connect(self.back_requested)
        layout.addWidget(back)
        layout.addStretch(2)

    def _submit(self) -> None:
        password = self.password.text()
        self.password.clear()
        if password:
            self.unlock_requested.emit(
                password, self.remember_password.isChecked()
            )

    def set_remember_password_state(self, available: bool, checked: bool) -> None:
        self.remember_password.setEnabled(available)
        if not available:
            self.remember_password.setToolTip(
                "The operating system keyring is unavailable."
            )
        self.remember_password.setChecked(available and checked)

    def set_busy(self, busy: bool) -> None:
        self.password.setEnabled(not busy)
        self.unlock.setEnabled(not busy)
        self.status.setText("Unlocking chat history…" if busy else "Enter your UwUchat password to unlock chat history.")

    def show_error(self, message: str) -> None:
        self.password.clear()
        self.status.setText(message)


__all__ = ["UnlockView"]
