"""httpx doubles for the daemon-HTTP art runtime.

Serves the AIRunner Desktop daemon API (models, job submit/poll,
result download) from memory so ``generate_png`` runs hermetically.
"""

from __future__ import annotations

from typing import Any, Self

FAKE_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
    b"\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00"
    b"\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05"
    b"\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
)


class FakeDaemonResponse:
    """Minimal httpx response double."""

    def __init__(self, payload: Any = None, content: bytes = b"") -> None:
        self._payload, self.content = payload, content

    def json(self) -> Any:
        return self._payload

    def raise_for_status(self) -> None:
        pass


class FakeDaemonClient:
    """httpx.Client double serving scripted daemon answers."""

    def __init__(self, state: dict[str, Any]) -> None:
        self.state = state
        self.posts: list[dict[str, Any]] = []

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> bool:
        return False

    def post(self, url: str, **kwargs: Any) -> FakeDaemonResponse:
        self.posts.append({"url": url, "json": kwargs.get("json")})
        return FakeDaemonResponse({"job_id": "job-1"})

    def get(self, url: str, **kwargs: Any) -> FakeDaemonResponse:
        if url.endswith("/api/v1/art/models"):
            return FakeDaemonResponse({"models": self.state["models"]})
        if "/api/v1/art/status/" in url:
            queue = self.state["statuses"]
            state = queue.pop(0) if queue else "completed"
            return FakeDaemonResponse({"status": state})
        if "/api/v1/art/result/" in url:
            return FakeDaemonResponse(content=self.state["png"])
        raise AssertionError(f"unexpected daemon GET {url}")

    def delete(self, url: str, **kwargs: Any) -> FakeDaemonResponse:
        return FakeDaemonResponse({})


def serve_daemon(monkeypatch: Any) -> dict[str, Any]:
    """Install the daemon double; return its state and client."""
    import httpx

    state: dict[str, Any] = {
        "models": [{"id": "/m/z.safetensors", "name": "Z-Image"}],
        "statuses": ["completed"],
        "png": FAKE_PNG,
    }
    client = FakeDaemonClient(state)
    monkeypatch.setattr(httpx, "Client", lambda *a, **k: client)
    monkeypatch.setenv("AIRUNNER_URL", "http://127.0.0.1:8081")
    monkeypatch.delenv("AIRUNNER_ART_MODEL", raising=False)
    return {"state": state, "client": client}


__all__ = ["FAKE_PNG", "FakeDaemonClient", "serve_daemon"]
