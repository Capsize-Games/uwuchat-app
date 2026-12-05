"""Native character chooser for the signed-in UwUchat account."""

from typing import Any

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QVBoxLayout, QWidget,
)

from .icon_button import IconButton


class CharacterView(QWidget):
    """Display owned characters and request one for chat."""

    character_selected = Signal(dict)
    refresh_requested = Signal()
    sign_out_requested = Signal()
    generate_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._idle_status = "Select a character to open chat."
        self.title = QLabel("Choose a character")
        self.title.setObjectName("sectionTitle")
        self.status = QLabel(self._idle_status)
        self.status.setObjectName("mutedText")
        self.status.setWordWrap(True)
        self.list = QListWidget()
        self.list.setObjectName("characterList")
        self.list.setSpacing(6)
        self.list.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        self.list.itemClicked.connect(self._select_item)
        self.list.itemActivated.connect(self._activate_item)
        self.list.currentItemChanged.connect(self._selection_changed)
        self.generate_button = IconButton(
            "plus", "Generate character", primary=True)
        self.generate_button.clicked.connect(self.generate_requested)
        self.refresh_button = IconButton("rotate-cw", "Refresh characters")
        self.refresh_button.clicked.connect(self.refresh_requested)
        self.sign_out_button = IconButton("log-out", "Sign out")
        self.sign_out_button.clicked.connect(self.sign_out_requested)
        self._build()

    def _build(self) -> None:
        actions = QHBoxLayout()
        actions.addWidget(self.generate_button)
        actions.addStretch(1)
        actions.addWidget(self.refresh_button)
        actions.addWidget(self.sign_out_button)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 18, 4, 8)
        layout.setSpacing(8)
        layout.addWidget(self.title)
        layout.addWidget(self.status)
        layout.addSpacing(8)
        layout.addWidget(self.list, 1)
        layout.addSpacing(8)
        layout.addLayout(actions)

    def show_characters(self, characters: list[dict[str, Any]]) -> None:
        self.list.clear()
        for character in characters:
            self._append_character(character)
        self._idle_status = self._character_count(len(characters))
        self.status.setText(self._idle_status)

    def _append_character(self, character: dict[str, Any]) -> None:
        name = str(character.get("name") or character.get("botname") or "UwU")
        botname = str(character.get("botname") or "")
        item = QListWidgetItem(name)
        item.setData(Qt.ItemDataRole.UserRole, character)
        item.setSizeHint(QSize(0, 72))
        self.list.addItem(item)
        self.list.setItemWidget(item, self._character_card(name, botname))

    def _character_card(self, name: str, botname: str) -> QFrame:
        card = QFrame()
        card.setObjectName("characterCard")
        card.setProperty("selected", False)
        card.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        row = QHBoxLayout(card)
        row.setContentsMargins(12, 8, 12, 8)
        row.setSpacing(12)
        avatar = QLabel(name[:1].upper())
        avatar.setObjectName("characterAvatar")
        avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        avatar.setFixedSize(40, 40)
        row.addWidget(avatar)
        row.addLayout(self._character_labels(name, botname), 1)
        return card

    def _character_labels(self, name: str, botname: str) -> QVBoxLayout:
        labels = QVBoxLayout()
        labels.setSpacing(2)
        title = QLabel(name)
        title.setObjectName("characterName")
        title.setTextFormat(Qt.TextFormat.PlainText)
        labels.addWidget(title)
        if botname and botname.casefold() != name.casefold():
            alias = QLabel(botname)
            alias.setObjectName("mutedText")
            alias.setTextFormat(Qt.TextFormat.PlainText)
            labels.addWidget(alias)
        return labels

    def _activate_item(self, item: QListWidgetItem, column: int) -> None:
        self._select_item(item)

    def _select_item(self, item: QListWidgetItem) -> None:
        self._update_card_selection(item)
        value = item.data(Qt.ItemDataRole.UserRole)
        if isinstance(value, dict):
            self.character_selected.emit(value)

    def _selection_changed(
        self,
        selected: QListWidgetItem | None,
        _previous: QListWidgetItem | None,
    ) -> None:
        self._update_card_selection(selected)

    def _update_card_selection(
        self, selected: QListWidgetItem | None
    ) -> None:
        selected_row = self.list.row(selected) if selected else -1
        for index in range(self.list.count()):
            item = self.list.item(index)
            card = self.list.itemWidget(item)
            if card:
                card.setProperty("selected", index == selected_row)
                card.style().unpolish(card)
                card.style().polish(card)

    def _character_count(self, count: int) -> str:
        if count == 0:
            return "No characters found. Generate one to continue."
        noun = "character" if count == 1 else "characters"
        return f"{count} {noun}"

    def set_busy(self, busy: bool) -> None:
        self.generate_button.setEnabled(not busy)
        self.refresh_button.setEnabled(not busy)
        self.sign_out_button.setEnabled(not busy)
        self.list.setEnabled(not busy)
        message = "Loading characters…" if busy else self._idle_status
        self.status.setText(message)

    def show_generating(self) -> None:
        self.set_busy(True)
        self.status.setText("Creating character…")

    def show_error(self, message: str) -> None:
        self.set_busy(False)
        self.status.setText(message)


__all__ = ["CharacterView"]
