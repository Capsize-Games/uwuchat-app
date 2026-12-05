"""LLM tool: generate_chat_image — local image generation for chat.

Submits an image job to the running AIRunner Desktop daemon, stores
the returned PNG under the account's image store, and appends an
assistant message carrying the image reference for inline rendering.
The tool result contains only a short narration summary; image bytes
stay out of the chat WebSocket payload.

Importing this package triggers tool registration via the @tool
decorators.
"""

from __future__ import annotations

import logging
from typing import Annotated, Any

from airunner_engine.data.tenant import get_account_id
from airunner_engine.llm.core.tool_registry import ToolCategory, tool

from projects.uwuchat.server.tools.image_tools._art import (
    generate_png,
    generation_error_message,
)
from projects.uwuchat.server.tools.image_tools._store import (
    agent_context,
    append_image_entry,
    current_conversation_id,
    image_entry,
    store_png,
)

_MAX_PROMPT_CHARS = 1000
_MIN_DIMENSION = 256
_MAX_DIMENSION = 2048
_DIMENSION_STEP = 64

logger = logging.getLogger(__name__)

_NO_CONTEXT_MESSAGE = (
    "Error: I couldn't generate that image — something's off with my "
    "session context. Can we try again?"
)

_NO_CONVERSATION_MESSAGE = (
    "Error: I couldn't generate that image — I can't find the current "
    "conversation to attach it to. Try sending another message "
    "first."
)

_FAILED_MESSAGE = (
    "Error: AIRunner Desktop did not return an image. Check that its "
    "daemon is running and an image model is available."
)

_NEEDS_DESCRIPTION_MESSAGE = (
    "I need a description before I can make an image. Ask "
    "the user what they'd like to see."
)

_ATTACH_FAILED_MESSAGE = (
    "Error: the image was generated but I couldn't attach it to "
    "the chat. Try again in a moment."
)


def _normalize_dimension(value: int) -> int:
    """Clamp *value* into the supported range on the step grid."""
    try:
        number = int(value)
    except (TypeError, ValueError):
        number = _MIN_DIMENSION
    stepped = (number // _DIMENSION_STEP) * _DIMENSION_STEP
    return max(_MIN_DIMENSION, min(_MAX_DIMENSION, stepped))


def _normalize_steps(value: int) -> int:
    """Keep image inference within the chat UI's supported step range."""
    try:
        number = int(value)
    except (TypeError, ValueError):
        number = 9
    return max(2, min(30, number))


@tool(
    name="generate_chat_image",
    category=ToolCategory.IMAGE,
    description=(
        "Generate an image from a text description with the local "
        "art model and show it inline in the chat transcript. Call "
        "this when the user asks for a picture, drawing, photo, or "
        "artwork. The image appears in the transcript on its own — "
        "just confirm briefly what was made."
    ),
    return_direct=False,
    requires_agent=True,
    defer_loading=True,
    keywords=[
        "picture", "art", "draw", "create", "painting", "photo",
        "image", "generate", "show me", "visualize",
    ],
    input_examples=[
        {
            "prompt": (
                "A red fox sleeping in a field of snow, soft "
                "morning light, photorealistic"
            ),
        },
    ],
)
def generate_chat_image(
    prompt: Annotated[str, "Detailed description of the image "
        "subject, composition, lighting, and style."],
    negative_prompt: Annotated[str, "Optional: what to avoid."] = "",
    width: Annotated[int, "Width in pixels (256-2048, rounded "
        "to a multiple of 64)."] = 1024,
    height: Annotated[int, "Height in pixels (256-2048, rounded "
        "to a multiple of 64)."] = 1024,
    steps: Annotated[int, "Denoising steps (2-30)."] = 9,
    agent: Any = None,
) -> str:
    """Generate one image locally and attach it to the thread."""
    context = agent_context(agent)
    if context is None:
        return _NO_CONTEXT_MESSAGE
    request = _image_request(prompt, width, height, steps)
    if request is None:
        return _NEEDS_DESCRIPTION_MESSAGE
    history = getattr(agent, "message_history", None)
    return _run_image_request(context, request, negative_prompt, history)


def _image_request(
    prompt: str, width: int, height: int, steps: int = 9
) -> tuple[str, int, int, int] | None:
    """Return normalized generation inputs, or None without a description."""
    clean = (prompt or "").strip()[:_MAX_PROMPT_CHARS]
    if not clean:
        return None
    return (
        clean,
        _normalize_dimension(width),
        _normalize_dimension(height),
        _normalize_steps(steps),
    )


def _run_image_request(
    context: tuple[int, int],
    request: tuple[str, int, int, int],
    negative: str,
    history: Any = None,
) -> str:
    """Resolve the conversation, then generate and attach the image."""
    _user_id, chatbot_id = context
    conversation_id = current_conversation_id(chatbot_id)
    if conversation_id is None:
        return _NO_CONVERSATION_MESSAGE
    return _generate_attach(
        context, request, conversation_id, negative, history
    )


def _generate_attach(
    context: tuple[int, int], request: tuple[str, int, int, int],
    conversation_id: int, negative: str, history: Any = None,
) -> str:
    """Generate one PNG, store it, and append the thread entry."""
    user_id, _chatbot_id = context
    prompt_text, width, height, steps = request
    png = _render_png(prompt_text, negative, width, height, steps)
    if isinstance(png, str):
        return png
    stored = _save_png(user_id, conversation_id, png)
    if stored is None:
        return _FAILED_MESSAGE
    date, name = stored
    entry = image_entry(date, name, prompt_text, width, height)
    if not append_image_entry(conversation_id, entry, history):
        return _ATTACH_FAILED_MESSAGE
    return _success_message(width, height, prompt_text)


def _render_png(
    prompt_text: str,
    negative: str,
    width: int,
    height: int,
    steps: int = 9,
) -> bytes | str:
    """Return one generated PNG, or a safe error message."""
    try:
        return generate_png(
            prompt_text, (negative or "").strip(), width, height, steps
        )
    except Exception as exc:
        logger.warning(
            "Chat image generation failed (%s)", type(exc).__name__
        )
        return generation_error_message(exc)


def _save_png(
    user_id: int, conversation_id: int, png: bytes
) -> tuple[str, str] | None:
    """Store one PNG; return (date, name) or None on failure."""
    account_id = get_account_id() or user_id
    try:
        return store_png(account_id, conversation_id, png)
    except Exception:
        logger.warning("Chat image store failed", exc_info=True)
        return None


def _success_message(
    width: int, height: int, prompt_text: str
) -> str:
    """Return the short narration summary for one success."""
    return (
        f"Generated a {width}x{height} image for: "
        f'"{prompt_text[:200]}". It is shown inline above — '
        "confirm briefly what was made."
    )


__all__ = ["generate_chat_image"]
