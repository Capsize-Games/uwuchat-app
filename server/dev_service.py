"""Dev-mode session start/control operations.

Gating and fail-closed workspace resolution live in
:mod:`dev_common`; this module owns the harness lifecycle:
start a session directly (no LLM tool in the loop) through the
existing launch path, and pause/resume/stop it through the
harness recorded on its row.
"""

from __future__ import annotations

import logging
from typing import Any

from airunner_engine.database.session import session_scope

from projects.uwuchat.server.dev_common import (
    DevError,
    load_owned_project,
    load_owned_session,
    require_dev_node,
    resolve_workspace,
)
from projects.uwuchat.server.harnesses.base import HarnessError
from projects.uwuchat.server.harnesses.registry import get_harness
from projects.uwuchat.server.models.headlesscode_session import (
    HeadlesscodeSession,
    HeadlesscodeSessionStatus,
)
from projects.uwuchat.server.routes._headlesscode_schemas import (
    to_session_out,
)

logger = logging.getLogger(__name__)


async def start_dev_session(
    account_id: int,
    project_id: int,
    harness_id: str,
    task: str,
    mode: str | None = None,
    model: str | None = None,
    conversation_id: int | None = None,
    chatbot_id: int | None = None,
    board_card_id: str | None = None,
) -> dict[str, Any]:
    """Start a harness session directly (no LLM tool in the loop).

    Uses the existing launch path: ``headlesscode_client`` via the
    harness, a ``headlesscode_sessions`` row, and a session card
    entry in the conversation when one is named (and owned).
    """
    require_dev_node()
    task = task.strip()
    if not task:
        raise DevError("task is required")
    harness = get_harness(harness_id)
    conv_id = _owned_conversation_id(account_id, conversation_id)
    with session_scope() as session:
        project = load_owned_project(session, account_id, project_id)
        if project is None:
            raise DevError("Project not found", status=404)
        workspace = resolve_workspace(project)
        project_name = project.name
    started = await _start_via_harness(harness, workspace, task, mode, model)
    result = _persist_started(
        account_id, project_id, chatbot_id, conv_id, task,
        started, harness.id, board_card_id,
    )
    _append_card(
        conv_id, started.session_id, project_name, task, started.mode,
    )
    logger.info(
        "Dev session started: hc=%s harness=%s project=%d account=%d",
        started.session_id, harness.id, project_id, account_id,
    )
    return result


def _persist_started(
    account_id: int,
    project_id: int,
    chatbot_id: int | None,
    conversation_id: int | None,
    task: str,
    started: Any,
    harness_id: str,
    board_card_id: str | None,
) -> dict[str, Any]:
    """Insert the session row for a started harness session."""
    with session_scope() as session:
        row = HeadlesscodeSession(
            project_id=project_id,
            chatbot_id=chatbot_id,
            conversation_id=conversation_id,
            headlesscode_session_id=started.session_id,
            status=HeadlesscodeSessionStatus.RUNNING.value,
            task_description=task,
            mode=started.mode,
            harness=harness_id,
            board_card_id=board_card_id,
        )
        session.add(row)
        session.commit()
        session.refresh(row)
        project = load_owned_project(session, account_id, project_id)
        return to_session_out(row, project).model_dump()


async def _start_via_harness(
    harness: Any,
    workspace: str,
    task: str,
    mode: str | None,
    model: str | None = None,
) -> Any:
    """Call harness.start, mapping backend failures onto DevError."""
    try:
        started = await harness.start(workspace, task, mode, model)
    except HarnessError:
        raise
    except Exception as exc:
        logger.warning(
            "Dev session start failed: harness=%s err=%s",
            harness.id, type(exc).__name__,
        )
        raise DevError(
            "The harness could not start the session right now. "
            "Check that its control plane is running.",
            status=502,
        ) from exc
    if not started.session_id:
        raise DevError(
            "The harness started no session (empty session id).",
            status=502,
        )
    return started


_CONTROL_STATUS = {
    "pause": HeadlesscodeSessionStatus.PAUSED.value,
    "resume": HeadlesscodeSessionStatus.RUNNING.value,
    "stop": HeadlesscodeSessionStatus.CANCELLED.value,
}


async def control_dev_session(
    account_id: int, hc_session_id: str, action: str,
) -> dict[str, Any]:
    """Pause, resume, or stop one owned session via its harness."""
    require_dev_node()
    if action not in _CONTROL_STATUS:
        raise DevError(f"Unknown session action {action!r}.")
    with session_scope() as session:
        row, project = load_owned_session(
            session, account_id, hc_session_id,
        )
        if row is None:
            raise DevError("Session not found", status=404)
        workspace = resolve_workspace(project)
        harness_id = row.harness
    harness = get_harness(harness_id)
    if action == "pause" and not harness.supports_pause:
        raise DevError(
            f"The {harness.label} harness cannot pause sessions.",
        )
    await _control_via_harness(
        harness, action, hc_session_id, workspace,
    )
    return _store_control_status(account_id, hc_session_id, action)


def _store_control_status(
    account_id: int, hc_session_id: str, action: str,
) -> dict[str, Any]:
    """Persist the status a control action moved the session to."""
    with session_scope() as session:
        row, project = load_owned_session(
            session, account_id, hc_session_id,
        )
        if row is None:
            raise DevError("Session not found", status=404)
        row.status = _CONTROL_STATUS[action]
        session.commit()
        session.refresh(row)
        return to_session_out(row, project).model_dump()


async def _control_via_harness(
    harness: Any, action: str, session_id: str, workspace: str,
) -> None:
    """Dispatch one control action, mapping failures to DevError."""
    try:
        await getattr(harness, action)(session_id, workspace)
    except HarnessError:
        raise
    except Exception as exc:
        logger.warning(
            "Dev session %s failed: hc=%s err=%s",
            action, session_id, type(exc).__name__,
        )
        raise DevError(
            f"The harness could not {action} the session right "
            "now. Check that its control plane is running.",
            status=502,
        ) from exc


def _owned_conversation_id(
    account_id: int, conversation_id: int | None,
) -> int | None:
    """Return *conversation_id* when the account owns it, else 404."""
    if conversation_id is None:
        return None
    from airunner_engine.database.models.conversation import (
        Conversation,
    )

    conv = Conversation.objects.get(conversation_id)
    if conv is None or conv.user_id != account_id:
        raise DevError("Conversation not found", status=404)
    return conversation_id


def _append_card(
    conversation_id: int | None,
    session_id: str,
    project_name: str,
    task: str,
    mode: str | None,
) -> None:
    """Append the live session card to the conversation, if any."""
    from projects.uwuchat.server.headlesscode_card import (
        append_session_card_entry,
    )

    append_session_card_entry(
        conversation_id, session_id,
        HeadlesscodeSessionStatus.RUNNING.value,
        project_name, task, mode,
    )


__all__ = [
    "control_dev_session",
    "start_dev_session",
]
