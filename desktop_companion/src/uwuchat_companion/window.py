"""Native QtWidgets application window for UwUchat."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtWidgets import QMainWindow, QStackedWidget

from .api_service import configure
from .api_worker import ApiWorker
from .bubble import CompanionBubble
from .character_view import CharacterView
from .chat_view import ChatView
from .companion_settings import (
    composer_height,
    display_name,
    response_settings,
    save_selected_character,
    save_composer_height,
    stay_on_top,
)
from .escape_filter import EscapeFilter
from .login_view import LoginView
from .recovery_dialog import RecoveryDialog
from .theme import transcript_colors
from .unlock_view import UnlockView
from .window_chrome import make_tray, setup_window
from .window_identity import CompanionIdentityActions
from .window_lifecycle import CompanionWindowLifecycle
from .window_results import apply_error, apply_result
from .profile_picture import profile_picture_data_url
from .remembered_password import (
    forget_remembered_credentials,
    keyring_available,
    remembered_credentials,
    save_remembered_credentials,
)


class CompanionWindow(CompanionIdentityActions, CompanionWindowLifecycle, QMainWindow):
    """Native companion views using the existing UwUchat API harness."""

    def __init__(self, origin: str, api_origin: str, base_path: Path,
                 issuer: str | None = None, theme_name: str = "UwU") -> None:
        super().__init__()
        self._oidc_enabled = bool(issuer)
        self._initialize_state(base_path, theme_name, api_origin)
        configure(api_origin, base_path, issuer)
        self._build_window()
        self.login_view.set_capsize_enabled(self._oidc_enabled)
        self.topmost_action.setChecked(stay_on_top(base_path))
        self.chat_view.set_profile_picture(profile_picture_data_url(base_path))
        self.chat_view.set_response_settings(response_settings(base_path))
        self._start_shell()

    def _initialize_state(
        self, base_path: Path, theme_name: str, api_origin: str
    ) -> None:
        self._base_path = base_path
        self._api_origin = api_origin
        self._theme_name = theme_name
        self._quit_requested = False
        self._workers: set[ApiWorker] = set()
        self._recovery_dialog: RecoveryDialog | None = None
        self._account_dialog: Any = None
        self._character: dict[str, Any] | None = None
        self._conversation_id: int | None = None
        self._model_load_pending = False
        self._close_when_idle = False
        self._send_worker: ApiWorker | None = None
        self._auto_unlock_attempted = False
        self._pending_remembered_credentials: dict[
            str, tuple[str, str, bool]
        ] = {}

    def _start_shell(self) -> None:
        self._tray = make_tray(self)
        self._bubble = CompanionBubble()
        self._bubble.activated.connect(self.show_chat)
        self._escape = EscapeFilter(self)
        self.installEventFilter(self._escape)
        self.login_view.set_busy(True)
        self.login_view.status.setText("Checking sign-in…")
        self._start("characters", {})

    def _build_window(self) -> None:
        self.pages = QStackedWidget()
        self.login_view = LoginView()
        self.unlock_view = UnlockView()
        self.character_view = CharacterView()
        self.chat_view = ChatView()
        self.chat_view.set_composer_height(composer_height(self._base_path))
        self.chat_view.set_theme(transcript_colors(self._theme_name))
        self.chat_view.set_user_name(display_name(self._base_path))
        saved = remembered_credentials(self._base_path, self._api_origin)
        keyring_ready = keyring_available()
        self.login_view.set_remember_password_state(
            keyring_ready, saved is not None,
            saved.get("identifier", "") if saved else "",
        )
        self.unlock_view.set_remember_password_state(
            keyring_ready, saved is not None
        )
        self._connect_views()
        for view in (self.login_view, self.unlock_view,
                     self.character_view, self.chat_view):
            self.pages.addWidget(view)
        self.pages.setCurrentWidget(self.login_view)
        setup_window(self)

    def _connect_views(self) -> None:
        self.login_view.login_requested.connect(self._login)
        self.login_view.recovery_requested.connect(lambda: self._open_recovery("recover"))
        self.login_view.capsize_requested.connect(self._capsize_login)
        self.unlock_view.unlock_requested.connect(self._capsize_unlock)
        self.unlock_view.back_requested.connect(self._show_login)
        self.character_view.refresh_requested.connect(self._refresh_characters)
        self.character_view.generate_requested.connect(
            self._generate_character
        )
        self.character_view.character_selected.connect(self._open_character)
        self.character_view.sign_out_requested.connect(self._sign_out)
        self.chat_view.back_requested.connect(self._show_characters)
        self.chat_view.account_requested.connect(
            self._open_account_settings)
        self.chat_view.send_requested.connect(self._send_message)
        self.chat_view.model_requested.connect(self._select_model)
        self.chat_view.model_refresh_requested.connect(self._load_models)
        self.chat_view.mood_changed.connect(self._set_header_mood)
        self.chat_view.cancel_requested.connect(self._cancel_message)
        self.chat_view.delete_requested.connect(self._delete_message)
        self.chat_view.response_settings_requested.connect(
            self._save_response_settings
        )
        self.chat_view.composer_height_changed.connect(
            self._save_composer_height
        )

    def _set_header_mood(self, mood: str) -> None:
        self.header_mood.setText(mood)

    def _start(self, action: str, values: dict[str, Any]) -> ApiWorker:
        worker = ApiWorker(action, values)
        self._workers.add(worker)
        worker.succeeded.connect(self._on_result)
        worker.failed.connect(self._on_error)
        worker.progress.connect(self.chat_view.set_thinking_status)
        worker.stream.connect(self.chat_view.set_streaming_text)
        worker.finished.connect(lambda current=worker: self._worker_finished(current))
        if action == "send_message":
            self._send_worker = worker
        worker.start()
        return worker

    def _login(self, identifier: str, password: str, remember: bool) -> None:
        self.login_view.set_busy(True)
        self._pending_remembered_credentials["login"] = (
            identifier, password, remember
        )
        self._start("login", {"identifier": identifier, "password": password})

    def _save_composer_height(self, height: int) -> None:
        save_composer_height(self._base_path, height)
        self.chat_view.set_composer_height(height)

    def _refresh_characters(self) -> None:
        self.character_view.set_busy(True)
        self._start("characters", {})

    def _generate_character(self) -> None:
        self.character_view.show_generating()
        self._start("create_random", {})

    def _on_result(self, action: str, result: Any) -> None:
        self._remember_credentials_after_success(action)
        apply_result(self, action, result)

    def _remember_credentials_after_success(self, action: str) -> None:
        pending = self._pending_remembered_credentials.pop(action, None)
        if pending is None:
            return
        identifier, password, remember = pending
        if not remember:
            forget_remembered_credentials(self._base_path, self._api_origin)
            self.login_view.set_remember_password_state(keyring_available(), False)
            self.unlock_view.set_remember_password_state(keyring_available(), False)
            return
        if not identifier:
            saved = remembered_credentials(self._base_path, self._api_origin)
            identifier = saved.get("identifier", "") if saved else ""
        saved_ok = save_remembered_credentials(
            self._base_path, self._api_origin, identifier, password
        )
        if saved_ok:
            self.login_view.set_remember_password_state(True, True, identifier)
            self.unlock_view.set_remember_password_state(True, True)

    def _try_remembered_unlock(self) -> None:
        if self._auto_unlock_attempted:
            return
        self._auto_unlock_attempted = True
        saved = remembered_credentials(self._base_path, self._api_origin)
        if not saved:
            return
        self.unlock_view.set_busy(True)
        self._start("capsize_unlock", {"password": saved["password"]})

    def _open_character(self, character: dict[str, Any]) -> None:
        chatbot_id = character.get("id", character.get("chatbot_id"))
        if not chatbot_id:
            self.character_view.status.setText("Character ID is unavailable.")
            return
        self._character = character
        save_selected_character(self._base_path, chatbot_id)
        name = str(character.get("botname") or character.get("name") or "UwU")
        self.chat_view.set_character(name)
        self.header_character.setText(name)
        self.character_view.set_busy(True)
        self.chat_view.set_busy(True)
        self.pages.setCurrentWidget(self.chat_view)
        self._start("open_character", {"chatbot_id": chatbot_id})

    def _show_thread(self, result: dict[str, Any]) -> None:
        self._conversation_id = result.get("session", {}).get("conversation_id")
        self.chat_view.set_history(result.get("history", {}))
        self.chat_view.set_busy(False)
        self.character_view.set_busy(False)
        self.pages.setCurrentWidget(self.chat_view)

    def _send_message(self, text: str) -> None:
        if not self._character:
            return
        chatbot_id = self._character.get("id", self._character.get("chatbot_id"))
        self.chat_view.set_busy(True, cancel_available=True)
        self._start("send_message", {
            "chatbot_id": chatbot_id, "text": text,
            "conversation_id": self._conversation_id,
            "model": self.chat_view.selected_model,
            **response_settings(self._base_path),
        })

    def _cancel_message(self) -> None:
        worker = self._send_worker
        if worker is not None and worker.isRunning():
            worker.cancel()

    def _delete_message(
        self, conversation_row_id: int, visible_index: int
    ) -> None:
        if not self._character or self.chat_view.is_busy:
            return
        from PySide6.QtWidgets import QMessageBox

        answer = QMessageBox.question(
            self, "Delete messages",
            "Delete this message and all messages after it?",
            QMessageBox.StandardButton.Delete | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if answer != QMessageBox.StandardButton.Delete:
            return
        chatbot_id = self._character.get("id", self._character.get("chatbot_id"))
        self.chat_view.set_busy(True)
        self._start("delete_message", {
            "chatbot_id": chatbot_id,
            "conversation_row_id": conversation_row_id,
            "visible_index": visible_index,
        })

    def _save_response_settings(self, effort: str) -> None:
        from .companion_settings import save_response_settings

        value = {
            "thinking_enabled": effort != "off",
            "reasoning_effort": effort,
        }
        save_response_settings(self._base_path, value)
        self.chat_view.set_response_settings(value)

    def _load_models(self) -> None:
        if self._model_load_pending:
            return
        self._model_load_pending = True
        self.chat_view.set_models_loading(True)
        self._start("load_models", {})

    def _select_model(self, model_id: str) -> None:
        self.chat_view.set_models_saving(True)
        self._start("select_model", {"model": model_id})

    def _on_error(self, action: str, message: str) -> None:
        self._pending_remembered_credentials.pop(action, None)
        apply_error(self, action, message)

    def _refresh_history(self) -> None:
        if self._character:
            chatbot_id = self._character.get("id", self._character.get("chatbot_id"))
            self.chat_view.set_busy(True)
            self._start("reload_thread", {"chatbot_id": chatbot_id})

    def _show_characters(self) -> None:
        self.header_character.setText("UwUchat")
        self.pages.setCurrentWidget(self.character_view)

    def _sign_out(self) -> None:
        forget_remembered_credentials(self._base_path, self._api_origin)
        self.login_view.set_remember_password_state(keyring_available(), False)
        self.unlock_view.set_remember_password_state(keyring_available(), False)
        self.character_view.set_busy(True)
        self._start("sign_out", {})
        self._start("capsize_signout", {})
        self._character = None
        self._conversation_id = None

    def _open_recovery(self, mode: str) -> None:
        dialog = RecoveryDialog(mode, self)
        dialog.action_requested.connect(self._start)
        dialog.recovery_completed.connect(self._show_login)
        self._recovery_dialog = dialog
        if mode == "manage":
            dialog.request_status()
        dialog.exec()
        dialog.key_edit.clear()
        self._recovery_dialog = None

    def _show_login(self) -> None:
        self.pages.setCurrentWidget(self.login_view)
        self.login_view.status.setText("Sign in with your new password.")

    def _capsize_login(self) -> None:
        self.login_view.set_busy(True)
        self._start("capsize_signin", {})

    def _capsize_unlock(self, password: str, remember: bool) -> None:
        self.unlock_view.set_busy(True)
        self._pending_remembered_credentials["capsize_unlock"] = (
            "", password, remember
        )
        self._start("capsize_unlock", {"password": password})

__all__ = ["CompanionWindow"]
