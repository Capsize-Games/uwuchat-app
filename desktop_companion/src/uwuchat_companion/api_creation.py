"""Random character creation for the desktop companion.

Mirrors the web ``useUwuCreation`` flow: POST the placeholder, then poll
the roster until the new row leaves the generating state. Runs in the
caller's worker thread; the poll is bounded so a stuck generation
still returns a usable roster for manual refresh.
"""

from __future__ import annotations

import time
from typing import Any

from uwuchat_api_client import client as uwuchat_client

_CREATE_POLL_ROUNDS = 24
_CREATE_POLL_DELAY = 5


def _request_random_chatbot() -> int:
    """Create the placeholder row; return its chatbot id."""
    result = uwuchat_client.rpc(
        "/api/v1/llm/create-random-chatbot", {}, method="POST"
    )
    chatbot_id = result.get("chatbot_id")
    if not isinstance(chatbot_id, int) or chatbot_id < 1:
        raise uwuchat_client.UwuchatError(
            "UwUchat did not return a character id"
        )
    return chatbot_id


def _creation_state(
    characters: list, chatbot_id: int
) -> str:
    """Return generating/ready/failed/gone for one chatbot id."""
    for character in characters:
        if character.get("id") == chatbot_id:
            return str(character.get("creation_status") or "ready")
    return "gone"


def _await_chatbot_ready(chatbot_id: int) -> list:
    """Return the roster once the new row leaves generating state."""
    characters: list = []
    for _ in range(_CREATE_POLL_ROUNDS):
        characters = uwuchat_client.characters()
        state = _creation_state(characters, chatbot_id)
        if state == "ready":
            return characters
        if state in {"failed", "gone"}:
            raise uwuchat_client.UwuchatError(
                "Character generation failed; try again later"
            )
        time.sleep(_CREATE_POLL_DELAY)
    return characters


def _create_random(values: dict[str, Any]) -> dict[str, Any]:
    chatbot_id = _request_random_chatbot()
    return {"characters": _await_chatbot_ready(chatbot_id)}


def creation_operations() -> dict[str, Any]:
    """Return the character-creation operation map."""
    return {"create_random": _create_random}


__all__ = ["creation_operations"]
