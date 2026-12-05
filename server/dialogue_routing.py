"""Per-conversation DIALOGUE provider/model routing (Decision B).

Chat and code models are independently configurable. The chat model is
the ``CHAT_DAEMON_URL`` / ``CHAT_DAEMON_MODEL`` below (env-overridable);
the code model is the separate ``HEADLESSCODE_OLLAMA_URL`` the
headlesscode sidecar uses for code-mode sessions. The two may point at
the same daemon (e.g. Qwen3-14B serving both chat and code) — the GPU
switch (``gpu_inference_mode.apply_code_mode``) no-ops when the two
daemons are the same container.

DIALOGUE (the main UwUChat chat) always uses the local chat daemon —
independent of code mode. When the pipeline is ALREADY routed to ollama
via the framework env override (``AIRUNNER_LLM_PROVIDER=ollama`` +
``AIRUNNER_OLLAMA_BASE_URL`` — the LAN/staging deployment style), this
hook is a no-op: the env-driven ``PIPELINE_CONFIG`` is authoritative and
already points at the chat daemon, so per-conversation overrides would
only fight it (and the container-name URL it would substitute is
unreachable from a remote staging host).

The framework's ``ModelRouter`` applies DIALOGUE's rule to
``llm_settings`` once per request at ``handle_request`` → ``load()`` —
but the rule itself comes from the static ``PIPELINE_CONFIG`` dict
(``ai_pipeline.py``), which is process-lifetime. This module is the
per-conversation hook: the framework (via a guarded project import, the
same pattern as ``tool_execution_stage``) asks it to mutate
``llm_settings`` in place for the conversation currently being generated
for.

Scope note (from the plan): this is a single-operator local dev
environment; "is code mode on" means "is code mode on for the ONE
conversation currently being generated for". Concurrent conversations
with different code-mode states are a known limitation, not solved here.

Cutover note (P3 wave 3, 2026-11-29): behind
``UWUCHAT_ENGINE_BASE_URL`` (default OFF) this hook points
``llm_settings`` at the engine provider instead of the local
chat daemon. The framework's ``ChatModelFactory`` then builds
an engine-dialogue model that POSTs to the engine's
``POST /api/v1/llm/dialogue`` (see ``engine_client/dialogue``
for the typed client over the same endpoint). Unset (or empty)
keeps the legacy daemon routing byte-identical.
"""

from __future__ import annotations

import logging
import os
from typing import Any

logger = logging.getLogger(__name__)

# The local chat daemon as seen from inside the server container —
# reached by container name over the daemon's compose network (see
# deploy/local/daemons/chat-daemon/docker-compose.yml and
# docker-compose.code-harness-local.yml). The daemon's ollama-compat
# layer ignores the requested model name and serves whatever GGUF is
# loaded, so the model string is cosmetic.
#
# Override both to point chat at a different local daemon (e.g. the
# Qwen3-14B coder daemon: UWUCHAT_CHAT_DAEMON_URL=http://code-daemon-daemon-1:11434
# UWUCHAT_CHAT_DAEMON_MODEL=qwen3-14b). "Same daemon for chat and code"
# is exactly the case where the GPU switch must not swap.
CHAT_DAEMON_URL = os.getenv(
    "UWUCHAT_CHAT_DAEMON_URL", "http://lan-daemon-daemon-1:11434"
)
CHAT_DAEMON_MODEL = os.getenv(
    "UWUCHAT_CHAT_DAEMON_MODEL", "qwen3.5-9b:latest"
)

# Set UWUCHAT_CHAT_PROVIDER=openrouter to keep DIALOGUE on the static cloud
# default (OpenRouter) instead of routing it to the local GPU chat daemon.
# Useful when the daemon image/container is unavailable or you simply want
# cloud chat (the uwuchat.com production mode). Default (unset or anything
# else) keeps the local-daemon behaviour.
CHAT_PROVIDER = os.getenv("UWUCHAT_CHAT_PROVIDER", "local").strip().lower()


def resolve_dialogue_llm_settings(
    llm_settings: Any,
    conversation_id: int | None,
    llm_request: Any = None,
) -> bool:
    """Mutate *llm_settings* (and optionally *llm_request*) in place,
    returning True when anything changed.

    Chat and code are independent: the chat model never depends on the
    conversation's code-mode state. When the pipeline is already routed
    to ollama (env-driven ``AIRUNNER_LLM_PROVIDER=ollama`` — the
    LAN/staging deployment), nothing to do. Otherwise the static cloud
    default is pointed at the local chat daemon — the local-dev default
    where chat runs on a local GGUF daemon.

    Code mode itself only swaps the *prompt* (``code_mode_active_for_owner``)
    and the headlesscode session backend (``HEADLESSCODE_OLLAMA_URL``) —
    it does not move DIALOGUE between providers. The GPU switch
    (``gpu_inference_mode``) arbitrates the two daemons when the chat and
    code models are different containers, and no-ops when they are the
    same daemon.

    *llm_request*, when provided, is left untouched: thinking stays
    enabled on the local chat daemon.  (A pre-Aug-19 daemon mishandled
    ``think=true`` and returned the "empty reply" fallback string, which
    is why thinking was briefly force-disabled here; the daemon's
    ollama-compat layer has since gained correct ``think`` handling plus
    a thinking-channel filter on the streaming routes, so Qwen3-style
    reasoning arrives as typed ``message_type='thinking'`` chunks and is
    rendered as the separate thinking bubble — never as visible reply
    text.  Re-enabling thinking restores that intended separation.)

    A request-scoped OpenRouter override (the account's picked chat
    model, explicit or saved) wins over the local default: such
    requests are left alone.
    """
    if _has_openrouter_override(llm_request):
        return False
    if _engine_enabled():
        return _apply_engine(llm_settings)
    return _apply_chat_daemon(llm_settings)


