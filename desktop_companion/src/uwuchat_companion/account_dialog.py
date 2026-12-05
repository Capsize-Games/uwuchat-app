"""Native Capsize account linking and social settings dialog."""

from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
    QLineEdit, QScrollArea, QTabWidget, QVBoxLayout, QWidget,
)

from .icon_button import IconButton

from .companion_preference_controls import CompanionPreferenceControls
from .profile_picture_controls import ProfilePictureControls
from .social_connections_view import SocialConnectionsView
from .theme import THEMES


class AccountSettingsDialog(QDialog):
    """Show account and connection settings in separate tabs."""

    action_requested = Signal(str, dict)
    theme_changed = Signal(str)
    recovery_requested = Signal()
    profile_picture_changed = Signal(str)

    def __init__(self, theme_name: str = "UwU", parent=None,
                 display_name: str = "You", base_path: Path | None = None,
                 response_settings: dict | None = None,
                 profile_picture: str = "") -> None:
        super().__init__(parent)
        self.setWindowTitle("Account and connections")
        self.setMinimumSize(580, 560)
        self.resize(640, 760)
        self.setSizeGripEnabled(True)
        self.display_name_edit = QLineEdit(display_name)
        self.display_name_edit.setMaxLength(40)
        self.profile_controls = ProfilePictureControls(
            base_path, profile_picture
        )
        self.profile_controls.picture_changed.connect(
            self.profile_picture_changed.emit
        )
        self.preferences = CompanionPreferenceControls(
            response_settings
        )
        self.current_password = QLineEdit()
        self.current_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.theme = QComboBox()
        self.theme.addItems(THEMES)
        self.theme.setCurrentText(theme_name)
        self.theme.currentTextChanged.connect(self.theme_changed)
        self.social = SocialConnectionsView()
        self._build()

    def _build(self) -> None:
        self.tabs = QTabWidget()
        self.tabs.addTab(self._account_page(), "Account")
        self.tabs.addTab(self._social_page(), "Connections")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 18)
        layout.addWidget(self.tabs)
        self.social.action_requested.connect(self.action_requested)

    def _social_page(self) -> QScrollArea:
        page = QScrollArea()
        page.setWidgetResizable(True)
        page.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        page.setWidget(self.social)
        return page

    def _account_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(14)
        layout.addWidget(self._profile_group())
        layout.addWidget(self._identity_group())
        layout.addWidget(self._appearance_group())
        layout.addWidget(self.preferences)
        layout.addStretch(1)
        return page

    def _profile_group(self) -> QGroupBox:
        group = QGroupBox("Profile")
        form = QFormLayout(group)
        form.addRow("Display name", self.display_name_edit)
        form.addRow("Profile picture", self.profile_controls)
        return group

    def _identity_group(self) -> QGroupBox:
        group = QGroupBox("Capsize account")
        layout = QVBoxLayout(group)
        self.status = QLabel("Checking linked account…")
        self.status.setObjectName("mutedText")
        self.status.setWordWrap(True)
        self.status.setMinimumHeight(24)
        layout.addWidget(self.status)
        form = QFormLayout()
        form.addRow("UwUchat password", self.current_password)
        layout.addLayout(form)
        layout.addLayout(self._identity_actions())
        return group

    def _identity_actions(self) -> QHBoxLayout:
        self.link = IconButton("plus", "Link Capsize account")
        self.unlink = IconButton("log-out", "Unlink account")
        self.unlock = IconButton("key-round", "Unlock chat history")
        self.link.clicked.connect(self._link)
        self.unlink.clicked.connect(self._unlink)
        self.unlock.clicked.connect(self._unlock)
        self.link.setEnabled(False)
        self.unlink.setVisible(False)
        self.unlock.setVisible(False)
        row = QHBoxLayout()
        row.addWidget(self.link)
        row.addWidget(self.unlink)
        row.addWidget(self.unlock)
        self.recovery = IconButton("settings", "Recovery key settings")
        self.recovery.clicked.connect(self.recovery_requested)
        row.addWidget(self.recovery)
        row.addStretch(1)
        return row

    def _appearance_group(self) -> QGroupBox:
        group = QGroupBox("Appearance")
        form = QFormLayout(group)
        form.addRow("Theme", self.theme)
        return group

    def display_name_value(self) -> str:
        return self.display_name_edit.text().strip()

    def response_settings_value(self) -> dict[str, object]:
        return self.preferences.response_settings()

    def request_status(self) -> None:
        self.action_requested.emit("identity_status", {})

    def _link(self) -> None:
        self._password_action("capsize_link")

    def _unlink(self) -> None:
        self._password_action("capsize_unlink")

    def _unlock(self) -> None:
        self._password_action("capsize_unlock")

    def _password_action(self, action: str) -> None:
        password = self.current_password.text()
        self.current_password.clear()
        if password:
            self.action_requested.emit(action, {"password": password})

    def handle_result(self, action: str, result: Any) -> None:
        if action in {"identity_status", "capsize_link", "capsize_unlink"}:
            self._show_identity(result)
        elif action.startswith("social_"):
            self.social.handle_result(action, result)

    def _show_identity(self, value: dict[str, Any]) -> None:
        linked = bool(value.get("linked"))
        unlocked = bool(value.get("dek_unlocked"))
        self.status.setText(self._identity_text(linked, unlocked))
        self.link.setVisible(not linked)
        self.unlink.setVisible(linked)
        self.unlock.setVisible(linked and not unlocked)
        self.link.setEnabled(not linked)
        self.unlink.setEnabled(linked)
        self.unlock.setEnabled(linked and not unlocked)

    def _identity_text(self, linked: bool, unlocked: bool) -> str:
        if not linked:
            return "No Capsize account is linked."
        if unlocked:
            return "Capsize account linked; chat is unlocked."
        return "Capsize account linked; chat history is locked."

    def handle_error(self, message: str) -> None:
        self.status.setText(message)

    def closeEvent(self, event) -> None:
        self.current_password.clear()
        self.social.close()
        event.accept()


__all__ = ["AccountSettingsDialog"]
