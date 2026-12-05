"""Local Node LLM backend resolution and registration.

The node runs no inference and ships no key. A backend
exists only when the user configures one in the process
environment (v1 surface, documented in the package README):

- ``UWUCHAT_LOCAL_NODE_LLM_BASE_URL`` — a user-run
  OpenAI-compatible ``/v1`` endpoint (Ollama, llama-server)
  used exactly as typed, loopback or LAN.
- ``UWUCHAT_LOCAL_NODE_OPENROUTER_API_KEY`` — the user's
  own OpenRouter key (their key, their dime).
- ``UWUCHAT_LOCAL_NODE_OLLAMA_BASE_URL`` — a user-run
  Ollama-protocol endpoint (the framework's existing local
  surface, via ``LLMSettings.ollama_base_url``).

Registration swaps the booted app's LLM runtime client for
a :class:`DirectLLMClient`, which reuses the framework's
``LLMSettings``/``ChatModelFactory`` provider selection and
the persisted ``LLMGeneratorSettings`` key/base row as
fallbacks. With nothing configured the app keeps its
existing client and the typed ``LLM runtime unavailable``
surfaces from Wave 14. Keys are never logged and never
copied anywhere; they live only in the process env the
user supplied (or the existing encrypted settings column).
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from projects.uwuchat.local_node.model_settings import (
    DEFAULT_OLLAMA_BASE_URL,
    PROVIDER_OLLAMA,
    PROVIDER_OPENROUTER,
    ModelSettings,
)

LLM_BASE_URL_ENV = "UWUCHAT_LOCAL_NODE_LLM_BASE_URL"
LLM_MODEL_ENV = "UWUCHAT_LOCAL_NODE_LLM_MODEL"
LLM_API_KEY_ENV = "UWUCHAT_LOCAL_NODE_LLM_API_KEY"
OPENROUTER_KEY_ENV = "UWUCHAT_LOCAL_NODE_OPENROUTER_API_KEY"
OPENROUTER_MODEL_ENV = "UWUCHAT_LOCAL_NODE_OPENROUTER_MODEL"
OPENROUTER_BASE_URL_ENV = "UWUCHAT_LOCAL_NODE_OPENROUTER_BASE_URL"
OLLAMA_BASE_URL_ENV = "UWUCHAT_LOCAL_NODE_OLLAMA_BASE_URL"
OLLAMA_MODEL_ENV = "UWUCHAT_LOCAL_NODE_OLLAMA_MODEL"

_DEFAULT_LOCAL_MODEL = "llama3.2"
_DEFAULT_OPENROUTER_MODEL = "meta/muse-spark-1.3-contributor"


@dataclass(frozen=True)
class NodeLLMBackend:
    """One resolved user-configured node LLM backend."""

    provider: str
    model: str
    base_url: str = ""
    api_key: str = ""


def _env(environ: Mapping[str, str], name: str) -> str:
    """Return one stripped env value, or empty when unset."""
    return str(environ.get(name) or "").strip()


def _backend_from_settings(
    settings: ModelSettings,
) -> NodeLLMBackend | None:
    """Return the backend for one saved UI model choice."""
    if settings.provider == PROVIDER_OLLAMA:
        return NodeLLMBackend(
            provider="ollama",
            model=settings.model or _DEFAULT_LOCAL_MODEL,
            base_url=settings.base_url or DEFAULT_OLLAMA_BASE_URL,
            api_key=settings.api_key)
    if settings.provider != PROVIDER_OPENROUTER:
        return None
    if not settings.api_key.strip():  # online choice needs a key
        return None
    return NodeLLMBackend(
        provider="openrouter",
        model=settings.model or _DEFAULT_OPENROUTER_MODEL,
        base_url=settings.base_url, api_key=settings.api_key)


def _from_base_url(env: Mapping[str, str]) -> NodeLLMBackend | None:
    """Return the env OpenAI-shaped choice, if set."""
    base_url = _env(env, LLM_BASE_URL_ENV)
    if not base_url:
        return None
    return NodeLLMBackend(
        provider="openai",
        model=_env(env, LLM_MODEL_ENV) or _DEFAULT_LOCAL_MODEL,
        base_url=base_url,
        api_key=_env(env, LLM_API_KEY_ENV))


def _from_openrouter(env: Mapping[str, str]) -> NodeLLMBackend | None:
    """Return the env OpenRouter choice, if set."""
    key = _env(env, OPENROUTER_KEY_ENV)
    if not key:
        return None
    return NodeLLMBackend(
        provider="openrouter",
        model=_env(env, OPENROUTER_MODEL_ENV)
        or _env(env, "AIRUNNER_LLM_OPENROUTER_MODEL")
        or _DEFAULT_OPENROUTER_MODEL,
        base_url=_env(env, OPENROUTER_BASE_URL_ENV), api_key=key)


def _from_ollama(env: Mapping[str, str]) -> NodeLLMBackend | None:
    """Return the env Ollama choice, if set."""
    url = _env(env, OLLAMA_BASE_URL_ENV)
    if not url:
        return None
    return NodeLLMBackend(
        provider="ollama",
        model=_env(env, OLLAMA_MODEL_ENV)
        or _env(env, LLM_MODEL_ENV) or _DEFAULT_LOCAL_MODEL,
        base_url=url)


def resolve_llm_backend(
    environ: Mapping[str, str] | None = None,
    settings: ModelSettings | None = None,
) -> NodeLLMBackend | None:
    """Resolve from *environ*; saved *settings* are fallback."""
    env = os.environ if environ is None else environ
    picked = (
        _from_base_url(env)
        or _from_openrouter(env)
        or _from_ollama(env)
    )
    if picked is not None:
        return picked
    if settings is not None:
        return _backend_from_settings(settings)
    return None


def env_managed(
    environ: Mapping[str, str] | None = None,
) -> bool:
    """Return whether env values choose the chat model."""
    return resolve_llm_backend(environ) is not None


def _record(app: Any, backend: NodeLLMBackend) -> NodeLLMBackend:
    """Record the key-free backend summary on *app*."""
    app.state.local_node_llm = {
        "provider": backend.provider,
        "model": backend.model,
        "base_url": backend.base_url}
    return backend


def _wire(app: Any, backend: NodeLLMBackend) -> NodeLLMBackend | None:
    """Register *backend* on *app* when a registry exists."""
    if getattr(app.state, "runtime_registry", None) is None:
        return None
    from projects.uwuchat.local_node.llm_client_ops import (
        register_client,
    )

    register_client(app, backend)
    return _record(app, backend)


def apply_model_settings(
    app: Any,
    settings: ModelSettings,
    environ: Mapping[str, str] | None = None,
) -> NodeLLMBackend | None:
    """Start using one saved model choice on *app* now."""
    backend = resolve_llm_backend(environ, settings)
    if backend is None:
        from projects.uwuchat.local_node.llm_client_ops import (
            clear_client,
        )

        clear_client(app)
        return None
    return _wire(app, backend)


def register_node_llm(
    app: Any,
    environ: Mapping[str, str] | None = None,
    data_dir: Path | str | None = None,
) -> NodeLLMBackend | None:
    """Wire the configured backend into *app*, if any."""
    settings = None
    if data_dir is not None:
        from projects.uwuchat.local_node.model_settings import (
            load_settings,
        )

        settings = load_settings(data_dir)
    backend = resolve_llm_backend(environ, settings)
    if backend is None:
        return None
    return _wire(app, backend)


__all__ = [
    "LLM_API_KEY_ENV",
    "LLM_BASE_URL_ENV",
    "LLM_MODEL_ENV",
    "OLLAMA_BASE_URL_ENV",
    "OLLAMA_MODEL_ENV",
    "OPENROUTER_BASE_URL_ENV",
    "OPENROUTER_KEY_ENV",
    "OPENROUTER_MODEL_ENV",
    "NodeLLMBackend",
    "apply_model_settings",
    "env_managed",
    "register_node_llm",
    "resolve_llm_backend",
]
