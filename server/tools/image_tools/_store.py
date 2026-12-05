"""Conversation attachment for generated chat images.

Persists the PNG under the account's image store (the same root
``images.py`` browses) and appends a plain assistant message carrying
the image reference. The entry is intentionally NOT a metadata entry:
``load_thread`` passes it to clients for inline rendering, and its
short text caption keeps future LLM turns aware an image was made.
"""

from __future__ import annotations

import datetime
import logging
import uuid
from typing import Any

logger = logging.getLogger(__name__)


def agent_context(agent: Any) -> tuple[int, int] | None:
    """Return (user_id, chatbot_id) from the agent, or None."""
    user = getattr(agent, "user", None) if agent else None
    chatbot = getattr(agent, "chatbot", None) if agent else None
    user_id = getattr(user, "id", None) if user else None
    chatbot_id = getattr(chatbot, "id", None) if chatbot else None
    if not user_id or not chatbot_id:
        return None
    return user_id, chatbot_id


def current_conversation_id(chatbot_id: int) -> int | None:
    """Return the chatbot's current conversation id, or None."""
    try:
        conv = _current_conversation(chatbot_id)
    except Exception:
        logger.debug(
            "Chat image: could not resolve conversation id",
            exc_info=True,
        )
        return None
    if conv is None:
        return None
    return getattr(conv, "id", None)


def _current_conversation(chatbot_id: int) -> Any:
    """Return the chatbot's current conversation row, or None."""
    from airunner_engine.database.models.conversation import (
        Conversation,
    )

    return (
        Conversation.objects.query()
        .filter(
            Conversation.chatbot_id == chatbot_id,
            Conversation.current.is_(True),
        )
        .order_by(Conversation.id.desc())
        .first()
    )


def store_png(
    account_id: int, conversation_id: int, png: bytes
) -> tuple[str, str]:
    """Write *png* to the account image store; return (date, name)."""
    from pathlib import Path

    from airunner_engine.settings import AIRUNNER_BASE_PATH

    date = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d")
    name = f"chat_{conversation_id}_{uuid.uuid4().hex[:8]}.png"
    directory = (
        Path(AIRUNNER_BASE_PATH) / "art" / "other" / "images"
        / str(account_id) / date
    )
    directory.mkdir(parents=True, exist_ok=True)
    (directory / name).write_bytes(png)
    return date, name


def image_entry(
    date: str,
    name: str,
    prompt: str,
    width: int,
    height: int,
) -> dict[str, Any]:
    """Build the inline thread message for one generated image."""
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    return {
        "role": "assistant",
        "name": "Generated Image",
        "content": _caption(prompt, width, height),
        "timestamp": now,
        "created_at": now,
        "generated_image_id": f"{date}/{name}",
        "generated_image_prompt": prompt,
    }


def _caption(prompt: str, width: int, height: int) -> str:
    """Return the short caption keeping turns aware of the image."""
    return f"**Generated image** ({width}x{height}): {prompt}"


def append_image_entry(
    conversation_id: int,
    entry: dict[str, Any],
    history: Any = None,
) -> bool:
    """Append through shared history when available, else refresh the DB."""
    if history is not None and _append_with_history(history, entry):
        return True
    return _write_values(conversation_id, entry, history)


def _append_with_history(history: Any, entry: dict[str, Any]) -> bool:
    """Persist the image through the checkpointer's shared history object."""
    if getattr(history, "ephemeral", False):
        return False
    try:
        from langchain_core.messages import AIMessage

        _ = history.messages
        history.add_message(
            AIMessage(
                content=entry.get("content", ""),
                additional_kwargs={
                    "generated_image_id": entry["generated_image_id"],
                    "generated_image_prompt": entry.get(
                        "generated_image_prompt", ""
                    ),
                },
            )
        )
    except Exception:
        logger.warning(
            "Chat image: shared history append failed", exc_info=True
        )
        return False
    return True


def _conversation_values(conversation_id: int) -> list[Any] | None:
    """Return a copy of the thread, or None when it is missing."""
    from airunner_engine.database.models.conversation import (
        Conversation,
    )

    conv = Conversation.objects.get(conversation_id)
    if conv is None or not isinstance(conv.value, list):
        return None
    return list(conv.value)


def _write_values(
    conversation_id: int,
    entry: dict[str, Any],
    history: Any = None,
) -> bool:
    """Reload, append *entry*, and persist under the write lock."""
    try:
        return _locked_append(conversation_id, entry, history)
    except Exception:
        logger.warning(
            "Chat image: could not append entry for conversation %s",
            conversation_id,
            exc_info=True,
        )
        return False


def _locked_append(
    conversation_id: int,
    entry: dict[str, Any],
    history: Any = None,
) -> bool:
    """Append under the write lock; refresh the history cache."""
    from airunner_engine.database.conversation_locks import (
        conversation_write_lock,
    )

    with conversation_write_lock(conversation_id):
        if not _append_fresh_values(conversation_id, entry):
            return False
        if history is not None and not getattr(
            history, "ephemeral", False
        ):
            _ = history.messages
        return True


def _append_fresh_values(
    conversation_id: int,
    entry: dict[str, Any],
) -> bool:
    """Reload the thread, skip duplicates, and persist the append."""
    from airunner_engine.database.models.conversation import (
        Conversation,
    )

    values = _conversation_values(conversation_id)
    if values is None:
        return False
    if _is_duplicate(values, entry):
        return True
    if Conversation.objects.update(
        conversation_id, value=[*values, entry]
    ):
        return True
    logger.warning(
        "Chat image: could not persist entry for conversation %s",
        conversation_id,
    )
    return False


def _is_duplicate(
    values: list[Any],
    entry: dict[str, Any],
) -> bool:
    """Return whether *entry* is already in *values*."""
    return any(
        isinstance(existing, dict)
        and existing.get("generated_image_id")
        == entry.get("generated_image_id")
        for existing in values
    )


__all__ = [
    "agent_context",
    "append_image_entry",
    "current_conversation_id",
    "image_entry",
    "store_png",
]
