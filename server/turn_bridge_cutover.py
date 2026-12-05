"""Engine-backed per-turn bridge hook (P3 turn-bridge cutover).

The framework's ``collect_per_turn_context`` asks the active
project's optional ``turn_bridge_cutover`` module first (guarded
``_project_module`` pattern, same as ``dialogue_routing`` /
``code_mode_service``). ``UWUCHAT_ENGINE_BASE_URL`` empty (the
default) keeps the engine path off and this module returns
``None`` so the framework falls back to the fork ``bridge_part``
— byte-identical legacy. When set, this module retrieves via
the typed turn-bridge client and formats the result with the
fork's headers/gating; any empty result or failure returns
``None`` so the caller falls back instead of breaking the turn.

Best-effort accumulation feeds the engine store so retrieval
has history. State reads mirror the fork's concern/voice reads
(read-only); unsurfaced story events keep their fork-owned
mark-surfaced write — only their descriptions ride along here.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from projects.uwuchat.server.engine_client.turn_bridge import (
    try_engine_turn_accumulate,
    try_engine_turn_retrieve,
)

logger = logging.getLogger(__name__)

_RETRIEVE_LIMIT = 3
_TURN_CHAR_LIMIT = 200
_MIN_SCORE = 0.0


def _owner_user_message(owner: Any) -> Optional[str]:
    """Return the owner's latest user message (fork probe order)."""
    for attr in (
        "_current_prompt",
        "user_message",
        "_user_message",
        "current_user_message",
    ):
        msg = getattr(owner, attr, None)
        if msg:
            return str(msg)
    return None


def _owner_conversation_id(owner: Any) -> Optional[int]:
    """Return the owner's conversation id, if any (attr only)."""
    conv_id = getattr(owner, "_conversation_id", None)
    if conv_id is None:
        wm = getattr(owner, "_workflow_manager", None)
        conv_id = getattr(wm, "_conversation_id", None) if wm else None
    if conv_id is None:
        return None
    try:
        return int(conv_id)
    except (TypeError, ValueError):
        return None


def _owner_state(owner: Any) -> dict[str, Any]:
    """Return concern/voice/events/name/bot-flag from chatbot state."""
    chatbot = getattr(owner, "chatbot", None)
    state: dict[str, Any] = {
        "chatbot_id": getattr(chatbot, "id", None) if chatbot else None,
        "chatbot_name": getattr(chatbot, "name", "Assistant")
        if chatbot
        else "Assistant",
        "is_system_bot": bool(
            getattr(chatbot, "is_system_bot", False) if chatbot else False
        ),
        "concern": "",
        "voice": "",
        "events": [],
    }
    if chatbot is None:
        return state
    ws = getattr(chatbot, "world_state", None) or {}
    if isinstance(ws, dict):
        concern = ws.get("active_concern")
        if concern:
            state["concern"] = str(concern)
    samples = getattr(chatbot, "voice_samples", None) or []
    if isinstance(samples, list) and samples:
        latest = samples[-1]
        text = latest.get("text", "") if isinstance(latest, dict) else ""
        if text:
            state["voice"] = str(text)
    elif isinstance(samples, dict):
        text = samples.get("text", "")
        if text:
            state["voice"] = str(text)
    return state


def _format_block(
    results: list[dict[str, Any]],
    state: dict[str, Any],
    user_message: str,
) -> Optional[str]:
    """Format engine retrieval + bridge state as bridge text."""
    from airunner_engine.llm.managers.prompt_builder.per_turn_bridge import (
        _SEMANTIC_HEADER_ROLEPLAY,
        _SEMANTIC_HEADER_SYSTEM,
        _shares_vocabulary,
    )

    lines = [
        f"{r.get('role', 'user')}: "
        f"{str(r.get('content', ''))[:_TURN_CHAR_LIMIT]}"
        for r in results
    ]
    if state["is_system_bot"] and user_message:
        if not _shares_vocabulary(user_message, " ".join(lines)):
            lines = []
    blocks: list[str] = []
    if lines:
        header = (
            _SEMANTIC_HEADER_SYSTEM
            if state["is_system_bot"]
            else _SEMANTIC_HEADER_ROLEPLAY
        )
        blocks.append(header + "\n" + "\n".join(lines))
    state_lines: list[str] = []
    if state["concern"]:
        state_lines.append(f"You've been thinking about: {state['concern']}")
    if state["voice"]:
        state_lines.append(f"You said last time: \"{state['voice']}\"")
    if state_lines:
        blocks.append("[Right now]\n" + "\n".join(state_lines))
    event_lines: list[str] = []
    for result in results:
        for event in result.get("events") or []:
            if isinstance(event, dict) and event.get("text"):
                event_lines.append(
                    f"While you were away: {event['text']}"
                )
    if event_lines:
        blocks.append("[Since you were last here]\n" + "\n".join(event_lines))
    if not blocks:
        return None
    return "\n\n".join(blocks)


def bridge_part_via_engine(owner: Any, action: Any) -> Optional[str]:
    """Return engine-retrieved bridge text, or None for legacy."""
    try:
        from airunner_engine.llm.managers.prompt_builder.prompt_builder import (
            CONVERSATIONAL_ACTIONS,
        )

        if action not in CONVERSATIONAL_ACTIONS:
            return None
        user_message = _owner_user_message(owner)
        conv_id = _owner_conversation_id(owner)
        if not user_message or conv_id is None:
            return None
        state = _owner_state(owner)
        if not state["chatbot_id"]:
            return None
        found = try_engine_turn_retrieve(
            user_message,
            conversation_id=conv_id,
            limit=_RETRIEVE_LIMIT,
            mode="semantic",
            min_score=_MIN_SCORE,
            include_bridge_state=True,
        )
        results = (found or {}).get("results") or []
        try:
            try_engine_turn_accumulate(
                "user",
                user_message[:2000],
                conversation_id=conv_id,
                concern=state["concern"] or None,
                voice=state["voice"] or None,
            )
        except Exception:
            logger.debug("bridge accumulate skipped", exc_info=True)
        if not results:
            return None
        return _format_block(results, state, user_message)
    except Exception:
        logger.debug("engine bridge fallback", exc_info=True)
        return None


__all__ = ["bridge_part_via_engine"]
