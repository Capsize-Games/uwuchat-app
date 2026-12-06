"""LLM tool: register_headlesscode_project — user-confirmed signup.

Lets the model register a repo the user names, instead of bouncing
them to settings. The registry is the agent's access boundary (only
approved repos are touchable), so registration requires explicit
user confirmation, gated the same way as session launch: a
``confirmed=true`` call only proceeds when a matching
``confirmed=false`` ask preceded it within the TTL window (see
``launch_confirmation``). The marker is consumed on use.
"""

from __future__ import annotations

import hashlib
import os
from typing import Annotated, Any

from airunner_engine.llm.core.tool_registry import ToolCategory, tool

from projects.uwuchat.server.tools.code_tools.launch_confirmation import (
    consume_pending_confirmation,
    mark_pending_confirmation,
)


def _register_idempotency_key(user_id: int, repo_path: str) -> str:
    """Return a stable key identifying one registration request."""
    raw = f"register:{user_id}:{repo_path.strip()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def _resolve_agent_user(agent: Any) -> int | None:
    """Return the user id from the injected agent, or None."""
    user = getattr(agent, "user", None) if agent else None
    user_id = getattr(user, "id", None) if user else None
    return user_id if user_id else None


def _check_confirmation(
    idem_key: str, confirmed: bool, name: str, path: str,
) -> str | None:
    """Enforce the confirmation gate; return ask/error text or None.

    Returns None when the caller should proceed with registration.
    """
    if not confirmed:
        mark_pending_confirmation(idem_key)
        return (
            "CONFIRM_REQUIRED: registering "
            f"'{name}' will let me read and modify files under "
            f"'{path}'. Ask the user to confirm, then call "
            "register_headlesscode_project again with "
            "confirmed=true."
        )
    if not consume_pending_confirmation(idem_key):
        return (
            "CONFIRM_REQUIRED: I can't register that yet — ask "
            "the user to confirm the exact repo path first, then "
            "call register_headlesscode_project again with "
            "confirmed=true."
        )
    return None


def _validate_repo_path(repo_path: str) -> tuple[str, str | None]:
    """Shape-check *repo_path*; return (path, None) or ("", error).

    Only shape is checked here. The server container cannot stat
    host worktrees (mounted only in the harness), so existence is
    verified later via the dashboard (see ``_preflight_worktree``).
    Tilde paths are refused outright: expanding ``~`` server-side
    would resolve to the container user's home, not the host
    user's, silently registering the wrong path.
    """
    stripped = repo_path.strip()
    if not stripped:
        return "", (
            "I can't register an empty path — ask the user for "
            "the exact repo path."
        )
    if stripped.startswith("~"):
        return "", (
            f"I can't register '{repo_path}': use the full "
            "absolute path instead of a ~ shorthand."
        )
    if not os.path.isabs(stripped):
        return "", (
            f"I can't register '{repo_path}': it must be an "
            "absolute path — check the exact path with the user."
        )
    return stripped, None


def _preflight_worktree(path: str, user_id: int) -> str | None:
    """Return None when the dashboard accepts *path*, else an error."""
    import httpx

    from projects.uwuchat.server import headlesscode_client as hc_client
    from projects.uwuchat.server.tools.code_tools._path_utils import (
        run_async,
    )

    try:
        run_async(hc_client.ensure_worktree(path, account_id=user_id))
        return None
    except httpx.HTTPStatusError as exc:
        detail = _status_detail(exc)
        return (
            f"I can't register '{path}': the workspace couldn't "
            f"be prepared ({detail}) — check it's a real git repo."
        )
    except (httpx.HTTPError, RuntimeError, OSError):
        return (
            f"I can't register '{path}': the headlesscode dashboard "
            "is unavailable to prepare an isolated worktree."
        )


def _status_detail(exc: Exception) -> str:
    """Best-effort error detail from a failed dashboard response."""
    response = getattr(exc, "response", None)
    if response is None:
        return "unknown error"
    try:
        body = response.json()
    except ValueError:
        return f"HTTP {response.status_code}"
    if isinstance(body, dict) and body.get("error"):
        return str(body["error"])[:200]
    return f"HTTP {response.status_code}"


def _run_create(
    user_id: int, name: str, path: str,
) -> dict | str:
    """Register the project; return the created row or an error string."""
    from projects.uwuchat.server import headlesscode_service as hc
    from projects.uwuchat.server.headlesscode_service import (
        HeadlesscodeError,
    )
    from projects.uwuchat.server.tools.code_tools._path_utils import (
        run_async,
    )

    try:
        return run_async(hc.create_project(user_id, name, path, path))
    except HeadlesscodeError as exc:
        if "already exists" in exc.message:
            return (
                f"'{name}' is already registered — proceeding "
                "with it."
            )
        return f"I can't register '{name}': {exc.message}"


@tool(
    name="register_headlesscode_project",
    category=ToolCategory.CODE,
    description=(
        "Register a repo so the code tools may work on it. Call this "
        "when a code tool reports the project isn't registered and "
        "the user confirms the exact repo path, or when the user "
        "asks to add/set up a project for coding work. Requires one "
        "explicit user confirmation before registering: call with "
        "confirmed=false first, ask the user to confirm the path, "
        "then call again with confirmed=true only after they agree."
    ),
    return_direct=False,
    requires_agent=True,
    defer_loading=True,
    keywords=[
        "register project",
        "add project",
        "new project",
        "headlesscode project",
        "project registry",
        "set up project",
    ],
    input_examples=[
        {"repo_path": "/home/user/Projects/myrepo"},
        {"repo_path": "/home/user/Projects/myrepo", "name": "myrepo"},
    ],
)
def register_headlesscode_project(
    repo_path: Annotated[
        str,
        "Absolute filesystem path of the repo to register, exactly "
        "as the user confirmed it.",
    ],
    name: Annotated[
        str | None,
        "Short project name. Defaults to the repo directory name.",
    ] = None,
    confirmed: Annotated[
        bool,
        "False on first call. Set to true ONLY after the user "
        "explicitly confirmed they want this repo registered.",
    ] = False,
    agent: Any = None,
) -> str:
    """Validate, confirm-gate, and register one headlesscode project."""
    user_id = _resolve_agent_user(agent)
    if user_id is None:
        return (
            "I can't register projects without knowing the current "
            "user — try again in a moment."
        )
    from projects.uwuchat.server.tools.code_tools._proxy_helpers import (
        _require_code_tool_access,
    )

    denied = _require_code_tool_access(getattr(agent, "user", None), user_id)
    if denied is not None:
        return denied
    validated, error = _validate_repo_path(repo_path)
    if error is not None:
        return error
    project_name = (name or "").strip() or os.path.basename(validated)
    idem_key = _register_idempotency_key(user_id, validated)
    confirm_result = _check_confirmation(
        idem_key, confirmed, project_name, validated,
    )
    if confirm_result is not None:
        return confirm_result
    preflight_error = _preflight_worktree(validated, user_id)
    if preflight_error is not None:
        return preflight_error
    created = _run_create(user_id, project_name, validated)
    if isinstance(created, str):
        return created
    return (
        f"Registered '{created['name']}' ({created['repo_path']}). "
        "You can now use the code tools against it."
    )
