"""Product call-sites under the offline master gate (PKG S3).

One real call-site per product flag family proves no network
attempt while ``AIRUNNER_OFFLINE_MODE=1``, even when the surface's
own opt-in is set: embeddings stay local (F-2), the newspaper
summarizer falls back without an OpenRouter post (F-3), DIALOGUE
routing overrides the cloud opt-out (F-3), and Discord gateways
never start (F-7).
"""

from __future__ import annotations

import asyncio
import importlib
from types import SimpleNamespace

import pytest


@pytest.fixture()
def gate_env(monkeypatch: pytest.MonkeyPatch):
    """Start each test with the gate and opt-ins unset."""
    for name in (
        "AIRUNNER_OFFLINE_MODE",
        "AIRUNNER_EMBEDDING_PROVIDER",
    ):
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


def test_embeddings_forced_local_when_gate_on(gate_env) -> None:
    """Gate on beats an explicit openrouter embedding choice."""
    module = importlib.reload(
        importlib.import_module(
            "projects.uwuchat.server.embedding_provider"
        )
    )
    gate_env.setenv("AIRUNNER_OFFLINE_MODE", "1")
    gate_env.setenv("AIRUNNER_EMBEDDING_PROVIDER", "openrouter")
    assert module.embedding_backend() == "local"
    assert isinstance(
        module.get_embedding_provider(),
        module.LocalE5EmbeddingProvider,
    )


def test_summarizer_falls_back_when_gate_on(gate_env) -> None:
    """Gate on: summarizer answers locally, never posts (F-3)."""
    gate_env.setenv("OPENROUTER_API_KEY", "test-key")
    module = importlib.import_module(
        "projects.uwuchat.server.newspaper.summarizer"
    )
    summarizer = module.ArticleSummarizer(model="vendor/model")
    calls: list[str] = []

    async def _record(prompt: str) -> str:
        calls.append(prompt)
        return "cloud summary"

    gate_env.setattr(summarizer, "_call_openrouter", _record)
    gate_env.setenv("AIRUNNER_OFFLINE_MODE", "1")
    text = "A local story with enough words to summarise here."
    result = asyncio.run(summarizer.summarize_text(text))
    assert result == text
    assert calls == []


def test_dialogue_cloud_optout_overridden_when_gate_on(
    gate_env,
) -> None:
    """Gate on routes DIALOGUE local despite openrouter opt-out."""
    module = importlib.import_module(
        "projects.uwuchat.server.dialogue_routing"
    )
    gate_env.setattr(module, "CHAT_PROVIDER", "openrouter")
    gate_env.setenv("AIRUNNER_OFFLINE_MODE", "1")
    llm_settings = SimpleNamespace(
        use_openrouter=True,
        use_ollama=False,
        use_local_llm=False,
        ollama_model="",
        ollama_base_url="",
    )
    changed = module.resolve_dialogue_llm_settings(
        llm_settings, None
    )
    assert changed
    assert llm_settings.use_ollama
    assert not llm_settings.use_openrouter


def test_dialogue_cloud_optout_holds_when_gate_off(
    gate_env,
) -> None:
    """Gate unset: the openrouter opt-out keeps cloud routing."""
    module = importlib.import_module(
        "projects.uwuchat.server.dialogue_routing"
    )
    gate_env.setattr(module, "CHAT_PROVIDER", "openrouter")
    llm_settings = SimpleNamespace(
        use_openrouter=True,
        use_ollama=False,
        use_local_llm=False,
        ollama_model="",
        ollama_base_url="",
    )
    changed = module.resolve_dialogue_llm_settings(
        llm_settings, None
    )
    assert not changed
    assert llm_settings.use_openrouter


def test_discord_gateways_not_started_when_gate_on(
    gate_env,
) -> None:
    """Gate on: no gateway starts and no DB rows are read (F-7)."""
    module = importlib.import_module(
        "projects.uwuchat.server.discord_gateway.lifecycle"
    )

    def _boom() -> list[int]:
        raise AssertionError("gateway rows read while offline")

    gate_env.setattr(module, "_enabled_server_ids", _boom)
    gate_env.setenv("AIRUNNER_OFFLINE_MODE", "1")
    assert module.start_discord_gateways() == []
