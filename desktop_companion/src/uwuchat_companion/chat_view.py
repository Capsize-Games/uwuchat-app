"""Native chat controls around the packaged Markdown conversation renderer."""

from typing import Any

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from .clipboard_bridge import ClipboardBridge
from .composer_bridge import MAX_MESSAGE_CHARS, ComposerBridge
from .image_bridge import ImageBridge
from .message_actions_bridge import MessageActionsBridge
from .transcript_view import TranscriptView


class ChatView(QWidget):
    """Render server history in the existing UwU Markdown pipeline."""

    send_requested = Signal(str)
    back_requested = Signal()
    account_requested = Signal()
    mood_changed = Signal(str)
    model_requested = Signal(str)
    model_refresh_requested = Signal()
    delete_requested = Signal(int, int)
    cancel_requested = Signal()
    response_settings_requested = Signal(str)
    composer_height_changed = Signal(int)

    def __init__(self) -> None:
        super().__init__()
        self.character_name = "UwU"
        self._user_name = "You"
        self._messages: list[dict[str, Any]] = []
        self._pending_message: str | None = None
        self.mood = QLabel("")
        self._clipboard = ClipboardBridge(self)
        self._message_actions = MessageActionsBridge(self)
        self._busy = False
        self._composer = ComposerBridge(self)
        self._images = ImageBridge(self)
        self.transcript = TranscriptView(
            self._clipboard, self._composer, image_bridge=self._images,
            message_actions_bridge=self._message_actions,
        )
        self._composer.send_requested.connect(self._send)
        self._composer.model_requested.connect(self._request_model)
        self._composer.models_refresh_requested.connect(
            self.model_refresh_requested.emit
        )
        self._composer.cancel_requested.connect(self.cancel_requested.emit)
        self._composer.response_settings_requested.connect(
            self.response_settings_requested.emit
        )
        self._composer.composer_height_changed.connect(
            self.composer_height_changed.emit
        )
        self._message_actions.delete_requested.connect(
            self.delete_requested.emit
        )
        self.selected_model: str | None = None
        self._build()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.transcript, 1)

    def set_character(self, name: str) -> None:
        self.character_name = name
        self._messages.clear()
        self._pending_message = None
        self.transcript.clear_composer()
        self.transcript.set_thinking(False)
        self.transcript.set_send_error("")
        self.transcript.set_messages([], name, self._user_name)

    def set_user_name(self, name: str) -> None:
        self._user_name = name or "You"
        self.transcript.set_messages(
            self._messages, self.character_name, self._user_name)

    def set_profile_picture(self, data_url: str) -> None:
        self.transcript.set_profile_picture(data_url)

    def set_response_settings(self, values: dict[str, Any]) -> None:
        self.transcript.set_response_settings(values)

    def set_composer_height(self, height: int) -> None:
        self.transcript.set_composer_height(height)

    def set_thinking(self, thinking: bool) -> None:
        self.transcript.set_thinking(thinking)

    def set_history(self, result: dict[str, Any]) -> None:
        server = list(result.get("messages", []))
        if self._pending_message and _server_has(server,
                                                self._pending_message):
            self._pending_message = None
        self._messages = server
        if self._pending_message:
            self._messages.append(
                {"role": "user", "content": self._pending_message})
        self.transcript.set_thinking(False)
        self.transcript.set_messages(
            self._messages, self.character_name, self._user_name)
        self._set_mood(result.get("current_mood"))

    def accept_send(self, history: dict[str, Any]) -> None:
        self.transcript.clear_composer()
        self._pending_message = None
        self.transcript.set_send_error("")
        self.set_history(history)

    def set_models_loading(self, loading: bool) -> None:
        self.transcript.set_models_loading(loading)

    def set_models_saving(self, saving: bool) -> None:
        self.transcript.set_models_saving(saving)

    def set_model_error(self, message: str) -> None:
        self.transcript.set_model_error(message)

    def set_model_data(self, result: dict[str, Any]) -> None:
        if "selected" in result:
            value = result.get("selected")
            self.selected_model = str(value) if value else None
        self.transcript.set_model_data(result)

    def _request_model(self, model_id: str) -> None:
        self.set_models_saving(True)
        self.model_requested.emit(model_id)

    def _set_mood(self, mood: Any) -> None:
        if isinstance(mood, dict) and mood.get("mood"):
            text = str(mood.get("emoji", "")) + " " + str(mood["mood"])
        else:
            text = ""
        self.mood.setText(text.strip())
        self.mood_changed.emit(self.mood.text())

    def _send(self, text: str) -> None:
        if not text or self._busy:
            return
        if len(text) > MAX_MESSAGE_CHARS:
            self.show_error("Messages are limited to 2,000 characters.")
            return
        self.transcript.set_send_error("")
        self._show_pending_message(text)
        self.transcript.clear_composer()
        self.transcript.set_thinking(True)
        self.send_requested.emit(text)

    def _show_pending_message(self, text: str) -> None:
        if self._pending_message and self._messages:
            self._messages.pop()
        self._pending_message = text
        self._messages.append({"role": "user", "content": text})
        self.transcript.set_messages(
            self._messages, self.character_name, self._user_name)

    def set_busy(self, busy: bool, cancel_available: bool = False) -> None:
        self._busy = busy
        self.transcript.set_composer_busy(busy, cancel_available)

    @property
    def is_busy(self) -> bool:
        return self._busy

    def set_thinking_status(self, text: str) -> None:
        self.transcript.set_thinking_status(text)

    def set_streaming_text(self, text: str) -> None:
        self.transcript.set_streaming_text(text)

    def set_theme(self, colors: dict[str, str]) -> None:
        self.transcript.set_theme(colors)

    def show_error(self, message: str) -> None:
        self.transcript.set_thinking(False)
        self.transcript.set_send_error(message)

    def clear_chat(self) -> None:
        self._messages.clear()
        self._pending_message = None
        self.transcript.clear_composer()
        self.transcript.set_thinking(False)
        self.transcript.set_send_error("")
        self.transcript.set_messages([], "UwU", self._user_name)
        self.character_name = "UwU"
        self.selected_model = None
        self.transcript.set_model_data({
            "models": [], "selected": None, "default": None,
        })
        self.mood.clear()


def _server_has(server: list[dict[str, Any]], pending: str) -> bool:
    """Return True when the server thread already holds *pending*."""
    for message in reversed(server):
        if not isinstance(message, dict):
            continue
        if message.get("role") != "user":
            continue
        return str(message.get("content", "")) == pending
    return False


__all__ = ["ChatView"]
