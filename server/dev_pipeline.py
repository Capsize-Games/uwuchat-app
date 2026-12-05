"""Send-to-pipeline: freeze a dev worktree into a ChangeSet.

The handoff, in order:

1. Require the session to be paused, stopped, or finished — a
   running harness must never have its tree copied mid-write.
2. Derive the changeset id deterministically from the session id
   (``uwu-<sha256[:12]>``), so a retried send converges on the
   same ChangeSet instead of enqueueing duplicates. Conductor
   uses the idempotency key as the change id.
3. Copy the session's worktree to
   ``<repo>/.conductor-worktrees/<change_id>`` (excluding the
   harness's own ``.headlesscode/`` state). Conductor's intake
   adopts that directory as-is; dirty means "uncommitted
   handoff" and sync is skipped. The chat side never commits.
4. ``POST /changesets``, store the change id on the session row,
   and comment the linked board card (best-effort).
"""

from __future__ import annotations

import hashlib
import logging
import shutil
from pathlib import Path
from typing import Any

from airunner_engine.database.session import session_scope

from projects.uwuchat.server import conductor_client
from projects.uwuchat.server.board_client import comment_card
from projects.uwuchat.server.dev_common import (
    DevError,
    load_owned_session,
    require_dev_node,
    resolve_workspace,
)
from projects.uwuchat.server.dev_common import (
    session_out as _session_out,
)
from projects.uwuchat.server.models.headlesscode_session import (
    HeadlesscodeSessionStatus,
)

logger = logging.getLogger(__name__)

_SENDABLE_STATUSES = frozenset({
    HeadlesscodeSessionStatus.PAUSED.value,
    HeadlesscodeSessionStatus.CANCELLED.value,
    HeadlesscodeSessionStatus.COMPLETED.value,
    HeadlesscodeSessionStatus.FAILED.value,
})

_FREEZE_IGNORE = shutil.ignore_patterns(".headlesscode")


def derive_change_id(hc_session_id: str) -> str:
    """Return the deterministic Conductor change id for a session."""
    digest = hashlib.sha256(hc_session_id.encode()).hexdigest()
    return f"uwu-{digest[:12]}"


def _title_from_task(task: str | None, hc_session_id: str) -> str:
    """Return a one-line changeset title from the session task."""
    first = (task or "").strip().splitlines()
    title = first[0].strip() if first else ""
    return (title or f"UwUChat dev session {hc_session_id}")[:120]


def freeze_worktree(
    workspace: str, repo_path: str, change_id: str,
) -> Path:
    """Copy *workspace* into ``<repo>/.conductor-worktrees/<id>``.

    A previous freeze for the same change id (an earlier send
    that failed after copying) is replaced, so the adopted tree
    always matches the worktree at send time.
    """
    dest = Path(repo_path) / ".conductor-worktrees" / change_id
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(
        workspace, dest, ignore=_FREEZE_IGNORE,
    )
    return dest


async def send_to_pipeline(
    account_id: int,
    hc_session_id: str,
    board_card_id: str | None = None,
) -> dict[str, Any]:
    """Freeze one session's worktree and enqueue it in Conductor."""
    require_dev_node()
    snapshot = _load_send_snapshot(account_id, hc_session_id)
    if snapshot["conductor_change_id"]:
        return await _existing_result(
            account_id, hc_session_id, snapshot,
        )
    if snapshot["status"] not in _SENDABLE_STATUSES:
        raise DevError(
            "Pause, stop, or finish the session before sending "
            "it to the pipeline.",
            status=409,
        )
    effective_card = board_card_id or snapshot["board_card_id"]
    snapshot["board_card_id"] = effective_card
    change_id = derive_change_id(hc_session_id)
    freeze_worktree(
        snapshot["workspace"], snapshot["repo_path"], change_id,
    )
    change = await _submit(snapshot, hc_session_id, change_id)
    _store_change_id(
        account_id, hc_session_id, change_id, effective_card,
    )
    await _comment(effective_card, change_id, hc_session_id)
    logger.info(
        "Dev session sent to pipeline: hc=%s change=%s",
        hc_session_id, change_id,
    )
    return {
        "session": _session_out(account_id, hc_session_id),
        "changeset": change,
    }


