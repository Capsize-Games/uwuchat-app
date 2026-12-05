"""Unit tests for engine-delegated DIALOGUE routing (P3 wave 3).

Behind ``UWUCHAT_ENGINE_BASE_URL`` (default OFF) the resolver
points llm_settings at the engine provider; unset keeps the
legacy chat-daemon routing byte-identical. The web-fork
ChatModelFactory engine builder is exercised end to end here
too: settings mutated by the resolver must produce the
delegating model.
"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

import pytest

from projects.uwuchat.server import dialogue_routing as mod

ENGINE_URL = "http://engine:9000"


def _settings(**overrides) -> SimpleNamespace:
    """Return a fake llm_settings object with cloud defaults."""
    defaults = {
        "use_local_llm": False,
        "use_openrouter": True,
        "use_ollama": False,
        "use_openai": False,
        "use_deepinfra": False,
        "use_muse": False,
        "use_engine": False,
        "engine_base_url": "",
        "engine_api_key": "",
        "model": "meta/muse-spark-1.3-contributor",
        "ollama_model": "",
        "ollama_base_url": "http://localhost:11434",
    }
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def _env(monkeypatch, url: str | None, key: str | None = None) -> None:
    """Pin the engine env vars (unset when *url* is None)."""
    if url is None:
        monkeypatch.delenv("UWUCHAT_ENGINE_BASE_URL", raising=False)
    else:
        monkeypatch.setenv("UWUCHAT_ENGINE_BASE_URL", url)
    if key is None:
        monkeypatch.delenv("UWUCHAT_ENGINE_API_KEY", raising=False)
    else:
        monkeypatch.setenv("UWUCHAT_ENGINE_API_KEY", key)


def test_engine_enabled_routes_to_engine(monkeypatch) -> None:
    """Configured engine URL routes DIALOGUE to the engine."""
    _env(monkeypatch, ENGINE_URL, "secret")
    settings = _settings()
    changed = mod.resolve_dialogue_llm_settings(settings, 7)
    assert changed is True
    assert settings.use_engine is True
    assert settings.engine_base_url == ENGINE_URL
    assert settings.engine_api_key == "secret"
    assert settings.use_openrouter is False
    assert settings.use_ollama is False
    assert settings.use_local_llm is False
    assert settings.use_openai is False


def test_engine_idempotent_when_already_routed(monkeypatch) -> None:
    """Already engine-pointed settings are left alone."""
    _env(monkeypatch, ENGINE_URL)
    settings = _settings(
        use_engine=True, engine_base_url=ENGINE_URL,
        use_openrouter=False,
    )
    changed = mod.resolve_dialogue_llm_settings(settings, 7)
    assert changed is False
    assert settings.use_ollama is False


def test_engine_off_keeps_legacy_daemon(monkeypatch) -> None:
    """Unset engine URL keeps the legacy daemon routing."""
    _env(monkeypatch, None)
    settings = _settings()
    with patch.object(mod, "CHAT_PROVIDER", "local"):
        changed = mod.resolve_dialogue_llm_settings(settings, 7)
    assert changed is True
    assert getattr(settings, "use_engine", False) is False
    assert settings.use_ollama is True
    assert settings.ollama_base_url == mod.CHAT_DAEMON_URL


def test_engine_blank_keeps_legacy_daemon(monkeypatch) -> None:
    """Empty or whitespace engine URL counts as off."""
    for blank in ("", "   "):
        _env(monkeypatch, blank)
        settings = _settings()
        with patch.object(mod, "CHAT_PROVIDER", "local"):
            changed = mod.resolve_dialogue_llm_settings(
                settings, 7
            )
        assert changed is True
        assert getattr(settings, "use_engine", False) is False


def test_openrouter_override_wins_over_engine(monkeypatch) -> None:
    """A request-scoped OpenRouter pin is never re-routed."""
    _env(monkeypatch, ENGINE_URL)
    settings = _settings()
    request = SimpleNamespace(model_service="openrouter")
    changed = mod.resolve_dialogue_llm_settings(
        settings, 7, request
    )
    assert changed is False
    assert settings.use_engine is False
    assert settings.use_openrouter is True


def test_engine_trims_url(monkeypatch) -> None:
    """Surrounding whitespace on the URL is trimmed."""
    _env(monkeypatch, f"  {ENGINE_URL}/  ")
    settings = _settings()
    changed = mod.resolve_dialogue_llm_settings(settings, 7)
    assert changed is True
    assert settings.engine_base_url == f"{ENGINE_URL}/"


def test_engine_url_stored_verbatim_invalid_scheme(
    monkeypatch,
) -> None:
    """Invalid URLs are stored; the factory rejects them."""
    _env(monkeypatch, "ftp://engine:9000")
    settings = _settings()
    changed = mod.resolve_dialogue_llm_settings(settings, 7)
    assert changed is True
    assert settings.engine_base_url == "ftp://engine:9000"


def test_factory_builds_engine_model_from_routed_settings(
    monkeypatch,
) -> None:
    """Resolver output feeds the factory's engine builder."""
    _env(monkeypatch, ENGINE_URL, "secret")
    settings = _real_settings()
    assert (
        mod.resolve_dialogue_llm_settings(settings, 7) is True
    )
    from airunner_engine.llm.adapters.chat_model_factory import (
        ChatModelFactory,
    )

    model = ChatModelFactory.create_from_settings(settings)
    assert type(model).__name__ == "EngineDialogueModel"
    assert model.engine_base_url == ENGINE_URL
    assert model.engine_api_key == "secret"
    assert model._llm_type == "engine-dialogue"


def _real_settings():
    """Return a real LLMSettings with defaults.

    Inline import: the fork's settings module pulls an env
    chain the SimpleNamespace fakes do not need.
    """
    from airunner_engine.llm.llm_settings import LLMSettings

    return LLMSettings()


def test_factory_rejects_invalid_engine_url(monkeypatch) -> None:
    """A stored invalid URL fails at model build time."""
    _env(monkeypatch, "ftp://engine:9000")
    settings = _real_settings()
    assert (
        mod.resolve_dialogue_llm_settings(settings, 7) is True
    )
    from airunner_engine.llm.adapters.chat_model_factory import (
        ChatModelFactory,
    )

    with pytest.raises(ValueError):
        ChatModelFactory.create_from_settings(settings)
