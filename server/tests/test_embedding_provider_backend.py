"""Embedding backend switch tests.

Local is the shipped default: unset (or any unrecognised) backend
must select the in-process e5 provider without touching the
network, and the OpenRouter singleton is reached only with an
explicit ``AIRUNNER_EMBEDDING_PROVIDER=openrouter``.  The local
model itself is stubbed — loading 1.3 GB of weights is not a unit
test.
"""

from __future__ import annotations

import importlib

import pytest


@pytest.fixture()
def provider_module(monkeypatch: pytest.MonkeyPatch):
    """Import the provider module with a clean backend env."""
    monkeypatch.delenv("AIRUNNER_EMBEDDING_PROVIDER", raising=False)
    module = importlib.import_module(
        "projects.uwuchat.server.embedding_provider"
    )
    return importlib.reload(module)


def test_default_backend_is_local(provider_module) -> None:
    """Unset backend keeps document text on-box (local e5)."""
    first = provider_module.get_embedding_provider()
    assert isinstance(
        first, provider_module.LocalE5EmbeddingProvider
    )
    assert provider_module.embedding_backend() == "local"
    assert provider_module.get_embedding_provider() is first


def test_unknown_backend_is_local(
    provider_module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A misspelled backend stays local, never silently cloud."""
    monkeypatch.setenv("AIRUNNER_EMBEDDING_PROVIDER", "e5")
    assert isinstance(
        provider_module.get_embedding_provider(),
        provider_module.LocalE5EmbeddingProvider,
    )


def test_explicit_openrouter_backend_is_cloud(
    provider_module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Only the explicit openrouter choice selects the cloud."""
    monkeypatch.setenv("AIRUNNER_EMBEDDING_PROVIDER", "openrouter")
    first = provider_module.get_embedding_provider()
    assert isinstance(
        first, provider_module.OpenRouterEmbeddingProvider
    )
    assert provider_module.get_embedding_provider() is first


def test_local_backend_uses_stubbed_model(
    provider_module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Local backend embeds through the stubbed e5 model."""

    class StubModel:
        """Stand-in for HuggingFaceEmbeddings."""

        def embed_documents(self, texts):
            """Return one unit vector per text."""
            return [[float(len(t))] for t in texts]

        def embed_query(self, text):
            """Return a single unit vector."""
            return [float(len(text))]

    monkeypatch.setenv("AIRUNNER_EMBEDDING_PROVIDER", "local")
    monkeypatch.setattr(
        provider_module.LocalE5EmbeddingProvider,
        "_model",
        staticmethod(lambda: StubModel()),
    )
    provider = provider_module.get_embedding_provider()
    assert isinstance(
        provider, provider_module.LocalE5EmbeddingProvider
    )
    assert provider.embed_query("hi") == [2.0]
    assert provider.embed_documents(["a", "abc"]) == [
        [1.0],
        [3.0],
    ]
    assert provider.embed_documents([]) == []
    assert provider.embed_query("") == []
