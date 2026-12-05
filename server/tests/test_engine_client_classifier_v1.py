"""Classifier train/eval/score wire tests (no network).

Canned-transport checks for the additive TF-IDF surface:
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


ROWS = [
    {"prompt": "calculate matrix determinant", "categories": ["math"]},
    {"prompt": "schedule dentist appointment", "categories": ["system"]},
]


def test_train_posts_v1_path_and_parses() -> None:
    """Train posts examples and parses metadata/coefficients."""
    raw = {
        "model_id": "tiny-1",
        "categories": ["math", "system"],
        "vocabulary": ["calculate", "dentist"],
        "idf": {"calculate": 1.5},
        "coefficients": {"math": {"calculate": 1.2}},
        "num_examples": 2,
        "num_features": 2,
        "method": "tfidf-centroid",
    }
    client = CannedClient(raw)
    out = client.tool_classifier_train(ROWS, model_id="tiny-1")
    assert out == raw
    path, payload = client.seen["post"]
    assert path == mod.PATH_TOOLS_CLASSIFY_TRAIN
    assert payload == {"examples": ROWS, "model_id": "tiny-1"}
    norm = shapes.tool_classifier_train(raw)
    assert norm["model_id"] == "tiny-1"
    assert norm["coefficients"] == {"math": {"calculate": 1.2}}
    assert shapes.tool_classifier_train(None)["model_id"] == ""
    assert shapes.tool_classifier_train({})["num_features"] == 0


def test_train_forwards_max_features() -> None:
    """Non-default max_features reaches the wire payload."""
    client = CannedClient({"model_id": "m"})
    client.tool_classifier_train(ROWS, max_features=500)
    assert client.seen["post"][1]["max_features"] == 500
    assert shapes.tool_classifier_train({"x": 1})["model_id"] == ""


def test_evaluate_posts_and_parses() -> None:
    """Evaluate posts held-out rows and parses confusion."""
    raw = {
        "model_id": "tiny-1",
        "n_total": 2,
        "n_agree": 2,
        "accuracy": 1.0,
        "confusion": {"math": {"math": 1}},
        "per_label": {"math": {"f1": 1.0}},
        "mismatches": [],
    }
    client = CannedClient(raw)
    assert client.tool_classifier_evaluate(ROWS, "tiny-1") == raw
    path, payload = client.seen["post"]
    assert path == mod.PATH_TOOLS_CLASSIFY_EVALUATE
    assert payload == {"examples": ROWS, "model_id": "tiny-1"}
    norm = shapes.tool_classifier_evaluate(raw)
    assert norm["accuracy"] == 1.0
    assert norm["confusion"] == {"math": {"math": 1}}
    assert shapes.tool_classifier_evaluate(None)["n_total"] == 0
    bad = shapes.tool_classifier_evaluate(
        {"confusion": {"a": "nope"}, "per_label": {"a": "nope"}}
    )
    assert bad["confusion"] == {}
    assert bad["per_label"] == {}


def test_score_posts_and_parses() -> None:
    """Score posts prompt and parses categories/scores."""
    raw = {
        "categories": ["math"],
        "primary": "math",
        "scores": {"math": 0.92},
        "model_id": "tiny-1",
        "trained_categories": ["math", "system"],
    }
    client = CannedClient(raw)
    assert client.tool_classifier_score("calculate", "tiny-1") == raw
    path, payload = client.seen["post"]
    assert path == mod.PATH_TOOLS_CLASSIFY_SCORE
    assert payload["prompt"] == "calculate"
    assert payload["model_id"] == "tiny-1"
    norm = shapes.tool_classifier_score(raw)
    assert norm["categories"] == ["math"]
    assert norm["scores"] == {"math": 0.92}
    assert shapes.tool_classifier_score(None)["primary"] is None
    assert shapes.tool_classifier_score({})["categories"] == []


def test_score_forwards_allowed_and_threshold() -> None:
    """Allowed filter and threshold ride along when set."""
    client = CannedClient({"categories": []})
    client.tool_classifier_score(
        "hi", allowed_categories=["math"], threshold=0.2
    )
    payload = client.seen["post"][1]
    assert payload["allowed_categories"] == ["math"]
    assert payload["threshold"] == 0.2


__all__ = [
    "test_evaluate_posts_and_parses",
    "test_score_forwards_allowed_and_threshold",
    "test_score_posts_and_parses",
    "test_train_forwards_max_features",
    "test_train_posts_v1_path_and_parses",
]
