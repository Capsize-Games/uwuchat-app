from contextlib import contextmanager
from types import SimpleNamespace

import pytest

from projects.uwuchat.server.tasks import personal_knowledge_sync as sync


def _change(*, status="observed", action="updated", scope="private_self"):
    return {
        "change_id": 3,
        "action": action,
        "record": {
            "id": "record:1",
            "scope": scope,
            "subject": "person:joe",
            "status": status,
            "content": "I keep a local knowledge system.",
            "confidence": 0.9,
        },
    }


def test_render_fact_keeps_non_observed_status_visible():
    assert sync._render_fact(_change(status="observed")["record"]) == (
        "I keep a local knowledge system."
    )
    assert sync._render_fact(_change(status="hypothesis")["record"]).startswith(
        "[Hypothesis; unconfirmed]"
    )


def test_validate_change_rejects_scope_escape():
    with pytest.raises(ValueError, match="non-private-self"):
        sync._validate_change(_change(scope="private_creation"), "person:joe")


def test_apply_change_source_keys_facts_and_preserves_derived_qualification(monkeypatch):
    added = []

    class Query:
        def filter(self, *args):
            return self

        def first(self):
            return None

    class Transaction:
        def query(self, *args):
            return Query()

        def add(self, row):
            added.append(row)

    @contextmanager
    def transaction():
        yield Transaction()

    monkeypatch.setattr(sync.KnowledgeFact.objects, "transaction", transaction)
    sync._apply_change(12, "person:joe", _change(status="derived", action="created"))

    assert len(added) == 1
    assert added[0].chatbot_id == 12
    assert added[0].subject == "user"
    assert added[0].data_source == "capsize_knowledge"
    assert added[0].source_url == "capsize-knowledge://record/record:1"
    assert added[0].fact_text.startswith("[Derived from recorded activity;")


def test_apply_change_soft_deletes_source_keyed_retraction(monkeypatch):
    row = SimpleNamespace(deleted=False, updated_at=None)

    class Query:
        def filter(self, *args):
            return self

        def first(self):
            return row

    class Transaction:
        def query(self, *args):
            return Query()

    @contextmanager
    def transaction():
        yield Transaction()

    monkeypatch.setattr(sync.KnowledgeFact.objects, "transaction", transaction)
    sync._apply_change(
        12,
        "person:joe",
        _change(status="retracted", action="retracted"),
    )

    assert row.deleted is True
    assert row.updated_at is not None


def test_sync_applies_page_then_advances_durable_cursor(monkeypatch):
    monkeypatch.setenv("CAPSIZE_KNOWLEDGE_ENABLE_MEMORY_SYNC", "1")
    checkpoint = SimpleNamespace(id=7, last_change_id=2, records_applied=4)
    applied = []
    updated = {}

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"result": {
                "scope": "private_self",
                "subject": "person:joe",
                "changes": [_change()],
                "next_cursor": 3,
            }}

    seen = {}

    def post(url, **kwargs):
        seen.update(url=url, payload=kwargs["json"])
        return Response()

    monkeypatch.setattr(sync.requests, "post", post)
    monkeypatch.setattr(sync, "_checkpoint", lambda *_: checkpoint)
    monkeypatch.setattr(sync, "_apply_change", lambda *args: applied.append(args))
    monkeypatch.setattr(
        sync.PersonalKnowledgeSyncCheckpoint.objects,
        "update",
        lambda pk, **kwargs: updated.update(pk=pk, **kwargs) or True,
    )

    result = sync.sync_private_self_knowledge(12)

    assert result["cursor"] == 3
    assert result["changes_applied"] == 1
    assert seen["payload"] == {"cursor": 2, "limit": 100, "subject": "person:joe"}
    assert applied[0][0] == 12
    assert updated["pk"] == 7
    assert updated["last_change_id"] == 3
    assert updated["records_applied"] == 5


def test_sync_does_not_advance_cursor_when_apply_fails(monkeypatch):
    monkeypatch.setenv("CAPSIZE_KNOWLEDGE_ENABLE_MEMORY_SYNC", "1")
    checkpoint = SimpleNamespace(id=7, last_change_id=2, records_applied=4)
    updated = []

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"result": {
                "scope": "private_self",
                "subject": "person:joe",
                "changes": [_change()],
                "next_cursor": 3,
            }}

    monkeypatch.setattr(sync.requests, "post", lambda *args, **kwargs: Response())
    monkeypatch.setattr(sync, "_checkpoint", lambda *_: checkpoint)
    monkeypatch.setattr(
        sync, "_apply_change", lambda *args: (_ for _ in ()).throw(RuntimeError("no write")),
    )
    monkeypatch.setattr(
        sync.PersonalKnowledgeSyncCheckpoint.objects,
        "update",
        lambda *args, **kwargs: updated.append((args, kwargs)),
    )

    with pytest.raises(RuntimeError, match="no write"):
        sync.sync_private_self_knowledge(12)

    assert updated == []


def test_scheduled_sync_requires_explicit_tenant_and_account(monkeypatch):
    monkeypatch.setenv("CAPSIZE_KNOWLEDGE_ENABLE_MEMORY_SYNC", "1")
    monkeypatch.delenv("CAPSIZE_KNOWLEDGE_SYNC_TENANT_KEY", raising=False)
    monkeypatch.delenv("CAPSIZE_KNOWLEDGE_SYNC_ACCOUNT_ID", raising=False)

    result = sync.sync_all_system_bots.run()

    assert result["status"] == "configuration_required"
    assert result["synced"] == 0
