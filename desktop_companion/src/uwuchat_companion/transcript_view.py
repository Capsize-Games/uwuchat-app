"""Packaged, offline renderer for formatted chat messages."""

from __future__ import annotations

import json

from PySide6.QtCore import QFileSystemWatcher, Qt, QTimer, QUrl
from PySide6.QtGui import QColor
from PySide6.QtWebEngineCore import (
    QWebEngineProfile,
    QWebEngineScript,
    QWebEngineSettings,
)
from PySide6.QtWebEngineWidgets import QWebEngineView

from .resources import package_dir
from .transcript_page import LocalTranscriptPage
from .transcript_requests import LocalOnlyRequests


class TranscriptView(QWebEngineView):
    """Show ReactMarkdown output without giving it network or file access."""

    def __init__(self, clipboard_bridge, composer_bridge, parent=None,
                 image_bridge=None, message_actions_bridge=None) -> None:
        super().__init__(parent)
        self._payload: dict = {
            "messages": [], "bot_name": "UwU", "user_name": "You",
            "composer_busy": False, "thinking": False,
            "cancel_available": False,
            "thinking_status": "", "thinking_statuses": [],
            "streaming_text": "",
            "profile_picture": "",
            "reasoning_effort": "medium",
            "send_error": "", "models": [], "selected_model": None,
            "default_model": None, "models_loading": False,
            "models_saving": False, "model_error": "",
            "composer_height": 112,
        }
        self._colors: dict[str, str] = {}
        self._asset_root = package_dir("transcript").resolve()
        self._asset_signature = self._transcript_signature()
        self._asset_watcher = QFileSystemWatcher(self)
        self._asset_watcher.addPath(str(self._asset_root.parent))
        self._asset_watcher.directoryChanged.connect(self._schedule_asset_reload)
        self._asset_reload_timer = QTimer(self)
        self._asset_reload_timer.setSingleShot(True)
        self._asset_reload_timer.setInterval(350)
        self._asset_reload_timer.timeout.connect(self._reload_if_assets_changed)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self._interceptor = LocalOnlyRequests(self._asset_root)
        # Parentless on purpose: a parented profile is deleted before
        # its page ("Release of profile requested but WebEnginePage
        # still not deleted"), and a later Chromium task can SIGTRAP.
        # Held here, the profile outlives the page instead.
        profile = QWebEngineProfile()
        self._profile = profile
        profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.NoCache)
        profile.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.NoPersistentCookies)
        profile.setUrlRequestInterceptor(self._interceptor)
        self.setPage(LocalTranscriptPage(profile, self._asset_root, self))
        self.page().setBackgroundColor(QColor("transparent"))
        settings = self.settings()
        self._disable_remote_content(settings)
        self._disable_browser_controls(settings)
        self.page().setWebChannel(
            self._channel(clipboard_bridge, composer_bridge, image_bridge,
                          message_actions_bridge),
            QWebEngineScript.ScriptWorldId.MainWorld,
        )
        self.loadFinished.connect(self._loaded)
        self.setUrl(QUrl.fromLocalFile(str(self._asset_root / "index.html")))

    def _disable_remote_content(self, settings) -> None:
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, False)
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanAccessClipboard, False)
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalStorageEnabled, False)

    def _disable_browser_controls(self, settings) -> None:
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanOpenWindows, False)
        settings.setAttribute(QWebEngineSettings.WebAttribute.FullScreenSupportEnabled, False)
        settings.setAttribute(QWebEngineSettings.WebAttribute.PluginsEnabled, False)
        settings.setAttribute(QWebEngineSettings.WebAttribute.DnsPrefetchEnabled, False)
        settings.setAttribute(QWebEngineSettings.WebAttribute.ScrollAnimatorEnabled, True)

    def _channel(self, clipboard_bridge, composer_bridge, image_bridge,
                 message_actions_bridge):
        from PySide6.QtWebChannel import QWebChannel

        channel = QWebChannel(self.page())
        channel.registerObject("clipboard", clipboard_bridge)
        channel.registerObject("nativeComposer", composer_bridge)
        if image_bridge is not None:
            channel.registerObject("nativeImages", image_bridge)
        if message_actions_bridge is not None:
            channel.registerObject("nativeMessages", message_actions_bridge)
        self._channel_ref = channel
        return channel

    def _loaded(self, ok: bool) -> None:
        if ok:
            self._apply_theme()
            self.render_transcript()

    def _transcript_signature(self) -> tuple[tuple[str, int, int], ...]:
        try:
            files = sorted(path for path in self._asset_root.rglob("*")
                           if path.is_file())
            return tuple(
                (str(path.relative_to(self._asset_root)),
                 path.stat().st_mtime_ns, path.stat().st_size)
                for path in files
            )
        except OSError:
            return ()

    def _schedule_asset_reload(self, _path: str) -> None:
        self._asset_reload_timer.start()

    def _reload_if_assets_changed(self) -> None:
        signature = self._transcript_signature()
        if signature and signature != self._asset_signature:
            self._asset_signature = signature
            self.reload()

    def set_messages(self, messages: list[dict], bot_name: str, user_name: str = "You") -> None:
        self._payload.update({"messages": _safe_messages(messages),
                              "bot_name": bot_name, "user_name": user_name})
        self.render_transcript()

    def set_theme(self, colors: dict[str, str]) -> None:
        self._colors = {key: value for key, value in colors.items()
                        if key in _COLOR_KEYS and _valid_color(value)}
        self._apply_theme()

    def set_profile_picture(self, data_url: str) -> None:
        value = str(data_url)
        if not value.startswith("data:image/png;base64,"):
            value = ""
        self._payload["profile_picture"] = value[:1_500_000]
        self.render_transcript()

    def set_response_settings(self, values: dict) -> None:
        effort = str(values.get("reasoning_effort", "medium"))
        if values.get("thinking_enabled") is False:
            effort = "off"
        self._payload["reasoning_effort"] = (
            effort if effort in {"off", "low", "medium", "high"}
            else "medium"
        )
        self.render_transcript()

    def set_composer_height(self, height: int) -> None:
        self._payload["composer_height"] = min(420, max(72, int(height)))
        self.render_transcript()

    def set_composer_busy(
        self, busy: bool, cancel_available: bool = False
    ) -> None:
        self._payload["composer_busy"] = bool(busy)
        self._payload["cancel_available"] = bool(cancel_available)
        self.render_transcript()

    def set_thinking(self, thinking: bool) -> None:
        self._payload["thinking"] = bool(thinking)
        self._payload["thinking_status"] = ""
        self._payload["thinking_statuses"] = []
        self._payload["streaming_text"] = ""
        self.render_transcript()

    def set_thinking_status(self, text: str) -> None:
        label = str(text).strip()[:120]
        if label:
            self._payload["thinking_status"] = label
            labels = self._payload["thinking_statuses"]
            if label not in labels:
                labels.append(label)
            self._payload["thinking_statuses"] = labels[-4:]
        self.render_transcript()

    def set_streaming_text(self, text: str) -> None:
        visible = str(text)[:200_000]
        self._payload["streaming_text"] = visible
        if visible:
            self._payload["thinking_status"] = ""
            self._payload["thinking_statuses"] = []
        self.render_transcript()

    def set_send_error(self, message: str) -> None:
        self._payload["send_error"] = str(message)
        self.render_transcript()

    def set_models_loading(self, loading: bool) -> None:
        self._payload["models_loading"] = bool(loading)
        self._payload["model_error"] = ""
        self.render_transcript()

    def set_models_saving(self, saving: bool) -> None:
        self._payload["models_saving"] = bool(saving)
        self._payload["model_error"] = ""
        self.render_transcript()

    def set_model_error(self, message: str) -> None:
        self._payload["models_loading"] = False
        self._payload["models_saving"] = False
        self._payload["model_error"] = str(message)[:200]
        self.render_transcript()

    def set_model_data(self, result: dict) -> None:
        if "models" in result:
            self._payload["models"] = _safe_models(result["models"])
        if "selected" in result:
            self._payload["selected_model"] = _safe_model_id(
                result["selected"]
            )
        if "default" in result:
            self._payload["default_model"] = _safe_model_id(
                result["default"]
            )
        self._payload["models_loading"] = False
        self._payload["models_saving"] = False
        self._payload["model_error"] = ""
        self.render_transcript()

    def clear_composer(self) -> None:
        self.page().runJavaScript("window.clearNativeComposer && window.clearNativeComposer()")

    def _apply_theme(self) -> None:
        encoded = json.dumps(self._colors, ensure_ascii=True)
        script = "Object.entries(JSON.parse(" + json.dumps(encoded) + ")).forEach(([k,v]) => document.documentElement.style.setProperty('--message-' + k, v))"
        self.page().runJavaScript(script)

    def render_transcript(self) -> None:
        encoded = json.dumps(self._payload, ensure_ascii=True, separators=(",", ":"))
        script = "window.renderTranscript && window.renderTranscript(" + json.dumps(encoded) + ")"
        self.page().runJavaScript(script)


