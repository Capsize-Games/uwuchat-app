"""RPC handler for UwUchat's random companion identity generator.

Split out of the engine's ``rpc_character_handlers.py`` (plan phase 2,
issue #255) — this endpoint's prompt content names UwUchat by design,
so it belongs in the product. Registered via
``ExtensionConfig.rpc_modules()``.
"""

from __future__ import annotations

import logging
from typing import Any

from airunner_engine.api.routes.character_utils import parse_llm_json
from airunner_engine.api.routes.events import (
    _rpc_error_response,
    _rpc_register,
)
from airunner_engine.api.ws_tenant import resolve_ws_tenant

from projects.uwuchat.server.uwu_identity_prompt import (
    build_uwu_identity_prompt,
)

logger = logging.getLogger(__name__)


def _char_auth(kw: dict) -> int | None:
    """Resolve and return the account_id from the WS context.

    Returns None when the socket is unauthenticated — callers must
    reject the request with a 401-equivalent response.
    """
    ws = kw.get("ws")
    if ws is None:
        return None
    _tenant, account_id = resolve_ws_tenant(ws)
    return account_id


def _get_registry(kw: dict) -> Any:
    ws = kw.get("ws")
    app_state = getattr(getattr(ws, "app", None), "state", None)
    return getattr(app_state, "runtime_registry", None) if app_state else None


def _record_identity_usage(result: Any) -> None:
    """Fire-and-forget PipelineTokenUsage for identity generation."""
    from airunner_engine.llm.active_call_chain import (
        get_active_call_chain,
    )
    from airunner_engine.llm.pipeline_loader import pipeline_config
    from airunner_engine.llm.token_usage import record_usage

    cfg = pipeline_config("CHARACTER_CREATION")
    record_usage(
        pipeline_key="CHARACTER_CREATION",
        model_id=cfg.get("model", ""),
        input_tokens=result.prompt_tokens,
        output_tokens=result.completion_tokens,
        call_chain_id=get_active_call_chain(),
    )


@_rpc_register("POST", "/api/v1/llm/generate-uwu-identity")
async def _rpc_generate_uwu_identity(
    body: dict, **kw: Any
) -> dict[str, Any]:
    """Generate name/personality/backstory for a random UwU companion."""
    account_id = _char_auth(kw)
    if account_id is None:
        return {"status": 401, "body": {"error": "Authentication required"}}
    registry = _get_registry(kw)
    if registry is None:
        return {"status": 503, "body": {"error": "LLM runtime unavailable"}}
    from airunner_engine.api.routes.llm_runtime import (
        invoke_llm_runtime,
        resolve_llm_client,
    )
    from airunner_engine.runtimes.contracts import (
        ChatMessage as RuntimeChatMessage,
        MessageRole,
    )

    try:
        client = resolve_llm_client(registry)
        system_content, user_content = build_uwu_identity_prompt(
            body.get("gender", "Female"),
            body.get("personality_type", ""),
            body.get("species_data"),
            body.get("location"),
            body.get("age"),
        )
        messages = [
            RuntimeChatMessage(
                role=MessageRole.SYSTEM, content=system_content
            ),
            RuntimeChatMessage(
                role=MessageRole.USER, content=user_content
            ),
        ]
        result = await invoke_llm_runtime(
            client, messages, None, None, 0.9, 500, stateless=True
        )
        _record_identity_usage(result)
        return {"status": 200, "body": parse_llm_json(result.content)}
    except (ValueError, Exception) as exc:
        return _rpc_error_response(
            exc,
            logger=logger,
            context="generate-uwu-identity error",
        )