def _load_send_snapshot(
    account_id: int, hc_session_id: str,
) -> dict[str, Any]:
    """Read the fields the send needs, in one short transaction."""
    with session_scope() as session:
        row, project = load_owned_session(
            session, account_id, hc_session_id,
        )
        if row is None:
            raise DevError("Session not found", status=404)
        return {
            "status": row.status,
            "conductor_change_id": row.conductor_change_id,
            "board_card_id": row.board_card_id,
            "task_description": row.task_description,
            "workspace": resolve_workspace(project),
            "repo_path": project.repo_path,
        }


async def _submit(
    snapshot: dict[str, Any], hc_session_id: str, change_id: str,
) -> dict[str, Any]:
    """POST the changeset, mapping Conductor failures to 502."""
    try:
        return await conductor_client.submit_changeset(
            repo_path=snapshot["repo_path"],
            title=_title_from_task(
                snapshot["task_description"], hc_session_id,
            ),
            board_card_id=snapshot["board_card_id"],
            idempotency_key=change_id,
        )
    except Exception as exc:
        logger.warning(
            "Conductor submit failed: hc=%s err=%s",
            hc_session_id, type(exc).__name__,
        )
        raise DevError(
            "The pipeline could not accept the changeset right "
            "now. Check that Conductor is running.",
            status=502,
        ) from exc


def _store_change_id(
    account_id: int,
    hc_session_id: str,
    change_id: str,
    board_card_id: str | None,
) -> None:
    """Record the change id (and card link) on the session row."""
    with session_scope() as session:
        row, _project = load_owned_session(
            session, account_id, hc_session_id,
        )
        if row is None:
            raise DevError("Session not found", status=404)
        row.conductor_change_id = change_id
        if board_card_id:
            row.board_card_id = board_card_id
        session.commit()


async def _existing_result(
    account_id: int,
    hc_session_id: str,
    snapshot: dict[str, Any],
) -> dict[str, Any]:
    """Return the already-sent changeset without re-enqueueing."""
    change = await _fetch_changeset(snapshot["conductor_change_id"])
    return {
        "session": _session_out(account_id, hc_session_id),
        "changeset": change,
    }


async def _comment(
    board_card_id: str | None, change_id: str, hc_session_id: str,
) -> None:
    """Comment the linked board card, best-effort."""
    if not board_card_id:
        return
    await comment_card(
        board_card_id,
        f"UwUChat dev session {hc_session_id} sent to pipeline "
        f"as Conductor changeset {change_id}.",
    )


async def get_pipeline_status(
    account_id: int, hc_session_id: str,
) -> dict[str, Any]:
    """Return the session's changeset state, or sent=False."""
    require_dev_node()
    snapshot = _load_send_snapshot(account_id, hc_session_id)
    change_id = snapshot["conductor_change_id"]
    if not change_id:
        return {"sent": False, "change_id": None, "changeset": None}
    change = await _fetch_changeset(change_id)
    return {"sent": True, "change_id": change_id, "changeset": change}


async def _fetch_changeset(change_id: str) -> dict[str, Any]:
    """GET one changeset, mapping Conductor failures to 502."""
    try:
        return await conductor_client.get_changeset(change_id)
    except Exception as exc:
        logger.warning(
            "Conductor status failed: change=%s err=%s",
            change_id, type(exc).__name__,
        )
        raise DevError(
            "The pipeline state could not be read right now.",
            status=502,
        ) from exc


__all__ = [
    "derive_change_id",
    "freeze_worktree",
    "get_pipeline_status",
    "send_to_pipeline",
]
