"""World-tick scheduling wire tests (no network).

Canned-transport checks for the additive world-tick surface:
payload paths, non-default fields, and shape parsing with
garbage tolerance. Happy, sad, and bad inputs covered.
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

    def _get(self, path: str) -> Any:
        """Record and return the canned payload."""
        self.seen["get"] = path
        return self._canned


def test_tick_posts_v1_path_and_parses() -> None:
    """Tick posts tier context and parses per-bot results."""
    raw = {
        "tick": 3,
        "clock_seconds": 900.0,
        "num_bots": 2,
        "num_ticked": 1,
        "results": [
            {"chatbot_id": 7, "tier": "active", "ticked": True},
            {
                "chatbot_id": 9,
                "tier": "frozen",
                "ticked": False,
                "skipped_reason": "frozen",
            },
        ],
    }
    client = CannedClient(raw)
    out = client.world_tick(
        [{"chatbot_id": 7, "tier": "active"}], tick_seconds=300.0
    )
    assert out == raw
    path, payload = client.seen["post"]
    assert path == mod.PATH_WORLD_TICK
    assert payload == {
        "chatbots": [{"chatbot_id": 7, "tier": "active"}],
        "tick_seconds": 300.0,
    }
    norm = shapes.world_tick(raw)
    assert norm["tick"] == 3
    assert norm["num_ticked"] == 1
    assert norm["results"][0]["ticked"] is True
    assert norm["results"][1]["skipped_reason"] == "frozen"
    assert shapes.world_tick(None)["tick"] == 0
    assert shapes.world_tick({})["results"] == []


def test_tick_default_payload() -> None:
    """A bare tick sends an empty bot list without seconds."""
    client = CannedClient({})
    client.world_tick()
    path, payload = client.seen["post"]
    assert path == mod.PATH_WORLD_TICK
    assert payload == {"chatbots": []}


def test_status_gets_v1_path_and_parses() -> None:
    """Status GETs the v1 path and parses tiers/last ticks."""
    raw = {
        "tick": 5,
        "clock_seconds": 1500.0,
        "num_scheduled": 2,
        "tiers": {"active": 2, "frozen": 0},
        "last_tick_by_bot": {"7": 300.0},
    }
    client = CannedClient(raw)
    out = client.world_status()
    assert out == raw
    assert client.seen["get"] == mod.PATH_WORLD_STATUS
    norm = shapes.world_status(raw)
    assert norm["tiers"] == {"active": 2, "frozen": 0}
    assert norm["last_tick_by_bot"] == {"7": 300.0}
    assert shapes.world_status(None)["num_scheduled"] == 0
    assert shapes.world_status("junk")["tiers"] == {}


def test_schedule_posts_and_parses() -> None:
    """Schedule posts id/tier and parses the registry entry."""
    raw = {
        "schedule_id": "s-1",
        "chatbot_id": 3,
        "tier": "quiet",
        "interval_seconds": 21600.0,
    }
    client = CannedClient(raw)
    out = client.world_schedule(
        3, tier="quiet", schedule_id="s-1"
    )
    assert out == raw
    path, payload = client.seen["post"]
    assert path == mod.PATH_WORLD_SCHEDULE
    assert payload == {
        "chatbot_id": 3,
        "tier": "quiet",
        "schedule_id": "s-1",
    }
    norm = shapes.world_schedule(raw)
    assert norm["schedule_id"] == "s-1"
    assert norm["interval_seconds"] == 21600.0
    assert shapes.world_schedule(None)["schedule_id"] == ""
    assert shapes.world_schedule({})["tier"] == ""


def test_shapes_tolerate_garbage_rows() -> None:
    """Non-dict rows and bad numbers never crash the parses."""
    raw = {
        "tick": "4",
        "results": ["junk", {"chatbot_id": "8", "tier": 7}],
    }
    norm = shapes.world_tick(raw)
    assert norm["tick"] == 4
    assert norm["results"] == [
        {
            "chatbot_id": 8,
            "tier": "7",
            "ticked": False,
            "skipped_reason": None,
        }
    ]
    bad = {"tiers": {"active": "lots"}, "last_tick_by_bot": {"7": "x"}}
    assert shapes.world_status(bad)["tiers"] == {}
    assert shapes.world_status(bad)["last_tick_by_bot"] == {}


def test_wrappers_stay_opt_in() -> None:
    """Empty environ keeps every world wrapper off (None)."""
    from projects.uwuchat.server.engine_client import world

    assert world.try_engine_world_tick(environ={}) is None
    assert world.try_engine_world_status(environ={}) is None
    assert world.try_engine_world_schedule(7, environ={}) is None
