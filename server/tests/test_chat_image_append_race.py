"""Lost-update race: concurrent image appends keep every entry.

Issue #312: ``_store`` appended the generated-image thread entry via
read-modify-write, so two concurrent ``generate_chat_image`` calls in
one conversation could lose one entry. The append now reloads under
the conversation's write lock before writing, and honors
``update()``'s return value.
"""

from __future__ import annotations

import threading
import time
from types import SimpleNamespace
from typing import Any

import pytest


class _BlindStore:
    """In-memory store with blind-write update semantics.

    Mirrors ``RealBaseManager``: ``get()`` returns a detached copy
    and ``update()`` overwrites the whole value. The small commit
    delay widens the race window so the pre-fix code drops entries
    reliably under the hammer test.
    """

    def __init__(self) -> None:
        """Initialize one empty store."""
        self._values: dict[int, Any] = {}
        self._guard = threading.Lock()
        self.update_results: list[bool] = []

    def seed(self, conversation_id: int, value: list) -> None:
        """Set the stored value for *conversation_id*."""
        with self._guard:
            self._values[conversation_id] = list(value)

    def corrupt(self, conversation_id: int, value: Any) -> None:
        """Set a non-list stored value for *conversation_id*."""
        with self._guard:
            self._values[conversation_id] = value

    def snapshot(self, conversation_id: int) -> list:
        """Return a copy of the stored value."""
        with self._guard:
            return list(self._values.get(conversation_id, []))

    def get(self, pk: int) -> Any:
        """Return a detached copy, or None when missing."""
        with self._guard:
            if pk not in self._values:
                return None
            value = self._values[pk]
            if isinstance(value, list):
                value = list(value)
            return SimpleNamespace(id=pk, value=value)

    def update(self, pk: int | None = None, **kwargs: Any) -> bool:
        """Blindly overwrite the stored value; return success."""
        time.sleep(0.002)
        with self._guard:
            if pk is None or pk not in self._values:
                return False
            self._values[pk] = list(kwargs.get("value", []))
            self.update_results.append(True)
            return True


def _fake_conversation(
    monkeypatch: pytest.MonkeyPatch, store: _BlindStore
) -> None:
    """Point the Conversation model at the in-memory store."""

    class _FakeManager:
        objects = store

    import airunner_engine.database.models.conversation as conv_mod

    monkeypatch.setattr(conv_mod, "Conversation", _FakeManager)


def _entry(tag: str) -> dict[str, Any]:
    """Build one image entry with a distinct image id."""
    from projects.uwuchat.server.tools.image_tools._store import (
        image_entry,
    )

    return image_entry("20240101", f"{tag}.png", "a prompt", 64, 64)


class TestConcurrentImageAppends:
    """Concurrent appends in one conversation keep every entry."""

    def test_hammer_keeps_every_entry(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Twelve threads appending at once lose nothing."""
        from projects.uwuchat.server.tools.image_tools._store import (
            append_image_entry,
        )

        store = _BlindStore()
        store.seed(11, [{"role": "user", "content": "hi"}])
        _fake_conversation(monkeypatch, store)
        barrier = threading.Barrier(12)
        outcomes: list[bool] = []
        guard = threading.Lock()

        def _worker(worker_id: int) -> None:
            barrier.wait(timeout=30)
            for i in range(5):
                ok = append_image_entry(
                    11, _entry(f"w{worker_id}-{i}")
                )
                with guard:
                    outcomes.append(ok)

        threads = [
            threading.Thread(target=_worker, args=(n,))
            for n in range(12)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=120)
        assert not any(t.is_alive() for t in threads)
        assert outcomes == [True] * 60
        stored = store.snapshot(11)
        assert len(stored) == 61
        ids = {
            e["generated_image_id"]
            for e in stored
            if isinstance(e, dict) and "generated_image_id" in e
        }
        assert len(ids) == 60

    def test_retry_of_same_entry_appends_once(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A retried entry is still deduplicated, not duplicated."""
        from projects.uwuchat.server.tools.image_tools._store import (
            append_image_entry,
        )

        store = _BlindStore()
        store.seed(11, [])
        _fake_conversation(monkeypatch, store)
        entry = _entry("once")
        assert append_image_entry(11, entry) is True
        assert append_image_entry(11, entry) is True
        assert store.snapshot(11) == [entry]


class TestHonoredImageWrites:
    """Image-append failures surface instead of silently dropping."""

    def test_failed_update_returns_false(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """``update()`` False means the entry did not land."""
        from projects.uwuchat.server.tools.image_tools._store import (
            append_image_entry,
        )

        store = _BlindStore()
        _fake_conversation(monkeypatch, store)
        assert append_image_entry(11, _entry("x")) is False

    def test_non_list_value_returns_false(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A non-list value cannot be appended to."""
        from projects.uwuchat.server.tools.image_tools._store import (
            append_image_entry,
        )

        store = _BlindStore()
        store.corrupt(11, "not-a-list")
        _fake_conversation(monkeypatch, store)
        assert append_image_entry(11, _entry("x")) is False
