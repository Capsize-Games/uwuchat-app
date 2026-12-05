"""Login-triggered FHE embedding backfill recovery.

Wires the existing cursor-based backfill functions in
:mod:`airunner_engine.embedding_backfill` to the
``USER_LOGIN_COMPLETE`` signal so rows with NULL ``embedding_enc``
catch up automatically on next login.

Follows the same fire-and-forget pattern as
:mod:`projects.uwuchat.server.email.sync_engine`: dispatch to a
background thread via ``asyncio.to_thread`` so the login response is
never blocked.  A Redis-backed cooldown debounce prevents re-scanning
on every login, mirroring the ``indexing_recovery_checked_at`` column
pattern.

Cutover note (P3 wave 2, 2026-11-29): partial. The embedding
provider honours the typed engine client first (see
``embedding_provider._maybe_engine_provider``, opt-in
``UWUCHAT_ENGINE_BASE_URL``, default off). The backfill now
tries the typed ``POST /api/v1/llm/rag/backfill`` first; any
refusal falls back to the cursor-based
``airunner_engine.embedding_backfill`` with tenant/session
scoping, Redis cooldown, and signal mediator, which stay
for the fallback. Wave 1 (2026-11-29) verified the remainder
is not coverable yet: the engine backfill flips
``Document.indexed`` (engine-local RAG docs), not FHE
``embedding_enc`` on web tenant tables; the embeddings
provider covers live embed only, not cursor backfill; the
engine cooldown is per-process (60s), not Redis (30min); and
there is no web signal-bus surface (``SignalMediator`` is
shared with email sync). Deleting any of these needs a
covering surface first.

Plain-delegate cutover (2026-11-29, owner decision): with
``UWUCHAT_ENGINE_BASE_URL`` set, recovery instead calls
``POST /api/v1/llm/rag/backfill/vectors`` for plaintext
vectors and encrypts locally via the unchanged FHE path
(:mod:`airunner_engine.utils.crypto.fhe_helpers` +
``fhe_account_context``; DEK/FheKeyMaterial stay web-side).
Only the vector source changes. The legacy cursor path is
preserved as the fallback when the delegate is disabled or
refuses. ``airunner_engine.embedding_backfill`` is NOT
deleted in this change: ``memory_updater`` still imports
``compute_turn_embedding`` from it and the DB-backed slices
keep their coverage.
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

# ── Debounce (Redis-backed, matches indexing_recovery_checked_at) ───

_EMBEDDING_RECOVERY_COOLDOWN_SECONDS = 30 * 60  # 30 minutes
_REDIS_KEY_PREFIX = "embedding_recovery:"


def _recovery_redis():
    """DB 3 — general cache (same as email sync progress)."""
    from airunner_engine.tasks.redis_client import cache_redis

    return cache_redis()


def _recovery_key(account_id: int) -> str:
    return f"{_REDIS_KEY_PREFIX}{account_id}"


def _should_run(account_id: int) -> bool:
    """Return True if the cooldown has expired for *account_id*.

    A Redis key with TTL enforces the cooldown — if the key exists
    (has not expired), the cooldown is still active.  The key is set
    with the cooldown TTL when the backfill actually starts.
    """
    r = _recovery_redis()
    return r.get(_recovery_key(account_id)) is None


def _mark_running(account_id: int) -> None:
    """Set the cooldown key so concurrent/future calls see it."""
    r = _recovery_redis()
    r.setex(
        _recovery_key(account_id),
        _EMBEDDING_RECOVERY_COOLDOWN_SECONDS,
        "1",
    )


# ── Main recovery function ────────────────────────────────────────


def recover_pending_embeddings(
    account_id: int, tenant_key: str,
) -> None:
    """Fire-and-forget recovery: run the cursor-based backfill.

    Designed to run as a background thread after login.  Must never
    raise — all exceptions are caught, logged, and swallowed so login
    is never affected.

    1. Fast-exit: check for any NULL embedding_enc rows cheaply.
    2. Debounce: skip if cooldown has not elapsed (Redis TTL).
    3. Set up tenant scope with *tenant_key*.
    4. Call ``backfill_fact_embeddings`` and
       ``backfill_turn_embeddings`` (cursor-based, idempotent, safe
       to interrupt and re-run).
    """
    if not _exists_null_embeddings(tenant_key):
        logger.debug(
            "Embedding recovery: no NULL embedding_enc rows "
            "in tenant %s, skipping",
            tenant_key,
        )
        return

    if not _should_run(account_id):
        logger.debug(
            "Embedding recovery: cooldown active for account %d, "
            "skipping",
            account_id,
        )
        return

    if _delegate_backfill(account_id, tenant_key):
        _mark_running(account_id)
        return

    _mark_running(account_id)

    try:
        from airunner_engine.data.tenant import (
            set_tenant_key,
            reset_tenant_key,
        )
        from airunner_engine.embedding_backfill import (
            backfill_fact_embeddings,
            backfill_turn_embeddings,
        )
        from projects.uwuchat.server.embedding_provider import (
            get_embedding_provider,
        )

        tenant_token = set_tenant_key(tenant_key)
        try:
            provider = get_embedding_provider()

            fact_result = backfill_fact_embeddings(
                provider, batch_size=50,
            )
            turn_result = backfill_turn_embeddings(
                provider, batch_size=50,
            )

            total = (
                fact_result.get("total_embedded", 0)
                + turn_result.get("total_embedded", 0)
            )
            errors = (
                fact_result.get("errors", 0)
                + turn_result.get("errors", 0)
            )

            if total or errors:
                logger.info(
                    "Embedding recovery: account %d — "
                    "embedded=%d errors=%d",
                    account_id, total, errors,
                )
            else:
                logger.debug(
                    "Embedding recovery: account %d — "
                    "nothing to do",
                    account_id,
                )
        finally:
            reset_tenant_key(tenant_token)
    except Exception:
        logger.exception(
            "Embedding recovery failed for account %d",
            account_id,
        )


# ── Fast-exit: check for any NULL embedding_enc rows ──────────────


def _exists_null_embeddings(tenant_key: str) -> bool:
    """Return True if any table has rows with NULL embedding_enc.

    Uses column-only EXISTS subqueries — no full-row fetches.
    """
    from airunner_engine.data.tenant import (
        set_tenant_key,
        reset_tenant_key,
    )
    from airunner_engine.database.session import session_scope
    from sqlalchemy import func

    tenant_token = set_tenant_key(tenant_key)
    try:
        with session_scope() as session:
            from airunner_engine.database.models.knowledge_fact import (
                KnowledgeFact,
            )
            from airunner_engine.database.models.conversation_turn import (
                ConversationTurn,
            )

            fact_count = (
                session.query(func.count(KnowledgeFact.id))
                .filter(
                    KnowledgeFact.embedding_enc.is_(None),
                    KnowledgeFact.deleted == False,
                )
                .scalar()
            )
            turn_count = (
                session.query(func.count(ConversationTurn.id))
                .filter(
                    ConversationTurn.embedding_enc.is_(None),
                    ConversationTurn.deleted == False,
                )
                .scalar()
            )

            total = (fact_count or 0) + (turn_count or 0)
            return total > 0
    finally:
        reset_tenant_key(tenant_token)


def _delegate_backfill(account_id: int, tenant_key: str) -> bool:
    """Backfill via engine vectors + local FHE encrypt; False = legacy.

    Plain delegate (opt-in via ``UWUCHAT_ENGINE_BASE_URL``): the
    engine returns plaintext vectors for this tenant's NULL
    ``embedding_enc`` rows; encryption uses the unchanged local
    path (``l2_normalize`` + ``encrypt_embedding`` under
    ``get_or_create_public_context``). Any refusal — disabled,
    no provider, cooldown, or vector mismatch — returns False so
    the caller runs the legacy cursor path (idempotent; rows
    already written here are skipped there).
    """
    try:
        from projects.uwuchat.server.engine_client.dialogue import (
            engine_dialogue_enabled,
        )

        if not engine_dialogue_enabled():
            return False
        total, errors = _delegate_rows(account_id, tenant_key)
        if total or errors:
            logger.info(
                "Embedding recovery: account %d — "
                "delegate embedded=%d errors=%d",
                account_id, total, errors,
            )
        return True
    except Exception:
        logger.exception(
            "Embedding recovery: delegate path fell back "
            "for account %d", account_id,
        )
        return False


def _delegate_rows(account_id: int, tenant_key: str) -> tuple[int, int]:
    """Encrypt engine vectors for NULL rows; ``(total, errors)``.

    Raises on any delegate refusal; the caller maps that to the
    legacy fallback. Cursor loops (``id > last_id``, ordered by
    id) mirror ``airunner_engine.embedding_backfill``; batch
    size 50 stays within the engine's 64-text bound.
    """
    from airunner_engine.data.tenant import (
        reset_tenant_key,
        set_tenant_key,
    )
    from airunner_engine.database.session import session_scope
    from airunner_engine.database.models.conversation_turn import (
        ConversationTurn,
    )
    from airunner_engine.database.models.knowledge_fact import (
        KnowledgeFact,
    )
    from airunner_engine.utils.crypto.fhe_account_context import (
        get_or_create_public_context,
    )
    from airunner_engine.utils.crypto.fhe_helpers import (
        encrypt_embedding,
        l2_normalize,
    )
    from projects.uwuchat.server.engine_client.embeddings import (
        fetch_engine_vectors,
    )

    tenant_token = set_tenant_key(tenant_key)
    try:
        public_ctx = get_or_create_public_context(account_id)
        total = 0
        errors = 0
        for model, text_attr in (
            (KnowledgeFact, "fact_text"),
            (ConversationTurn, "content"),
        ):
            last_id = 0
            while True:
                with session_scope() as session:
                    batch = (
                        session.query(model)
                        .filter(
                            model.id > last_id,
                            model.embedding_enc.is_(None),
                            model.deleted.is_(False),
                        )
                        .order_by(model.id)
                        .limit(50)
                        .all()
                    )
                    if not batch:
                        break
                    last_id = max(row.id for row in batch)
                    texts = [
                        str(getattr(row, text_attr)) for row in batch
                    ]
                    ids = [row.id for row in batch]
                    fetched = fetch_engine_vectors(
                        tenant_key=tenant_key,
                        texts=texts,
                        ids=ids,
                    )
                    if fetched is None:
                        raise RuntimeError(
                            "engine delegate refused batch"
                        )
                    vectors = fetched.get("vectors") or []
                    if len(vectors) != len(batch):
                        raise RuntimeError(
                            "engine vector count mismatch"
                        )
                    for row, vector in zip(batch, vectors):
                        try:
                            normalized = l2_normalize(vector)
                            row.embedding_enc = encrypt_embedding(
                                normalized, public_ctx
                            )
                            total += 1
                        except Exception as exc:
                            logger.warning(
                                "Delegate encrypt failed for row %d: %s",
                                row.id, exc,
                            )
                            errors += 1
                    session.flush()
        return total, errors
    finally:
        reset_tenant_key(tenant_token)


# ── Signal handler ────────────────────────────────────────────────


def _on_user_login_complete(data: dict) -> None:
    """Handle USER_LOGIN_COMPLETE: dispatch embedding backfill.

    This handler is registered by ``register_signals`` and fires
    synchronously via ``SignalMediator`` from the login endpoint.
    The actual recovery work is dispatched to a background thread
    via ``asyncio.to_thread`` so it never blocks the login response.
    """
    account_id = data.get("account_id")
    tenant_key = data.get("tenant_key")
    if not account_id or not tenant_key:
        return

    import asyncio

    asyncio.ensure_future(
        asyncio.to_thread(
            recover_pending_embeddings,
            account_id,
            tenant_key,
        ),
    )


# ── Signal registration ───────────────────────────────────────────


def register_signals() -> None:
    """Register the embedding-recovery handler for login events."""
    from airunner_engine.contract_enums import SignalCode
    from airunner_engine.utils.application.signal_mediator import (
        SignalMediator,
    )

    SignalMediator().register(
        SignalCode.USER_LOGIN_COMPLETE,
        _on_user_login_complete,
    )


__all__ = [
    "recover_pending_embeddings",
    "register_signals",
]
