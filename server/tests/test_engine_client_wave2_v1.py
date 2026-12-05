"""Wave-2 wire-shape tests for the typed engine client.

Pins the tool/dialogue/art-validate/backfill slices against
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


def test_dialogue_round_trip() -> None:
    """Dialogue posts v1 shape and reads ``text``."""
    client = CannedClient({"text": "hi", "finish_reason": "stop"})
    assert client.dialogue(prompt="hi") == {"text": "hi", "finish_reason": "stop"}
    assert client.seen["post"][0] == mod.PATH_DIALOGUE
    assert client.seen["post"][1]["prompt"] == "hi"
    assert shapes.dialogue_text({"text": "hi"}) == "hi"
    assert shapes.dialogue_text({}) == ""
    assert shapes.dialogue_text(None) == ""


def test_tool_execute_round_trip() -> None:
    """Tool execute posts v1 shape and normalizes."""
    raw = {
        "tools_executed": True,
        "clarification_note": None,
        "executed_categories": ["math"],
        "tool_results": ["calculator: 42"],
        "attempted_categories": ["math"],
    }
    client = CannedClient(raw)
    parsed = client.tool_execute("2+2", categories=["math"])
    assert parsed["tools_executed"] is True
    assert client.seen["post"][0] == mod.PATH_TOOLS_EXECUTE
    norm = shapes.tool_result(raw)
    assert norm["tool_results"] == ["calculator: 42"]
    assert shapes.tool_result({})["tools_executed"] is False
    assert shapes.tool_result(None) == {}
    cats = shapes.categories(
        {"categories": ["math"], "seeded_categories": ["math"]}
    )
    assert cats["seeded_categories"] == ["math"]
    assert shapes.categories(None)["categories"] == []


def test_tool_categories_round_trip() -> None:
    """Categories GET posts the v1 path and parses."""
    raw = {"categories": ["a"], "seeded_categories": ["a"]}
    client = CannedClient(raw)
    assert client.tool_categories() == raw
    assert client.seen["get"][0] == mod.PATH_TOOLS_CATEGORIES


def test_art_full_and_validate_round_trip() -> None:
    """Full generate sends checkpoint; validate posts v1."""
    client = CannedClient({"job_id": "j1"})
    assert client.art_generate_full("p", checkpoint="ckpt") == "j1"
    assert client.seen["post"] == (
        mod.PATH_ART_GENERATE,
        {
            "prompt": "p",
            "steps": 9,
            "cfg_scale": 0.0,
            "num_images": 1,
            "width": 1024,
            "height": 1024,
            "checkpoint": "ckpt",
        },
    )
    valid = CannedClient({"valid": True, "width": 8})
    out = valid.art_validate("eA==")
    assert out == {"valid": True, "width": 8}
    assert valid.seen["post"][0] == mod.PATH_ART_VALIDATE
    parsed = shapes.png_validate({"valid": True, "width": 8})
    assert parsed["valid"] is True
    assert shapes.png_validate(None)["valid"] is False
    assert shapes.png_validate({})["valid"] is False


def test_backfill_round_trip() -> None:
    """Backfill posts v1 shape and normalizes."""
    raw = {"status": "completed", "total_embedded": 3}
    client = CannedClient(raw)
    assert client.backfill_run(tenant_key="t1") == raw
    assert client.seen["post"][0] == mod.PATH_BACKFILL
    norm = shapes.backfill(raw)
    assert norm["total_embedded"] == 3
    assert shapes.backfill(None) == {}
    status = CannedClient({"cooldown_seconds": 60})
    assert status.backfill_status() == {"cooldown_seconds": 60}
    assert status.seen["get"][0] == mod.PATH_BACKFILL_STATUS


def test_backfill_vectors_round_trip() -> None:
    """Plain-delegate vectors post v1 shape and parse safely."""
    raw = {
        "status": "completed",
        "vectors": [[0.1, 0.2], [0.3, 0.4]],
        "ids": [7, 8],
        "cursor": 8,
        "total_embedded": 2,
        "tenant_key": "t1",
        "model": "intfloat/e5-large",
    }
    client = CannedClient(raw)
    assert client.backfill_vectors("t1", ["a", "b"], [7, 8]) == raw
    assert client.seen["post"][0] == mod.PATH_BACKFILL_VECTORS
    assert client.seen["post"][1] == {
        "texts": ["a", "b"],
        "scope": "all",
        "tenant_key": "t1",
        "ids": [7, 8],
    }
    norm = shapes.backfill_vectors(raw)
    assert norm["vectors"] == [[0.1, 0.2], [0.3, 0.4]]
    assert norm["ids"] == [7, 8]
    assert norm["cursor"] == 8
    assert norm["model"] == "intfloat/e5-large"
    # Sad/bad shapes: cooldown, garbage, and non-dict stay safe.
    assert shapes.backfill_vectors(None)["vectors"] == []
    assert shapes.backfill_vectors("nope")["vectors"] == []
    assert shapes.backfill_vectors({})["status"] == ""
    bad = shapes.backfill_vectors(
        {"status": "cooldown", "vectors": "nope", "ids": ["x"]}
    )
    assert bad["vectors"] == []
    assert bad["ids"] == []
    assert bad["cooldown_active"] is False


__all__ = [
    "test_art_full_and_validate_round_trip",
    "test_backfill_round_trip",
    "test_backfill_vectors_round_trip",
    "test_dialogue_round_trip",
    "test_tool_categories_round_trip",
    "test_tool_execute_round_trip",
]
