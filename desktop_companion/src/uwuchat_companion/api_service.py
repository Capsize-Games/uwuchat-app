"""Adapter to the existing UwUchat authenticated client and auth routes."""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from pathlib import Path
from threading import Event
from typing import Any

from uwuchat_api_client import auth as uwuchat_auth
from uwuchat_api_client import client as uwuchat_client
from uwuchat_api_client.chat import chat as send_chat

from .api_creation import creation_operations
from .capsize_tokens import access_session, disconnect
from .generated_images import attach_generated_images
from .oidc_network import request_data
from .profile import token_file_path

_BASE_PATH = Path.home()
_OIDC_ISSUER = "http://127.0.0.1:18080"

# Phase 1 desktop is API-only: chat requests disable image-generation
# tools without identifying the client. Historic image attachments
# still render passively via attach_generated_images.
API_ONLY_DISABLED_TOOLS = ("generate_chat_image", "generate_image")


def configure(origin: str, base_path: Path, issuer: str | None = None) -> None:
    """Bind MCP credentials to this app's instance and private data path."""
    os.environ["UWUCHAT_BASE_URL"] = origin
    os.environ["UWUCHAT_TOKEN_FILE"] = str(token_file_path(base_path))
    os.environ.pop("UWUCHAT_TOKEN", None)
    global _BASE_PATH, _OIDC_ISSUER
    _BASE_PATH = base_path
    _OIDC_ISSUER = issuer or ""


def execute(action: str, values: dict[str, Any],
              on_progress: Callable[[str], None] | None = None,
              on_stream: Callable[[str], None] | None = None,
              cancel_event: Event | None = None,
              ) -> Any:
    """Run one network operation in the caller's worker thread."""
    operation = _operation_map().get(action)
    if operation is None:
        raise ValueError("Unsupported companion operation")
    if action == "send_message":
        return _send_message(values, on_progress, on_stream, cancel_event)
    return operation(values)


def _operation_map() -> dict[str, Any]:
    return {
        **_chat_operations(), **_account_operations(),
        **_social_operations(), **creation_operations(),
    }


def _chat_operations() -> dict[str, Any]:
    return {
        "login": _login,
        "characters": _characters,
        "sign_out": _sign_out,
        "open_character": _open_character,
        "send_message": _send_message,
        "reload_thread": lambda data: _thread(int(data["chatbot_id"])),
        "delete_message": _delete_message,
        "load_models": lambda data: uwuchat_client.models(),
        "select_model": _select_model,
    }


def _account_operations() -> dict[str, Any]:
    return {
        "key_status": lambda data: _auth_request("recovery-key/status"),
        "key_create": _create_key,
        "key_rotate": _rotate_key,
        "key_revoke": _revoke_key,
        "password_recovery": _password_recovery,
        "capsize_signin": _capsize_signin,
        "capsize_link": _capsize_link,
        "capsize_unlink": _capsize_unlink,
        "capsize_unlock": _capsize_unlock,
        "identity_status": lambda data: _identity_status(),
    }


def _social_operations() -> dict[str, Any]:
    return {
        "social_list": _social_list,
        "social_create": _social_create,
        "social_delete": _social_delete,
        "capsize_signout": _capsize_signout,
    }


def _login(values: dict[str, Any]) -> list[dict[str, Any]]:
    uwuchat_auth.login(values["identifier"], values["password"])
    return uwuchat_client.characters()


def _characters(values: dict[str, Any]) -> Any:
    status = _identity_status()
    if status.get("linked") and status.get("encryption_available") and not status.get("dek_unlocked"):
        return {"locked": True, "identity": status}
    return uwuchat_client.characters()


def _identity_status() -> dict[str, Any]:
    return _auth_request("capsize/identity/status")


def _capsize_signin(values: dict[str, Any]) -> dict[str, Any]:
    session = _capsize_access({"openid", "profile", "uwuchat:chat"}, True)
    result = _auth_request("capsize/login", "POST", {
        "access_token": session["access_token"]
    }, authenticated=False)
    uwuchat_auth.save_token_pair(result["access_token"], result["refresh_token"])
    identity = _identity_status()
    if identity.get("dek_unlocked") or not identity.get("encryption_available"):
        return {"identity": identity, "characters": uwuchat_client.characters()}
    return {"identity": identity, "characters": [], "locked": True}


def _capsize_link(values: dict[str, Any]) -> dict[str, Any]:
    session = _capsize_access({"openid", "profile", "uwuchat:link"}, True)
    return _auth_request("capsize/link", "POST", {
        "access_token": session["access_token"],
        "current_password": values["password"],
    })


def _capsize_unlock(values: dict[str, Any]) -> dict[str, Any]:
    result = _auth_request("capsize/unlock", "POST", {
        "current_password": values["password"]
    })
    uwuchat_auth.save_token_pair(result["access_token"], result["refresh_token"])
    return {"identity": _identity_status(), "characters": uwuchat_client.characters()}


def _capsize_unlink(values: dict[str, Any]) -> dict[str, Any]:
    return _auth_request("capsize/link", "DELETE", {
        "current_password": values["password"]
    })


