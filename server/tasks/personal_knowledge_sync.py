"""Opt-in synchronization from the local personal knowledge control plane.

This worker is deliberately separate from prompt preparation. It consumes the
control plane's replayable, ``private_self``-only feed and writes source-keyed
facts into AIRunner's existing encrypted knowledge-fact store. The worker is
disabled unless both sides are explicitly enabled by environment variables.
"""

from __future__ import annotations

import os
from datetime import UTC, datetime
from typing import Any

import requests
from airunner_engine.database.models.knowledge_fact import KnowledgeFact
from airunner_engine.database.models.personal_knowledge_sync_checkpoint import (
    PersonalKnowledgeSyncCheckpoint,
)
from airunner_engine.tasks.celery_app import app
from celery.utils.log import get_task_logger

logger = get_task_logger(__name__)

_DEFAULT_GATEWAY = "http://127.0.0.1:8790"
_DATA_SOURCE = "capsize_knowledge"
_FACT_SUBJECT = "user"
_ACTIVE_STATUSES = {"observed", "derived", "inferred", "hypothesis"}
_RETRACTED_STATUSES = {"contradicted", "retracted"}


def _enabled() -> bool:
    """Return whether the operator enabled this durable memory sync."""
    return os.environ.get("CAPSIZE_KNOWLEDGE_ENABLE_MEMORY_SYNC", "0").lower() in {
        "1", "true", "yes", "on",
    }


def _gateway_url() -> str:
    return (
        os.environ.get("CAPSIZE_KNOWLEDGE_GATEWAY_URL", _DEFAULT_GATEWAY)
        .strip()
        .rstrip("/")
    )


def _source_url(record_id: str) -> str:
    return f"capsize-knowledge://record/{record_id}"


def _render_fact(record: dict[str, Any]) -> str:
    """Preserve non-observed status as a visible qualification."""
    content = str(record.get("content", "")).strip()
    status = str(record.get("status", "")).strip()
    if not content:
        raise ValueError("private knowledge record has empty content")
    if status == "observed":
        return content
    labels = {
        "derived": "Derived from recorded activity; not a direct statement",
        "inferred": "Inference; verify before relying on it",
        "hypothesis": "Hypothesis; unconfirmed",
    }
    return f"[{labels[status]}] {content}"


def _validate_change(change: dict[str, Any], subject: str) -> tuple[str, dict[str, Any]]:
    """Validate the gateway response before allowing a database mutation."""
    if not isinstance(change, dict):
        raise TypeError("change feed item is not an object")
    record = change.get("record")
    if not isinstance(record, dict):
        raise TypeError("change feed item has no record object")
    if record.get("scope") != "private_self":
        raise ValueError("change feed returned a non-private-self record")
    if record.get("subject") != subject:
        raise ValueError("change feed returned a record for another subject")
    record_id = str(record.get("id") or "").strip()
    if not record_id:
        raise ValueError("change feed record has no id")
    status = str(record.get("status") or "").strip()
    if status not in _ACTIVE_STATUSES | _RETRACTED_STATUSES:
        raise ValueError(f"unsupported personal record status: {status}")
    action = str(change.get("action") or "").strip()
    if action not in {"created", "updated", "retracted"}:
        raise ValueError(f"unsupported personal record action: {action}")
    return record_id, record


def _apply_change(chatbot_id: int, subject: str, change: dict[str, Any]) -> None:
    """Idempotently upsert or soft-delete one source-keyed knowledge fact."""
    record_id, record = _validate_change(change, subject)
    source_url = _source_url(record_id)
    with KnowledgeFact.objects.transaction() as tx:
        row = tx.query(KnowledgeFact).filter(
            KnowledgeFact.chatbot_id == chatbot_id,
            KnowledgeFact.subject == _FACT_SUBJECT,
            KnowledgeFact.data_source == _DATA_SOURCE,
            KnowledgeFact.source_url == source_url,
        ).first()
        status = str(record["status"])
        if status in _RETRACTED_STATUSES or change["action"] == "retracted":
            if row is not None:
                row.deleted = True
                row.updated_at = datetime.now(UTC)
            return

        content = _render_fact(record)
        if row is None:
            row = KnowledgeFact(
                fact_text=content,
                chatbot_id=chatbot_id,
                subject=_FACT_SUBJECT,
                source_type="external",
                source_url=source_url,
                confidence=record.get("confidence"),
                data_source=_DATA_SOURCE,
                deleted=False,
            )
            tx.add(row)
        else:
            row.fact_text = content
            row.source_type = "external"
            row.confidence = record.get("confidence")
            row.deleted = False
            row.updated_at = datetime.now(UTC)


