"""Native key management and password recovery forms."""

from typing import Any

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
    QStackedWidget, QVBoxLayout, QWidget, QApplication,
)

from .icon_button import IconButton


def _centered(widget: QWidget) -> QHBoxLayout:
    row = QHBoxLayout()
    row.addStretch(1)
    row.addWidget(widget)
    row.addStretch(1)
    return row


class RecoveryDialog(QDialog):
    """Collect recovery credentials and show one-time keys in memory."""

    action_requested = Signal(str, dict)
    recovery_completed = Signal()

    def __init__(self, mode: str, parent=None) -> None:
        super().__init__(parent)
        self._mode = mode
        self._enabled = False
        self._action = ""
        self._init_controls()
        self._build()
        self.pages.setCurrentIndex(0 if mode == "manage" else 1)
        self.status.setText("Checking recovery key…" if mode == "manage" else "")

    def _init_controls(self) -> None:
        self._recover_button = IconButton("key-round", "Recover account")
        self.setWindowTitle("UwUchat account recovery")
        self.setMinimumWidth(420)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        self.pages = QStackedWidget()
        self.key_edit = QLineEdit()
        self.key_edit.setReadOnly(True)
        self.saved = QCheckBox("I saved this key in my password manager")
        self.done_button = IconButton("chevron-right", "Continue")
        self.done_button.setEnabled(False)
        self.done_button.clicked.connect(self._finish)
        self.saved.toggled.connect(self.done_button.setEnabled)

    def _build(self) -> None:
        self._build_manage_page()
        self._build_recover_page()
        self._build_key_page()
        layout = QVBoxLayout(self)
        layout.addWidget(self.pages)
        layout.addWidget(self.status)

    def _build_manage_page(self) -> None:
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        form = QFormLayout()
        form.addRow("Current password", self.password)
        self.manage_button = IconButton("plus", "Create recovery key")
        self.manage_button.clicked.connect(self._manage_key)
        self.revoke_button = IconButton("minus", "Revoke recovery key")
        self.revoke_button.clicked.connect(self._revoke_key)
        row = QHBoxLayout()
        row.addWidget(self.manage_button)
        row.addWidget(self.revoke_button)
        row.addStretch(1)
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel("Recovery key"))
        layout.addLayout(form)
        layout.addLayout(row)
        self.pages.addWidget(page)

    def _build_recover_page(self) -> None:
        self.email = QLineEdit()
        self.email.setPlaceholderText("Email address")
        self.recovery_key = QLineEdit()
        self.recovery_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.recovery_key.setPlaceholderText("Recovery key")
        self.new_password = QLineEdit()
        self.new_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.new_password.setPlaceholderText("New password")
        self.confirm_password = QLineEdit()
        self.confirm_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.confirm_password.setPlaceholderText("Confirm new password")
        self._add_recovery_page()

    def _add_recovery_page(self) -> None:
        form = QFormLayout()
        form.addRow("Account email", self.email)
        form.addRow("Recovery key", self.recovery_key)
        form.addRow("New password", self.new_password)
        form.addRow("Confirm password", self.confirm_password)
        self._recover_button.clicked.connect(self._recover)
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel("Recover account with a key"))
        layout.addLayout(form)
        layout.addLayout(_centered(self._recover_button))
        self.pages.addWidget(page)

    def _build_key_page(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel("Save this recovery key once"))
        layout.addWidget(self.key_edit)
        copy = IconButton("copy", "Copy key")
        copy.clicked.connect(self._copy_key)
        layout.addLayout(_centered(copy))
        layout.addWidget(self.saved)
        layout.addLayout(_centered(self.done_button))
        self.pages.addWidget(page)

    def request_status(self) -> None:
        self._request("key_status", {})

    def _manage_key(self) -> None:
        action = "key_rotate" if self._enabled else "key_create"
        self._request(action, {"password": self.password.text()})
        self.password.clear()

    def _revoke_key(self) -> None:
        self._request("key_revoke", {"password": self.password.text()})
        self.password.clear()

    def _recover(self) -> None:
        if self.new_password.text() != self.confirm_password.text():
            self.status.setText("Passwords do not match.")
            return
        values = self._recovery_values()
        self.recovery_key.clear()
        self.new_password.clear()
        self.confirm_password.clear()
        self._request("password_recovery", values)

    def _recovery_values(self) -> dict[str, str]:
        return {"email": self.email.text().strip(),
                "recovery_key": self.recovery_key.text().strip(),
                "password": self.new_password.text()}

    def _request(self, action: str, values: dict[str, Any]) -> None:
        self._action = action
        self.status.setText("Working…")
        self.set_busy(True)
        self.action_requested.emit(action, values)

    def set_busy(self, busy: bool) -> None:
        for button in (self.manage_button, self.revoke_button,
                       self._recover_button):
            button.setEnabled(not busy)

    def handle_result(self, action: str, result: dict[str, Any]) -> None:
        self.set_busy(False)
        if action == "key_status":
            self._apply_status(result)
        elif action in {"key_create", "key_rotate", "password_recovery"}:
            self._show_key(result.get("recovery_key", ""), action)
        elif action == "key_revoke":
            self._enabled = False
            self.status.setText("Recovery key revoked.")

    def _apply_status(self, result: dict[str, Any]) -> None:
        self._enabled = bool(result.get("enabled"))
        label = ("Rotate recovery key" if self._enabled
                 else "Create recovery key")
        icon = "rotate-cw" if self._enabled else "plus"
        self.manage_button.set_icon(icon)
        self.manage_button.set_label(label)
        self.revoke_button.setEnabled(self._enabled)
        created = result.get("created_at") or ""
        self.status.setText(f"Recovery key active since {created}" if self._enabled else "No recovery key is active.")

    def _show_key(self, key: str, action: str) -> None:
        self.key_edit.setText(key)
        self._mode = "recover" if action == "password_recovery" else self._mode
        self._enabled = True
        self.saved.setChecked(False)
        label = "Return to sign in" if self._mode == "recover" else "Done"
        self.done_button.set_label(label)
        self.pages.setCurrentIndex(2)
        self.status.setText("Copy and save this key before continuing.")

    def _copy_key(self) -> None:
        QApplication.clipboard().setText(self.key_edit.text())
        self.status.setText("Key copied. Save it in your password manager.")

    def _finish(self) -> None:
        self.key_edit.clear()
        if self._mode == "recover":
            self.recovery_completed.emit()
        self.accept()

    def handle_error(self, message: str) -> None:
        self.set_busy(False)
        self.status.setText(message)

    def closeEvent(self, event) -> None:
        self.key_edit.clear()
        self.recovery_key.clear()
        self.password.clear()
        self.new_password.clear()
        self.confirm_password.clear()
        event.accept()


__all__ = ["RecoveryDialog"]
