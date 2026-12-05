"""Streaming PII restore wire tests (no network).

Canned-transport checks for the additive streaming PII surface:
payload paths, shape parsing with garbage tolerance, and the
opt-in fallback. Happy, sad, and bad inputs covered.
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


def test_stream_pii_posts_v1_path_and_parses() -> None:
    """Chunks plus vault post to the v1 path and parse out."""
    raw = {"chunks": ["Hello Alice, welcome!"], "restored": 1}
    client = CannedClient(raw)
    out = client.stream_pii(
        ["Hello [PERSON_1], welcome!"], {"[PERSON_1]": "Alice"}
    )
    assert out == raw
    path, payload = client.seen["post"]
    assert path == mod.PATH_STREAM_PII
    assert payload == {
        "chunks": ["Hello [PERSON_1], welcome!"],
        "vault": {"[PERSON_1]": "Alice"},
    }
    norm = shapes.stream_pii(raw)
    assert norm == {"chunks": ["Hello Alice, welcome!"], "restored": 1}
    assert shapes.stream_pii(None) == {"chunks": [], "restored": 0}
    assert shapes.stream_pii({}) == {"chunks": [], "restored": 0}


def test_stream_pii_default_payload() -> None:
    """A bare call sends an empty chunk list and vault."""
    client = CannedClient({})
    client.stream_pii()
    path, payload = client.seen["post"]
    assert path == mod.PATH_STREAM_PII
    assert payload == {"chunks": [], "vault": {}}


def test_shapes_tolerate_garbage_rows() -> None:
    """Non-string chunks and bad counts never crash the parse."""
    raw = {
        "chunks": ["ok", 7, None, "done"],
        "restored": "lots",
    }
    norm = shapes.stream_pii(raw)
    assert norm == {"chunks": ["ok", "done"], "restored": 0}
    assert shapes.stream_pii("junk") == {"chunks": [], "restored": 0}
    assert shapes.stream_pii({"chunks": "no"}) == {
        "chunks": [],
        "restored": 0,
    }


def test_wrappers_stay_opt_in() -> None:
    """Empty environ keeps the stream PII wrapper off (None)."""
    from projects.uwuchat.server.engine_client import stream_pii

    assert stream_pii.try_engine_stream_pii(environ={}) is None
    assert (
        stream_pii.try_engine_stream_pii(
            ["hi"], {"[A_1]": "x"}, environ={}
        )
        is None
    )