def _capsize_access(scopes: set[str], allow_auth: bool) -> dict[str, Any]:
    if not _OIDC_ISSUER:
        raise RuntimeError("Capsize sign-in is disabled for this server")
    return access_session(_BASE_PATH, _OIDC_ISSUER, scopes, allow_auth)


def _social_list(values: dict[str, Any]) -> list[dict[str, Any]]:
    session = _capsize_access({"social:read"}, True)
    result = request_data(_social_url(), bearer=session["access_token"])
    return result if isinstance(result, list) else result.get("connections", [])


def _social_create(values: dict[str, Any]) -> dict[str, Any]:
    provider = _social_provider(values["provider"])
    session = _capsize_access({"social:read", "social:write"}, True)
    path = _social_url() + "/" + provider
    result = request_data(path, json.dumps(values["fields"]).encode(),
                          bearer=session["access_token"])
    return result


def _social_delete(values: dict[str, Any]) -> dict[str, Any]:
    provider = _social_provider(values["provider"])
    session = _capsize_access({"social:read", "social:write"}, True)
    path = f"{_social_url()}/{provider}/{int(values['id'])}"
    return request_data(path, bearer=session["access_token"],
                        allow_empty=True, method="DELETE")


def _social_url() -> str:
    return os.environ["UWUCHAT_BASE_URL"] + "/api/social/connections"


def _social_provider(value: Any) -> str:
    provider = str(value)
    if provider not in {"bluesky", "discord"}:
        raise ValueError("Unsupported social connection provider")
    return provider


def _capsize_signout(values: dict[str, Any]) -> None:
    disconnect(_BASE_PATH)


def _sign_out(values: dict[str, Any]) -> None:
    """Remove this app's stored token bundle without affecting other devices."""
    uwuchat_auth.token_path().unlink(missing_ok=True)


def _open_character(values: dict[str, Any]) -> dict[str, Any]:
    chatbot_id = int(values["chatbot_id"])
    session = uwuchat_client.rpc(
        "/api/v1/llm/chatbot-session", {"chatbot_id": chatbot_id}
    )
    history = _thread(chatbot_id)
    return {"session": session, "history": history}


def _send_message(values: dict[str, Any],
                  on_progress: Callable[[str], None] | None = None,
                  on_stream: Callable[[str], None] | None = None,
                  cancel_event: Event | None = None,
                  ) -> dict[str, Any]:
    chatbot_id = int(values["chatbot_id"])
    result = send_chat(
        chatbot_id, values["text"], values.get("conversation_id"),
        values.get("model"), on_status=on_progress, on_chunk=on_stream,
        thinking_enabled=values.get("thinking_enabled"),
        reasoning_effort=values.get("reasoning_effort"),
        disabled_tools=list(API_ONLY_DISABLED_TOOLS),
        cancel_event=cancel_event,
    )
    if result.get("cancelled"):
        return {"cancelled": True}
    session = uwuchat_client.rpc(
        "/api/v1/llm/chatbot-session", {"chatbot_id": chatbot_id}
    )
    return {"reply": result.get("reply", ""), "history": _thread(chatbot_id),
            "session": session}


def _delete_message(values: dict[str, Any]) -> dict[str, Any]:
    """Delete one visible message and all later messages for its chatbot."""
    chatbot_id = int(values["chatbot_id"])
    visible_index = int(values["visible_index"])
    conversation_row_id = int(values["conversation_row_id"])
    uwuchat_client.rpc(
        f"/api/v1/llm/conversations/{conversation_row_id}/messages/"
        f"{visible_index}",
        method="DELETE",
    )
    return {"history": _thread(chatbot_id)}


def _select_model(values: dict[str, Any]) -> dict[str, Any]:
    return uwuchat_client.select_model(str(values.get("model", "")))


def _thread(chatbot_id: int) -> dict[str, Any]:
    thread = uwuchat_client.rpc(
        "/api/v1/llm/thread", {"chatbot_id": chatbot_id, "limit": 200}
    )
    attach_generated_images(thread.get("messages", []))
    return thread


def _auth_request(path: str, method: str = "GET",
                  body: dict[str, Any] | None = None,
                  authenticated: bool = True) -> dict[str, Any]:
    return uwuchat_client.api_request(
        f"/api/v1/auth/{path}", method, body, authenticated
    )


def _create_key(values: dict[str, Any]) -> dict[str, Any]:
    return _auth_request("recovery-key", "POST", {
        "current_password": values["password"]
    })


def _rotate_key(values: dict[str, Any]) -> dict[str, Any]:
    return _auth_request("recovery-key/rotate", "POST", {
        "current_password": values["password"]
    })


def _revoke_key(values: dict[str, Any]) -> dict[str, Any]:
    return _auth_request("recovery-key", "DELETE", {
        "current_password": values["password"]
    })


def _password_recovery(values: dict[str, Any]) -> dict[str, Any]:
    return _auth_request("password-reset/recovery", "POST", {
        "email": values["email"],
        "recovery_key": values["recovery_key"],
        "new_password": values["password"],
    }, authenticated=False)


__all__ = ["API_ONLY_DISABLED_TOOLS", "configure", "execute"]
