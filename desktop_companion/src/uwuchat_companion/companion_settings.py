"""Small owner-only scalar preferences for the native window."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .private_files import write_private_text
from .profile import companion_directory


def selected_character(base_path: Path) -> str | None:
    """Load only the last selected character ID, never chat content."""
    value = _read_settings(base_path).get("selected_character_id")
    return str(value) if value is not None else None


def selected_theme(base_path: Path) -> str:
    """Load a theme name from scalar preferences only."""
    value = _read_settings(base_path).get("theme_name")
    return str(value) if value in {"UwU", "Light", "Mint", "Neon", "System"} else "UwU"


def save_selected_character(base_path: Path, character_id: Any) -> None:
    """Atomically save a selected character identifier as a scalar setting."""
    _save_setting(base_path, "selected_character_id", str(character_id))


def save_theme(base_path: Path, theme: str) -> None:
    """Atomically save a theme name without storing account data."""
    if theme not in {"UwU", "Light", "Mint", "Neon", "System"}:
        raise ValueError("Unsupported theme")
    _save_setting(base_path, "theme_name", theme)


def display_name(base_path: Path) -> str:
    """Load a local display name; the server stores no identity."""
    value = _read_settings(base_path).get("display_name")
    text = str(value).strip() if value is not None else ""
    if not text or len(text) > 40:
        return "You"
    return text


_RETIRED_IMAGE_KEYS = ("image_steps", "image_width", "image_height")


def response_settings(base_path: Path) -> dict[str, Any]:
    """Load the local reasoning-effort preference."""
    settings = _read_settings(base_path)
    effort = settings.get("reasoning_effort")
    if settings.get("thinking_enabled") is False:
        effort = "off"
    return {
        "thinking_enabled": effort != "off",
        "reasoning_effort": (
            effort if effort in {"off", "low", "medium", "high"}
            else "medium"
        ),
    }


def save_response_settings(
    base_path: Path, values: dict[str, Any]
) -> None:
    """Persist the selected reasoning effort."""
    effort = values.get("reasoning_effort", "medium")
    if values.get("thinking_enabled") is False:
        effort = "off"
    if effort not in {"off", "low", "medium", "high"}:
        raise ValueError("Unsupported reasoning effort")
    _save_settings(base_path, {
        "thinking_enabled": effort != "off",
        "reasoning_effort": effort,
    })


def stay_on_top(base_path: Path) -> bool:
    """Load the persisted stay-on-top preference."""
    return _read_settings(base_path).get("stay_on_top") is True


def save_stay_on_top(base_path: Path, enabled: bool) -> None:
    """Persist whether the companion should stay above other windows."""
    _save_setting(base_path, "stay_on_top", bool(enabled))


def composer_height(base_path: Path) -> int:
    """Load the persisted fixed desktop composer textarea height."""
    return _bounded_int(_read_settings(base_path).get("composer_height"), 112, 72, 420)


def save_composer_height(base_path: Path, height: Any) -> None:
    """Persist a bounded composer height selected with the resize handle."""
    _save_setting(base_path, "composer_height", _bounded_int(height, 112, 72, 420))


def save_display_name(base_path: Path, name: str) -> None:
    """Atomically save a local display name without account data."""
    text = name.strip()
    if not text or len(text) > 40:
        raise ValueError("Display name must be 1-40 characters")
    _save_setting(base_path, "display_name", text)


def _read_settings(base_path: Path) -> dict[str, Any]:
    path = companion_directory(base_path) / "settings.json"
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def _bounded_int(value: Any, default: int, low: int, high: int) -> int:
    try:
        return min(high, max(low, int(value)))
    except (TypeError, ValueError):
        return default


def _save_setting(base_path: Path, key: str, value: Any) -> None:
    _save_settings(base_path, {key: value})


def _save_settings(base_path: Path, values: dict[str, Any]) -> None:
    path = companion_directory(base_path) / "settings.json"
    settings = _read_settings(base_path)
    settings.update(values)
    for retired in _RETIRED_IMAGE_KEYS:
        settings.pop(retired, None)
    write_private_text(path, json.dumps(settings) + "\n")


__all__ = [
    "composer_height", "display_name",
    "response_settings", "save_display_name",
    "save_composer_height",
    "save_response_settings",
    "save_selected_character", "save_stay_on_top", "save_theme",
    "selected_character", "selected_theme", "stay_on_top",
]
