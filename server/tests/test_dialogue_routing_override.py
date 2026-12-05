"""Request overrides win over the local chat-daemon default."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

from projects.uwuchat.server import dialogue_routing as mod


def _llm_settings() -> SimpleNamespace:
    """Return a fake openrouter-routed llm_settings object."""
    return SimpleNamespace(
        use_openrouter=True,
        use_ollama=False,
        use_local_llm=False,
        model="meta/muse-spark-1.3-contributor",
        ollama_model="",
        ollama_base_url="",
    )


def _local_provider():
    return patch.object(mod, "CHAT_PROVIDER", "local")


def test_openrouter_override_skips_daemon_redirect() -> None:
    """A picked chat model keeps its request on OpenRouter."""
    settings = _llm_settings()
    request = SimpleNamespace(model_service="openrouter")
    with _local_provider():
        changed = mod.resolve_dialogue_llm_settings(
            settings, 42, request
        )
    assert changed is False
    assert settings.use_openrouter is True
    assert settings.use_ollama is False


def test_request_without_override_still_routes_local() -> None:
    """Requests without a service pin keep the local default."""
    settings = _llm_settings()
    with _local_provider():
        changed = mod.resolve_dialogue_llm_settings(
            settings, 42, SimpleNamespace(model_service=None)
        )
    assert changed is True
    assert settings.use_ollama is True
    assert settings.use_openrouter is False
