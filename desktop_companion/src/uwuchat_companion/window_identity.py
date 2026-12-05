"""Native SSO unlock, account settings, and character selection actions."""

from typing import Any

from PySide6.QtWidgets import QApplication

from .account_dialog import AccountSettingsDialog
from .companion_settings import (
    display_name,
    response_settings,
    save_display_name,
    save_response_settings,
    save_theme,
    selected_character,
)
from .profile_picture import profile_picture_data_url
from .theme import apply_theme, transcript_colors


class CompanionIdentityActions:
    """Handle identity-aware views without changing shared chat storage."""

    def _show_roster(self, result: Any) -> None:
        self.login_view.set_busy(False)
        if isinstance(result, dict) and result.get("locked"):
            self._show_unlock()
            self._try_remembered_unlock()
            return
        characters = result.get("characters", result) if isinstance(result, dict) else result
        self.character_view.show_characters(characters)
        self.characters_button.setEnabled(True)
        self.header_character.setText("UwUchat")
        self.pages.setCurrentWidget(self.character_view)
        self._open_default_character(characters)

    def _show_unlock(self) -> None:
        self.login_view.set_busy(False)
        self.unlock_view.set_busy(False)
        self.pages.setCurrentWidget(self.unlock_view)

    def _open_default_character(self, characters: list[dict[str, Any]]) -> None:
        desired = selected_character(self._base_path)
        target = next((item for item in characters
                       if str(item.get("id", item.get("chatbot_id"))) == desired), None)
        if target is None:
            target = next((item for item in characters
                           if str(item.get("botname", "")).casefold() == "uwu"), None)
        if target:
            self._open_character(target)

    def _capsize_login(self) -> None:
        self.login_view.set_busy(True)
        self._start("capsize_signin", {})

    def _capsize_unlock(self, password: str) -> None:
        self.unlock_view.set_busy(True)
        self._start("capsize_unlock", {"password": password})

    def _open_account_settings(self) -> None:
        dialog = AccountSettingsDialog(
            self._theme_name, self,
            display_name=display_name(self._base_path),
            base_path=self._base_path,
            response_settings=response_settings(self._base_path),
            profile_picture=profile_picture_data_url(self._base_path),
        )
        dialog.action_requested.connect(self._start)
        dialog.theme_changed.connect(self._set_theme)
        dialog.profile_picture_changed.connect(
            self.chat_view.set_profile_picture
        )
        dialog.recovery_requested.connect(lambda: self._open_recovery("manage"))
        self._account_dialog = dialog
        dialog.request_status()
        dialog.exec()
        dialog.current_password.clear()
        self._apply_display_name(dialog.display_name_value())
        self._save_companion_preferences(dialog)
        self._account_dialog = None

    def _save_companion_preferences(self, dialog) -> None:
        try:
            save_response_settings(
                self._base_path, dialog.response_settings_value()
            )
        except ValueError:
            return
        self.chat_view.set_response_settings(
            dialog.response_settings_value()
        )

    def _apply_display_name(self, name: str) -> None:
        """Persist a valid display name and show it on user bubbles."""
        try:
            save_display_name(self._base_path, name)
        except ValueError:
            return
        self.chat_view.set_user_name(name)

    def _set_theme(self, name: str) -> None:
        self._theme_name = name
        save_theme(self._base_path, name)
        apply_theme(QApplication.instance(), name)
        self.chat_view.set_theme(transcript_colors(name))

    def _handle_account_result(self, action: str, result: Any) -> None:
        if action in {"capsize_link", "capsize_unlink"}:
            self._account_dialog.handle_result(action, result)
            self._start("identity_status", {})
        else:
            self._account_dialog.handle_result(action, result)


__all__ = ["CompanionIdentityActions"]
