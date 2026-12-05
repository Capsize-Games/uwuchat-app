"""Wave-3 wire-shape tests for the typed engine client.

Pins the checkpoint/turn-bridge/classify slices against
engine contract v1 without touching the network: a
canned-transport client feeds each method the exact v1
payload (plus garbage variants). Happy, sad, and bad inputs
are covered.
"""

from __future__ import annotations

from typing import Any

from projects.uwuchat.server.engine_client import client as mod
from projects.uwuchat.server.engine_client import shapes


class CannedClient(mod.EngineClient):
    """EngineClient with scripted transport (no network)."""

    def __init__(self, canned: Any) -> None:
        """Bind canned payloads for every transport."""
        super().__init__("http://engine.invalid")
        self._canned = canned
        self.seen: dict[str, Any] = {}

    def _post(self, path: str, payload: dict[str, Any]) -> Any:
        """Record and return the canned payload."""
        self.seen["post"] = (path, payload)
        return self._canned

    def _get(self, path: str, params: Any = None) -> Any:
        """Record and return the canned payload."""
        self.seen["get"] = (path, params)
        return self._canned

    def _delete(self, path: str) -> Any:
        """Record and return the canned payload."""
        self.seen["delete"] = (path, None)
        return self._canned


def test_checkpoint_round_trip() -> None:
    """Checkpoint save/load/delete post the v1 paths."""
    saved = CannedClient({"saved": True, "checkpoint_id": "ck-1"})
    assert saved.checkpoint_save("t-1", {"v": 1}) == {
        "saved": True,
        "checkpoint_id": "ck-1",
    }
    assert saved.seen["post"][0] == mod.PATH_CHECKPOINT_SAVE
    assert saved.seen["post"][1]["thread_id"] == "t-1"
    loaded = CannedClient({"exists": True, "checkpoint": {"v": 1}})
    assert loaded.checkpoint_load("t-1")["exists"] is True
    assert loaded.seen["get"][0] == mod.PATH_CHECKPOINT_LOAD
    cleared = CannedClient({"deleted": True})
    assert cleared.checkpoint_clear("t-1") == {"deleted": True}
    assert cleared.seen["delete"][0] == "/api/v1/llm/checkpoint/t-1"
    assert shapes.checkpoint_save({"saved": True})["saved"] is True
    assert shapes.checkpoint_save(None)["saved"] is False
    assert shapes.checkpoint_load({"exists": True})["exists"] is True
    assert shapes.checkpoint_load(None)["exists"] is False
    assert shapes.checkpoint_clear({"deleted": True})["deleted"] is True
    assert shapes.checkpoint_clear(None)["deleted"] is False


def test_turn_round_trip() -> None:
    """Turn accumulate posts; retrieve normalizes results."""
    raw = {
        "turn_id": "turn-1",
        "thread_key": "t-1",
        "total_turns": 2,
        "accumulated_context": "user: hi",
    }
    client = CannedClient(raw)
    assert client.turn_accumulate("user", "hi") == raw
    assert client.seen["post"][0] == mod.PATH_TURNS_ACCUMULATE
    assert client.seen["post"][1]["content"] == "hi"
    norm = shapes.turn_accumulate(raw)
    assert norm["total_turns"] == 2
    assert shapes.turn_accumulate(None)["turn_id"] == ""
    ranked = {
        "results": [
            {"turn_id": "t", "role": "user",
             "content": "dentist", "score": 0.7},
            "garbage",
        ],
        "total_turns": 2,
        "thread_key": "t-1",
    }
    retrieved = CannedClient(ranked).turn_retrieve("dentist")
    assert retrieved["results"][0]["score"] == 0.7
    parsed = shapes.turn_retrieve(ranked)
    assert len(parsed["results"]) == 1
    assert parsed["results"][0]["content"] == "dentist"
    assert shapes.turn_retrieve(None)["results"] == []


def test_classify_round_trip() -> None:
    """Classify posts the v1 path and normalizes scores."""
    raw = {
        "categories": ["math"],
        "primary": "math",
        "scores": {"math": 2.0},
        "seeded_categories": ["math", "search", "system"],
    }
    client = CannedClient(raw)
    assert client.tool_classify("2+2") == raw
    assert client.seen["post"][0] == mod.PATH_TOOLS_CLASSIFY
    assert client.seen["post"][1]["prompt"] == "2+2"
    norm = shapes.tool_classify(raw)
    assert norm["categories"] == ["math"]
    assert norm["primary"] == "math"
    assert norm["scores"] == {"math": 2.0}
    assert shapes.tool_classify(None)["categories"] == []
    empty = shapes.tool_classify({})
    assert empty["categories"] == []


__all__ = [
    "test_checkpoint_round_trip",
    "test_classify_round_trip",
    "test_turn_round_trip",
]
