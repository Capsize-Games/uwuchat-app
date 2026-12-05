"""Focused tests for the uwuchat control-plane event adapter."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from projects.uwuchat.server.plane_events import (
    AGENT,
    append_event,
    build_event,
    emit,
    read_events,
    redact,
)


class PlaneEventTests(unittest.TestCase):
    def test_agent_is_fixed_to_uwuchat(self) -> None:
        event = build_event(host="h1", kind="tool", summary="s")
        self.assertEqual(event["agent"], AGENT)
        self.assertEqual(AGENT, "uwuchat")
        self.assertTrue(event["redacted"])

    def test_redact_secrets_and_ips(self) -> None:
        out = redact("token sk-abcdefgh1234 at 192.168.1.20 ok")
        self.assertNotIn("sk-abcdefgh1234", out)
        self.assertNotIn("192.168.1.20", out)
        self.assertIn("[REDACTED]", out)
        self.assertIn("[IP-REDACTED]", out)

    def test_build_event_bounds(self) -> None:
        with self.assertRaises(ValueError):
            build_event(host="h", kind="fly", summary="s")
        with self.assertRaises(ValueError):
            build_event(host="", kind="tool", summary="s")
        with self.assertRaises(ValueError):
            build_event(host="h", kind="tool", summary="x" * 2001)
        with self.assertRaises(ValueError):
            build_event(host="h", kind="cost", summary="s",
                        cost_micros=-1)

    def test_append_read_roundtrip_is_newest_first(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "events.jsonl"
            self.assertEqual(read_events(path), [])
            append_event(path, build_event(host="h", kind="action",
                                           summary="first"))
            append_event(path, build_event(host="h", kind="action",
                                           summary="second"))
            rows = read_events(path)
            self.assertEqual(
                [r["summary"] for r in rows], ["second", "first"]
            )
            self.assertEqual(
                oct(path.stat().st_mode & 0o777), "0o600"
            )
            self.assertEqual(len(json.loads(
                path.read_text().splitlines()[0])), 11)

    def test_emit_never_raises_and_writes(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "events.jsonl"
            emit("gate", "worker kill abc: cancelled", path=path)
            self.assertEqual(len(read_events(path)), 1)
            emit("tool", "s", path=Path(tmp))
            emit("nope", "s", path=path)


if __name__ == "__main__":
    unittest.main()
