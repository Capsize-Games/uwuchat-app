"""UwUChat emit-only adapter for the unified control plane (v1).

Native implementation of the fleet event schema, fixed to
``agent="uwuchat"`` so one tenant cannot spoof another agent's
identity. Events are validated, secret/IPv4-redacted, and
byte-bounded at the source; the append path is multi-process safe
(Celery workers share this filesystem, unlike the Redis-backed
``headlesscode_event_store`` outbox, which exists because browser
delivery needs a live forwarder — the fleet feed's single reader
needs no forwarder, so a private JSONL file is the smaller seam).

``emit`` never raises: telemetry must not break billing, routing,
or supervision paths. Command execution (pause/resume/kill) lives
in ``plane_worker_commands``; this module only records outcomes.
"""
from __future__ import annotations

import json
import os
import re
import time
import uuid
from pathlib import Path

SCHEMA_VERSION = 1
AGENT = "uwuchat"
KINDS = frozenset(
    {"action", "decision", "tool", "prompt", "cost", "gate", "security"}
)
MAX_LINE_BYTES = 16 * 1024
ENV_PATH_OVERRIDE = "UWUCHAT_PLANE_EVENTS_PATH"
ENV_HOST_OVERRIDE = "UWUCHAT_PLANE_HOST"
DEFAULT_HOST = "uwuchat"

_SECRET_RES = (
    re.compile(r"sk-[A-Za-z0-9_-]{8,}"),
    re.compile(r"Bearer\s+[A-Za-z0-9._~+/-]{8,}"),
)
_IPV4_RE = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")


def redact(text: str) -> str:
    """Redact secrets and IPv4 literals; host names pass through."""
    if not isinstance(text, str):
        raise TypeError("redact expects str")
    out = text
    for rx in _SECRET_RES:
        out = rx.sub("[REDACTED]", out)
    return _IPV4_RE.sub("[IP-REDACTED]", out)


def default_log_path() -> Path:
    """Private event-log path, honoring the env override."""
    override = os.environ.get(ENV_PATH_OVERRIDE)
    if override:
        return Path(override)
    return (
        Path.home() / ".local" / "share" / "uwuchat"
        / "control-plane-events.jsonl"
    )


def build_event(
    *,
    host: str,
    kind: str,
    summary: str,
    run_id: str = "",
    refs: tuple = (),
    cost_micros: int = 0,
) -> dict:
    """Validate and build one ``uwuchat`` event dict (no I/O)."""
    if kind not in KINDS:
        raise ValueError("unknown kind")
    if not host or len(host) > 128:
        raise ValueError("host must be 1..128 chars")
    if not summary or len(summary) > 2000:
        raise ValueError("summary must be 1..2000 chars")
    if not isinstance(cost_micros, int) or cost_micros < 0:
        raise ValueError("cost_micros must be a non-negative int")
    event = {
        "schemaVersion": SCHEMA_VERSION,
        "eventId": uuid.uuid4().hex,
        "agent": AGENT,
        "host": redact(host),
        "ts": time.time(),
        "runId": redact(run_id),
        "kind": kind,
        "summary": redact(summary),
        "refs": [redact(str(r)) for r in refs][:32],
        "costMicros": cost_micros,
        "redacted": True,
    }
    line = json.dumps(event, sort_keys=True).encode("utf-8")
    if len(line) > MAX_LINE_BYTES:
        raise ValueError("event exceeds byte bound")
    return event


def append_event(path: Path, event: dict) -> None:
    """Append one validated event to a private JSONL file (0600)."""
    line = (json.dumps(event, sort_keys=True) + "\n").encode("utf-8")
    if len(line) > MAX_LINE_BYTES + 1:
        raise ValueError("event exceeds byte bound")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(
        path,
        os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW,
        0o600,
    )
    try:
        os.write(fd, line)
    finally:
        os.close(fd)
    os.chmod(path, 0o600)


def read_events(path: Path, *, limit: int = 100) -> list:
    """Read newest-first events from the private JSONL log."""
    if not isinstance(limit, int) or not 1 <= limit <= 1000:
        raise ValueError("limit must be 1..1000")
    try:
        text = Path(path).read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    rows = []
    for line in text.splitlines()[-limit:]:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and row.get("schemaVersion") == (
            SCHEMA_VERSION
        ):
            rows.append(row)
    return rows[::-1]


def emit(
    kind: str,
    summary: str,
    *,
    host: str | None = None,
    run_id: str = "",
    refs: tuple = (),
    cost_micros: int = 0,
    path: Path | None = None,
) -> None:
    """Best-effort emit: build and append, swallowing every error."""
    try:
        event = build_event(
            host=host
            or os.environ.get(ENV_HOST_OVERRIDE, DEFAULT_HOST),
            kind=kind,
            summary=summary,
            run_id=run_id,
            refs=refs,
            cost_micros=cost_micros,
        )
        append_event(path or default_log_path(), event)
    except Exception:
        pass


__all__ = [
    "AGENT",
    "KINDS",
    "MAX_LINE_BYTES",
    "SCHEMA_VERSION",
    "append_event",
    "build_event",
    "default_log_path",
    "emit",
    "read_events",
    "redact",
]
