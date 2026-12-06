"""Native credential form for the desktop companion."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox, QFormLayout, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QVBoxLayout, QWidget,
)

from .window_chrome import ghost_pixmap


class LoginView(QWidget):
    """Collect login credentials without browser controls."""

    login_requested = Signal(str, str, bool)
    recovery_requested = Signal()
    capsize_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._capsize_enabled = True
        self.identifier = QLineEdit()
        self.identifier.setPlaceholderText("Email or username")
        self.identifier.setClearButtonEnabled(True)
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setPlaceholderText("Password")
        self.remember_password = QCheckBox("Remember password")
        self.remember_password.setToolTip(
            "Save this password in the operating system keyring."
        )
        self.password.returnPressed.connect(self._submit)
        self.status = QLabel("Sign in to your UwUchat account")
        self.status.setWordWrap(True)
        self._build()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.addStretch(1)
        layout.addLayout(self._identity_layout())
        layout.addWidget(self._credential_card())
        layout.addWidget(self.status)
        layout.addWidget(self.sign_in)
        layout.addWidget(self.recover)
        layout.addWidget(self.capsize)
        layout.addStretch(2)

    def _identity_layout(self) -> QHBoxLayout:
        identity = QHBoxLayout()
        avatar = QLabel()
        avatar.setPixmap(ghost_pixmap(56))
        identity.addWidget(avatar)
        identity.addWidget(QLabel("UwUchat"), 1)
        return identity

    def _credential_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("loginCard")
        form = QFormLayout(card)
        form.addRow("Email or username", self.identifier)
        form.addRow("Password", self.password)
        form.addRow("", self.remember_password)
        self.sign_in = QPushButton("Sign in")
        self.sign_in.setDefault(True)
        self.sign_in.clicked.connect(self._submit)
        self.recover = QPushButton("Recover with a key")
        self.recover.setFlat(True)
        self.recover.clicked.connect(self.recovery_requested)
        self.capsize = QPushButton("Continue with Capsize")
        self.capsize.clicked.connect(self.capsize_requested)
        return card

    def _submit(self) -> None:
        identifier = self.identifier.text().strip()
        password = self.password.text()
        if identifier and password:
            self.password.clear()
            self.login_requested.emit(
                identifier, password, self.remember_password.isChecked()
            )

    def set_remember_password_state(
        self, available: bool, checked: bool, identifier: str = ""
    ) -> None:
        self.remember_password.setEnabled(available)
        if not available:
            self.remember_password.setToolTip(
                "The operating system keyring is unavailable."
            )
        self.remember_password.setChecked(available and checked)
        if identifier and not self.identifier.text():
            self.identifier.setText(identifier)

    def set_capsize_enabled(self, enabled: bool) -> None:
        self._capsize_enabled = bool(enabled)
        self.capsize.setVisible(self._capsize_enabled)
        self.capsize.setEnabled(self._capsize_enabled)

    def set_busy(self, busy: bool) -> None:
        self.sign_in.setEnabled(not busy)
        self.recover.setEnabled(not busy)
        self.capsize.setEnabled(not busy and self._capsize_enabled)
        self.status.setText("Signing in…" if busy else "")

    def show_error(self, message: str) -> None:
        self.status.setText(message)
        self.password.clear()


__all__ = ["LoginView"]