def _engine_enabled() -> bool:
    """Return True when UWUCHAT_ENGINE_BASE_URL is configured.

    Delegates to the typed engine client so the flag and this
    hook can never disagree about which env var enables the
    engine path.
    """
    from projects.uwuchat.server.engine_client.dialogue import (
        engine_dialogue_enabled,
    )

    return engine_dialogue_enabled()


def _apply_engine(llm_settings: Any) -> bool:
    """Point *llm_settings* at the engine dialogue provider.

    Clears every other provider flag and sets ``use_engine``
    plus the base URL (and bearer key, when configured) from
    the environment, so ``ChatModelFactory`` builds the
    engine-dialogue model instead of a local/cloud model.
    Returns True when the settings changed. An enabled but
    invalid URL is left for the factory to reject loudly at
    model build time — never silently re-routed to the
    legacy daemon.
    """
    from projects.uwuchat.server.engine_client.dialogue import (
        ENGINE_API_KEY_ENV,
        ENGINE_BASE_URL_ENV,
    )

    base_url = str(os.getenv(ENGINE_BASE_URL_ENV, "")).strip()
    api_key = str(os.getenv(ENGINE_API_KEY_ENV, "")).strip()
    changed = False
    for flag in (
        "use_local_llm",
        "use_openrouter",
        "use_ollama",
        "use_openai",
        "use_deepinfra",
        "use_muse",
    ):
        if getattr(llm_settings, flag, False):
            setattr(llm_settings, flag, False)
            changed = True
    if not getattr(llm_settings, "use_engine", False):
        llm_settings.use_engine = True
        changed = True
    if getattr(llm_settings, "engine_base_url", "") != base_url:
        llm_settings.engine_base_url = base_url
        changed = True
    if getattr(llm_settings, "engine_api_key", "") != api_key:
        llm_settings.engine_api_key = api_key
        changed = True
    if changed:
        logger.info("DIALOGUE routed to engine (%s)", base_url)
    return changed


def _has_openrouter_override(llm_request: Any) -> bool:
    """Return True when the request pins the OpenRouter service."""
    if llm_request is None:
        return False
    service = getattr(llm_request, "model_service", None)
    return (
        isinstance(service, str)
        and service.strip().lower() == "openrouter"
    )


def _apply_chat_daemon(llm_settings: Any) -> bool:
    """Point *llm_settings* at the local chat daemon (ollama provider).

    Returns True when the settings changed from their prior state. When
    the pipeline is already ollama-routed (env-driven
    ``AIRUNNER_LLM_PROVIDER=ollama`` — the LAN/staging deployment style),
    this is a no-op: that routing is authoritative and already points at
    the configured chat daemon via ``AIRUNNER_OLLAMA_BASE_URL``.
    """
    from airunner_engine.conf.env_flags import is_offline_mode

    if CHAT_PROVIDER == "openrouter" and not is_offline_mode():
        # Explicit opt-out: keep DIALOGUE on the static cloud default
        # (OpenRouter) — do not redirect to a local chat daemon. The
        # offline master gate overrides the opt-out (F-3): prompts
        # route to the local daemon instead of leaving the box.
        return False
    if getattr(llm_settings, "use_ollama", False):
        # Already local (LAN/staging env-driven routing) — keep it.
        return False
    changed = False
    if getattr(llm_settings, "use_openrouter", False):
        llm_settings.use_openrouter = False
        changed = True
    if not getattr(llm_settings, "use_ollama", False):
        llm_settings.use_ollama = True
        changed = True
    if getattr(llm_settings, "use_local_llm", False):
        llm_settings.use_local_llm = False
        changed = True
    if getattr(llm_settings, "ollama_model", "") != CHAT_DAEMON_MODEL:
        llm_settings.ollama_model = CHAT_DAEMON_MODEL
        changed = True
    if getattr(llm_settings, "ollama_base_url", "") != CHAT_DAEMON_URL:
        llm_settings.ollama_base_url = CHAT_DAEMON_URL
        changed = True
    if changed:
        logger.info(
            "DIALOGUE routed to local chat daemon (%s, %s)",
            CHAT_DAEMON_URL, CHAT_DAEMON_MODEL,
        )
    return changed


__all__ = [
    "CHAT_DAEMON_MODEL",
    "CHAT_DAEMON_URL",
    "resolve_dialogue_llm_settings",
]
