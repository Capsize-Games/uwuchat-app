"""Unit tests for search_consciousness_papers.

The gradient sidecar is a separate host process; these tests exercise
the tool's guards and failure/format paths with no live sidecar and no
database (the omnipotent guard is monkeypatched).
"""

from __future__ import annotations

import pytest
import requests

import projects.uwuchat.server.tools.consciousness_tools as m


@pytest.fixture(autouse=True)
def _omnipotent(monkeypatch: pytest.MonkeyPatch) -> None:
    """Default: pretend the caller is the system bot."""
    monkeypatch.setattr(m, "_is_omnipotent", lambda: True)


def _hits_payload() -> dict:
    return {
        "hits": [
            {
                "id": "chalmers2016_combination-11",
                "source": "chalmers2016_combination",
                "source_label": "Chalmers 2016 (In Bruntrup)",
                "citation": (
                    "The Combination Problem for Panpsychism "
                    "(p. 5, chalmers2016_combination-11)"
                ),
                "text": "The qualitative nature of experience cannot be "
                        "derived from structural descriptions alone.",
                "score": 1.288,
            },
        ],
    }


def test_blank_query_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    """A blank query is rejected before any sidecar call."""
    monkeypatch.delenv("GRADIENT_SIDECAR_URL", raising=False)
    out = m.search_consciousness_papers(query="   ")
    assert "Provide a query" in out


def test_non_system_bot_is_declined(monkeypatch: pytest.MonkeyPatch) -> None:
    """A companion chatbot gets the scoped-availability message."""
    monkeypatch.setattr(m, "_is_omnipotent", lambda: False)
    out = m.search_consciousness_papers(query="combination problem")
    assert "only available to the system assistant" in out


def test_down_sidecar_returns_graceful_message(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A connection error returns a friendly string, never raises."""
    monkeypatch.setattr(
        m, "_query_sidecar",
        lambda q, k: (_ for _ in ()).throw(
            requests.ConnectionError("down"),
        ),
    )
    out = m.search_consciousness_papers(query="qualia")
    assert "not reachable" in out


def test_http_error_returns_graceful_message(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An HTTP error status also degrades gracefully."""
    monkeypatch.setattr(
        m, "_query_sidecar",
        lambda q, k: (_ for _ in ()).throw(
            requests.HTTPError("500 Server Error"),
        ),
    )
    out = m.search_consciousness_papers(query="qualia")
    assert "not reachable" in out


def test_no_hits_message(monkeypatch: pytest.MonkeyPatch) -> None:
    """Empty hits yield a clear no-results message."""
    monkeypatch.setattr(m, "_query_sidecar", lambda q, k: {"hits": []})
    out = m.search_consciousness_papers(query="nothing relevant")
    assert "No matching sections" in out


def test_formats_citation_blocks(monkeypatch: pytest.MonkeyPatch) -> None:
    """Hits are rendered with citation and source lines."""
    monkeypatch.setattr(m, "_query_sidecar", lambda q, k: _hits_payload())
    out = m.search_consciousness_papers(query="combination problem")
    assert "[1]" in out
    assert "The Combination Problem for Panpsychism" in out
    assert "Source: Chalmers 2016 (In Bruntrup)" in out
    assert "qualitative nature of experience" in out


def test_excerpt_truncation() -> None:
    """Over-length excerpts are cut at a word boundary with ellipsis."""
    long_text = "word " * 400
    out = m._truncate_excerpt(long_text)
    assert len(out) <= m._MAX_EXCERPT_CHARS + 1
    assert out.endswith("…")


def test_k_is_clamped_to_bounds(monkeypatch: pytest.MonkeyPatch) -> None:
    """k is clamped to the 1-8 sidecar contract."""
    captured: list[int] = []

    def fake_query(query: str, k: int) -> dict:
        captured.append(k)
        return {"hits": []}

    monkeypatch.setattr(m, "_query_sidecar", fake_query)
    m.search_consciousness_papers(query="qualia", k=99)
    assert captured == [8]
