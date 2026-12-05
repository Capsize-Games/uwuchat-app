"""Check a local Ollama address and list its models.

Loopback/LAN only: the caller gates the address through the
existing offline-gate classification before this runs, so
nothing here ever talks to the public internet.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

PROBE_TIMEOUT_SECONDS = 3.0
CODE_NO_REPLY = "no_reply"
CODE_BAD_REPLY = "bad_reply"


class ProbeError(Exception):
    """One typed Ollama check failure."""

    def __init__(self, code: str) -> None:
        """Store the machine-readable failure *code*."""
        super().__init__(code)
        self.code = code


def ollama_root(base_url: str) -> str:
    """Return the Ollama root for *base_url* (drops ``/v1``)."""
    root = base_url.strip().rstrip("/")
    return root.removesuffix("/v1")


def _fetch_json(url: str) -> object:
    """GET *url* and decode its JSON body."""
    request = urllib.request.Request(
        url, headers={"Accept": "application/json"}
    )
    with urllib.request.urlopen(
        request, timeout=PROBE_TIMEOUT_SECONDS
    ) as reply:
        return json.loads(reply.read().decode("utf-8"))


def list_ollama_models(base_url: str) -> list[str]:
    """Return model names served at *base_url*.

    Raises :class:`ProbeError` with ``no_reply`` when nothing
    answers, or ``bad_reply`` when the answer is not Ollama.
    """
    url = f"{ollama_root(base_url)}/api/tags"
    try:
        payload = _fetch_json(url)
    except (urllib.error.URLError, TimeoutError, OSError):
        raise ProbeError(CODE_NO_REPLY) from None
    except ValueError:
        raise ProbeError(CODE_BAD_REPLY) from None
    return _names(payload)


def _names(payload: object) -> list[str]:
    """Return model names from one decoded tags reply."""
    if not isinstance(payload, dict):
        raise ProbeError(CODE_BAD_REPLY)
    entries = payload.get("models")
    if not isinstance(entries, list):
        raise ProbeError(CODE_BAD_REPLY)
    return [
        str(entry["name"])
        for entry in entries
        if isinstance(entry, dict) and entry.get("name")
    ]


__all__ = [
    "CODE_BAD_REPLY",
    "CODE_NO_REPLY",
    "PROBE_TIMEOUT_SECONDS",
    "ProbeError",
    "list_ollama_models",
    "ollama_root",
]
