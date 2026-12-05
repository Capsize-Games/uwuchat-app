"""Native owner controls for social connection metadata and credentials."""

from typing import Any

from PySide6.QtCore import Signal, Qt
from PySide6.QtWidgets import (
    QComboBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QSizePolicy, QStackedWidget,
    QVBoxLayout, QWidget,
)

from .icon_button import IconButton


class SocialConnectionsView(QWidget):
    """Request OAuth scopes and manage explicitly owned connections."""

    action_requested = Signal(str, dict)

    def __init__(self) -> None:
        super().__init__()
        self.status = QLabel()
        self.status.setObjectName("mutedText")
        self.status.setWordWrap(True)
        self.status.hide()
        self.connections = QListWidget()
        self.connections.setMinimumHeight(90)
        self.connections.setMaximumHeight(95)
        self.connection_state = QLabel("No connections loaded.")
        self.connection_state.setObjectName("mutedText")
        self.connection_state.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.connection_state.setMinimumHeight(90)
        self.connection_stack = QStackedWidget()
        self.connection_stack.setMaximumHeight(110)
        self.connection_stack.addWidget(self.connection_state)
        self.connection_stack.addWidget(self.connections)
        self._create_fields()
        self._build()

    def _create_fields(self) -> None:
        self.provider = QComboBox()
        self.provider.addItems(["Bluesky", "Discord"])
        self.label = QLineEdit()
        self.handle = QLineEdit()
        self.pds_host = QLineEdit("https://bsky.social")
        self.app_password = self._secret("Bluesky app password")
        self.guild_id = QLineEdit()
        self.channel_id = QLineEdit()
        self.bot_token = self._secret("Discord bot token")

    def _build(self) -> None:
        self.authorize = IconButton("users", "Authorize social access")
        self.authorize.clicked.connect(self._list)
        self.remove = IconButton("minus", "Remove selected connection")
        self.remove.clicked.connect(self._delete)
        self.remove.setEnabled(False)
        self.add = IconButton("plus", "Add connection", primary=True)
        self.add.clicked.connect(self._create)
        self.form_group = self._connection_group()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)
        layout.addWidget(self._consent_text())
        layout.addWidget(self.status)
        layout.addLayout(self._connection_actions())
        layout.addWidget(self._connections_group())
        layout.addWidget(self.form_group)
        self.provider.currentTextChanged.connect(self._provider_changed)
        self.connections.itemSelectionChanged.connect(self._selection_changed)
        self._provider_changed(self.provider.currentText())

    def _consent_text(self) -> QLabel:
        text = QLabel(
            "Viewing connections requests social:read. Adding or removing a "
            "connection also requests social:write."
        )
        text.setWordWrap(True)
        return text

    def _connection_actions(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self.authorize)
        return row

    def _connections_group(self) -> QGroupBox:
        group = QGroupBox("Connected accounts")
        group.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum
        )
        layout = QVBoxLayout(group)
        layout.addWidget(self.connection_stack, 1)
        actions = QHBoxLayout()
        actions.addStretch(1)
        actions.addWidget(self.remove)
        layout.addLayout(actions)
        return group

    def _connection_group(self) -> QGroupBox:
        group = QGroupBox("Add a connection")
        group.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum
        )
        self.form = QFormLayout(group)
        self._add_fields()
        add_row = QHBoxLayout()
        add_row.addStretch(1)
        add_row.addWidget(self.add)
        self.form.addRow(add_row)
        return group

    def _add_fields(self) -> None:
        for label, field in (
            ("Provider", self.provider), ("Label", self.label),
            ("Bluesky handle", self.handle), ("PDS host", self.pds_host),
            ("App password", self.app_password),
            ("Discord guild ID", self.guild_id),
            ("Test channel ID", self.channel_id),
            ("Bot token", self.bot_token),
        ):
            self.form.addRow(label, field)

    def _secret(self, label: str) -> QLineEdit:
        field = QLineEdit()
        field.setPlaceholderText(label)
        field.setEchoMode(QLineEdit.EchoMode.Password)
        return field

    def _list(self) -> None:
        self._set_status("Loading connections…")
        self.action_requested.emit("social_list", {})

    def _create(self) -> None:
        provider = (
            "bluesky" if self.provider.currentIndex() == 0 else "discord"
        )
        fields = self._connection_fields(provider)
        self.app_password.clear()
        self.bot_token.clear()
        self.action_requested.emit("social_create", {
            "provider": provider, "fields": fields,
        })

    def _connection_fields(self, provider: str) -> dict[str, str]:
        label = self.label.text().strip()
        if provider == "bluesky":
            return {"label": label, "handle": self.handle.text().strip(),
                    "pds_host": self.pds_host.text().strip(),
                    "app_password": self.app_password.text()}
        return {"label": label, "guild_id": self.guild_id.text().strip(),
                "test_channel_id": self.channel_id.text().strip(),
                "bot_token": self.bot_token.text()}

    def _delete(self) -> None:
        item = self.connections.currentItem()
        value = item.data(Qt.ItemDataRole.UserRole) if item else None
        if isinstance(value, dict):
            self.action_requested.emit("social_delete", {
                "provider": value.get("provider"), "id": value.get("id")
            })

    def _provider_changed(self, value: str) -> None:
        self._set_fields((self.handle, self.pds_host, self.app_password),
                         value == "Bluesky")
        self._set_fields((self.guild_id, self.channel_id, self.bot_token),
                         value == "Discord")

    def _set_fields(
        self, fields: tuple[QLineEdit, ...], visible: bool
    ) -> None:
        for field in fields:
            label = self.form.labelForField(field)
            if label:
                label.setVisible(visible)
            field.setVisible(visible)

    def _selection_changed(self) -> None:
        self.remove.setEnabled(self.connections.currentItem() is not None)

    def handle_result(self, action: str, result: Any) -> None:
        if action == "social_list":
            self._show_connections(result)
        elif action in {"social_create", "social_delete"}:
            self._list()
            self.status.setText("Connection updated.")

    def _show_connections(self, values: list[dict[str, Any]]) -> None:
        self.connections.clear()
        for value in values:
            self._append_connection(value)
        if values:
            self._set_status(f"{len(values)} social connections")
            self.connection_stack.setCurrentWidget(self.connections)
        else:
            self._set_status("")
            self.connection_state.setText(
                "No social connections are linked."
            )
            self.connection_stack.setCurrentWidget(self.connection_state)

    def _append_connection(self, value: dict[str, Any]) -> None:
        provider = str(value.get("provider", ""))
        label = str(value.get("label") or provider)
        hint = value.get("handle") or value.get("guild_id") or ""
        item = QListWidgetItem(f"{label} · {provider} {hint}".rstrip())
        item.setData(Qt.ItemDataRole.UserRole, value)
        self.connections.addItem(item)

    def handle_error(self, message: str) -> None:
        self._set_status(message)

    def _set_status(self, message: str) -> None:
        self.status.setText(message)
        self.status.setVisible(bool(message))

    def closeEvent(self, event) -> None:
        self.app_password.clear()
        self.bot_token.clear()
        event.accept()


__all__ = ["SocialConnectionsView"]