def _checkpoint(chatbot_id: int, subject: str):
    checkpoint = PersonalKnowledgeSyncCheckpoint.objects.filter_by_first(
        chatbot_id=chatbot_id,
        source_subject=subject,
    )
    if checkpoint is None:
        checkpoint = PersonalKnowledgeSyncCheckpoint.objects.create(
            chatbot_id=chatbot_id,
            source_subject=subject,
            last_change_id=0,
            records_applied=0,
            status="pending",
        )
    return checkpoint


def sync_private_self_knowledge(
    chatbot_id: int,
    *,
    subject: str | None = None,
    limit: int = 100,
    timeout: float = 20.0,
) -> dict[str, Any]:
    """Consume one bounded page and commit its cursor only after applying it."""
    if not _enabled():
        return {"status": "disabled", "chatbot_id": chatbot_id}
    if chatbot_id < 1:
        raise ValueError("chatbot_id must be positive")
    subject = (subject or os.environ.get("CAPSIZE_KNOWLEDGE_SUBJECT", "person:joe")).strip()
    if not subject:
        raise ValueError("a source subject is required")
    limit = max(1, min(int(limit), 100))
    checkpoint = _checkpoint(chatbot_id, subject)
    cursor = int(checkpoint.last_change_id or 0)
    response = requests.post(
        f"{_gateway_url()}/tools/list_private_knowledge_changes",
        json={"cursor": cursor, "limit": limit, "subject": subject},
        timeout=timeout,
    )
    response.raise_for_status()
    envelope = response.json()
    if not isinstance(envelope, dict):
        raise TypeError("private knowledge change feed returned a non-object")
    payload = envelope.get("result", envelope)
    if not isinstance(payload, dict):
        raise TypeError("private knowledge change feed result is not an object")
    if payload.get("scope") != "private_self" or payload.get("subject") != subject:
        raise ValueError("private knowledge change feed scope or subject mismatch")
    changes = payload.get("changes")
    if not isinstance(changes, list):
        raise TypeError("private knowledge change feed has no changes list")
    next_cursor = int(payload.get("next_cursor", cursor))
    if next_cursor < cursor:
        raise ValueError("private knowledge change feed cursor moved backwards")

    applied = 0
    for change in changes:
        _apply_change(chatbot_id, subject, change)
        applied += 1

    now = datetime.now(UTC)
    PersonalKnowledgeSyncCheckpoint.objects.update(
        checkpoint.id,
        last_change_id=next_cursor,
        records_applied=int(checkpoint.records_applied or 0) + applied,
        status="idle" if not changes else "synced",
        last_error=None,
        last_synced_at=now,
    )
    return {
        "status": "synced",
        "chatbot_id": chatbot_id,
        "subject": subject,
        "cursor": next_cursor,
        "changes_applied": applied,
    }


@app.task(
    bind=True,
    name="projects.uwuchat.server.tasks.personal_knowledge_sync.sync_all_system_bots",
    max_retries=2,
    default_retry_delay=300,
    queue="sync",
)
def sync_all_system_bots(self) -> dict[str, Any]:
    """Synchronize only system bots with omnipotent knowledge enabled."""
    if not _enabled():
        return {"status": "disabled", "synced": 0}
    tenant_key = os.environ.get("CAPSIZE_KNOWLEDGE_SYNC_TENANT_KEY", "").strip()
    account_id_raw = os.environ.get("CAPSIZE_KNOWLEDGE_SYNC_ACCOUNT_ID", "").strip()
    if not tenant_key or not account_id_raw:
        return {
            "status": "configuration_required",
            "synced": 0,
            "required": [
                "CAPSIZE_KNOWLEDGE_SYNC_TENANT_KEY",
                "CAPSIZE_KNOWLEDGE_SYNC_ACCOUNT_ID",
            ],
        }
    try:
        account_id = int(account_id_raw)
    except ValueError:
        return {"status": "configuration_required", "synced": 0}
    if account_id < 1:
        return {"status": "configuration_required", "synced": 0}

    from airunner_engine.data.tenant import tenant_scope
    from airunner_engine.database.models.chatbot import Chatbot
    from airunner_engine.tasks.task_helpers import task_dek_scope

    with tenant_scope(tenant_key), task_dek_scope(tenant_key, account_id) as dek:
        if dek is None:
            return {"status": "skipped", "reason": "no_dek", "synced": 0}
        bots = Chatbot.objects.query().filter(
            Chatbot.is_system_bot.is_(True),
            Chatbot.omnipotent_knowledge.is_(True),
            Chatbot.deleted.is_(False),
        ).all()
        results = []
        for bot in bots:
            try:
                results.append(sync_private_self_knowledge(int(bot.id)))
            except Exception as exc:
                logger.exception("Private knowledge sync failed for chatbot %s", bot.id)
                results.append({"status": "error", "chatbot_id": bot.id, "error": str(exc)})
    return {"status": "synced", "synced": len(results), "results": results}


__all__ = ["sync_all_system_bots", "sync_private_self_knowledge"]