_COLOR_KEYS = {"text", "muted", "panel", "chrome", "primary", "input", "border"}


def _valid_color(value: object) -> bool:
    return isinstance(value, str) and value.startswith("#") and len(value) in {4, 7}


def _safe_messages(messages: list[dict]) -> list[dict]:
    safe = []
    for item in messages:
        if not isinstance(item, dict):
            continue
        entry = {key: str(item.get(key, "")) for key in
                 ("role", "content", "created_at")}
        row_id = item.get("conversation_row_id")
        if isinstance(row_id, int) and row_id > 0:
            entry["conversation_row_id"] = row_id
        entry.update(_safe_image_fields(item))
        safe.append(entry)
    return safe


def _safe_image_fields(item: dict) -> dict[str, str]:
    """Return allowlisted generated-image fields with length caps."""
    fields = {}
    for key, limit in (("generated_image_id", 128),
                       ("generated_image_prompt", 500),
                       ("generated_image_model", 200)):
        value = item.get(key)
        if isinstance(value, str) and value:
            fields[key] = value[:limit]
    data_url = item.get("image_data_url")
    if isinstance(data_url, str) and data_url.startswith(
        "data:image/png;base64,"
    ):
        fields["image_data_url"] = data_url[:21_000_000]
    return fields


def _safe_model_id(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    return value[:200]


def _safe_models(models: object) -> list[dict[str, str]]:
    if not isinstance(models, list):
        return []
    result = []
    for model in models:
        if not isinstance(model, dict):
            continue
        model_id = _safe_model_id(model.get("model_id"))
        if not model_id:
            continue
        display = model.get("display_name")
        result.append({
            "model_id": model_id,
            "display_name": str(display or model_id)[:200],
        })
    return result


__all__ = ["TranscriptView"]
