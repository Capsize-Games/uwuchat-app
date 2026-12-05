"""Checkpoint list/version/serde wire-shape tests (additive v1).

Canned-transport pins without network. Happy, sad, and bad
inputs are covered; the wrappers stay opt-in (empty environ
returns None with no network).
"""

from __future__ import annotations

from typing import Any

from projects.uwuchat.server import engine_client as package
from projects.uwuchat.server.engine_client import checkpoint
from projects.uwuchat.server.engine_client import client as mod
from projects.uwuchat.server.engine_client import shapes


class CannedClient(mod.EngineClient):
    """EngineClient with scripted transport (no network)."""

    def __init__(self, canned: Any) -> None:
        super().__init__("http://engine.invalid")
        self._canned = canned
        self.seen: dict[str, Any] = {}

    def _post(self, path: str, payload: dict[str, Any]) -> Any:
        self.seen["post"] = (path, payload)
        return self._canned


def test_list_posts_thread_filters() -> None:
    """List posts prefix/limit and normalizes items."""
    raw = {
        "checkpoints": [
            {
                "thread_id": "conv-1",
                "checkpoint_id": "ck-2",
                "checkpoint": {"v": 1},
                "metadata": {"step": 2},
                "version_count": 2,
            },
            "garbage",
        ],
        "total": 1,
    }
    client = CannedClient(raw)
    parsed = client.checkpoint_list(thread_prefix="conv-", limit=10)
    assert parsed["total"] == 1
    assert client.seen["post"][0] == mod.PATH_CHECKPOINT_LIST
    assert client.seen["post"][1]["thread_prefix"] == "conv-"
    assert client.seen["post"][1]["limit"] == 10
    norm = shapes.checkpoint_list(raw)
    assert len(norm["checkpoints"]) == 1
    assert norm["checkpoints"][0]["version_count"] == 2
    assert shapes.checkpoint_list(None)["total"] == 0
    exact = CannedClient(raw)
    exact.checkpoint_list(thread_id="conv-1")
    assert exact.seen["post"][1]["thread_id"] == "conv-1"


def test_versions_posts_thread_and_normalizes() -> None:
    """Versions post the thread id; garbage entries dropped."""
    raw = {
        "thread_id": "conv-1",
        "exists": True,
        "versions": [
            {"checkpoint_id": "ck-1", "checkpoint": {"n": 1}},
            "garbage",
        ],
        "count": 1,
    }
    client = CannedClient(raw)
    parsed = client.checkpoint_versions("conv-1")
    assert parsed["exists"] is True
    assert client.seen["post"][0] == mod.PATH_CHECKPOINT_VERSIONS
    assert client.seen["post"][1]["thread_id"] == "conv-1"
    norm = shapes.checkpoint_versions(raw)
    assert len(norm["versions"]) == 1
    assert norm["versions"][0]["checkpoint_id"] == "ck-1"
    assert shapes.checkpoint_versions(None)["exists"] is False


def test_serde_posts_message_lists() -> None:
    """Serde methods post the messages list verbatim."""
    minimal = [{"type": "human", "content": "hi"}]
    canonical = [
        {"type": "human", "data": {"content": "hi", "type": "human"}}
    ]
    ser = CannedClient({"messages": canonical})
    out = ser.checkpoint_messages_serialize(minimal)
    assert out["messages"] == canonical
    assert ser.seen["post"][0] == mod.PATH_CHECKPOINT_SERDE
    assert ser.seen["post"][1]["messages"] == minimal
    de = CannedClient({"messages": minimal})
    assert de.checkpoint_messages_deserialize(
        canonical
    )["messages"] == minimal
    assert de.seen["post"][0] == mod.PATH_CHECKPOINT_DESERDE
    assert shapes.checkpoint_messages({"messages": minimal}) == {
        "messages": minimal
    }
    assert shapes.checkpoint_messages(None)["messages"] == []


def test_new_wrappers_stay_opt_in() -> None:
    """Empty environ disables the new wrappers (no network)."""
    assert checkpoint.try_engine_checkpoint_list(environ={}) is None
    assert checkpoint.try_engine_checkpoint_versions(
        "t", environ={}
    ) is None
    assert checkpoint.try_engine_checkpoint_messages_serialize(
        [], environ={}
    ) is None
    assert checkpoint.try_engine_checkpoint_messages_deserialize(
        [], environ={}
    ) is None
    assert package.try_engine_checkpoint_list(environ={}) is None
    assert package.try_engine_checkpoint_versions(
        "t", environ={}
    ) is None


def test_new_paths_match_contract_v1() -> None:
    """New client paths equal the engine v1 route table."""
    assert mod.PATH_CHECKPOINT_LIST == "/api/v1/llm/checkpoint/list"
    assert (
        mod.PATH_CHECKPOINT_VERSIONS
        == "/api/v1/llm/checkpoint/versions"
    )
    assert (
        mod.PATH_CHECKPOINT_SERDE
        == "/api/v1/llm/checkpoint/messages/serialize"
    )
    assert (
        mod.PATH_CHECKPOINT_DESERDE
        == "/api/v1/llm/checkpoint/messages/deserialize"
    )


__all__ = [
    "test_list_posts_thread_filters",
    "test_new_paths_match_contract_v1",
    "test_new_wrappers_stay_opt_in",
    "test_serde_posts_message_lists",
    "test_versions_posts_thread_and_normalizes",
]
