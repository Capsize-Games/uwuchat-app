"""Wire-shape parsing for engine contract v1 payloads.

Pure functions only (no network, no engine imports), so the
contract tests pin every shape without touching HTTP. Each
helper tolerates the documented v1 response first and the
known compat/legacy variant second; anything else yields the
empty value so callers fall back instead of crashing.
"""

from __future__ import annotations

import base64
from typing import Any


def completion_text(data: Any) -> str:
    """Return the text of a chat completion payload.

    Contract v1 serves ``{"content": ...}``; the OpenAI
    ``choices`` shape is tolerated for compat endpoints.
    """
    if not isinstance(data, dict):
        return ""
    if isinstance(data.get("content"), str):
        return str(data.get("content"))
    if isinstance(data.get("text"), str):
        return str(data.get("text"))
    choices = data.get("choices", [])
    if isinstance(choices, list) and choices:
        first = choices[0]
        if isinstance(first, dict):
            message = first.get("message", {})
            if isinstance(message, dict):
                return str(message.get("content", ""))
            return str(first.get("text", ""))
    return ""


def vectors(data: Any) -> list[list[float]]:
    """Return embedding vectors of an embeddings payload.

    Contract v1 serves ``{"embeddings": [...]}`` on
    ``/api/embed`` and ``{"embedding": [...]}`` on the legacy
    ``/api/embeddings`` shape; OpenAI ``data`` is tolerated.
    """
    if not isinstance(data, dict):
        return []
    raw_lists = data.get("embeddings")
    if isinstance(raw_lists, list):
        return [_floats(v) for v in raw_lists if isinstance(v, list)]
    single = data.get("embedding")
    if isinstance(single, list):
        return [_floats(single)]
    items = data.get("data", [])
    parsed: list[list[float]] = []
    if isinstance(items, list):
        for item in items:
            if isinstance(item, dict):
                raw = item.get("embedding", [])
                if isinstance(raw, list):
                    parsed.append(_floats(raw))
    return parsed


def _floats(raw: list) -> list[float]:
    """Coerce one raw vector to floats."""
    return [float(x) for x in raw]


def model_ids(data: Any) -> list[str]:
    """Return model ids of a model-catalog payload.

    Contract v1 model lists (LLM, STT, TTS, art registry) are
    JSON arrays of ``{"id": ...}``; a ``{"models": [...]}``
    dict is tolerated for forward compatibility.
    """
    if isinstance(data, dict):
        data = data.get("models", [])
    if not isinstance(data, list):
        return []
    ids: list[str] = []
    for entry in data:
        if isinstance(entry, dict) and entry.get("id"):
            ids.append(str(entry["id"]))
        elif isinstance(entry, str) and entry:
            ids.append(entry)
    return ids


def voice_ids(data: Any) -> list[str]:
    """Return voice ids of a ``GET /api/v1/tts/voices`` payload."""
    if not isinstance(data, dict):
        return []
    raw = data.get("voices", [])
    if not isinstance(raw, list):
        return []
    return [str(v) for v in raw if isinstance(v, str) and v]


def art_models(data: Any) -> list[dict[str, Any]]:
    """Return installed art models of ``GET /api/v1/art/models``.

    The v1 payload is ``{"models": [...], ...}``; each entry
    keeps its ``id``/``name``/``path`` so callers can pass
    ``path`` back as ``POST /generate``'s ``model`` value.
    """
    if not isinstance(data, dict):
        return []
    raw = data.get("models", [])
    if not isinstance(raw, list):
        return []
    return [dict(e) for e in raw if isinstance(e, dict)]


def b64encode(raw: bytes) -> str:
    """Encode binary audio/image bytes as base64 text."""
    return base64.b64encode(raw).decode("ascii")


def stt_files(
    audio_b64: str,
    filename: str = "audio.wav",
    content_type: str = "audio/wav",
) -> dict[str, tuple[str, bytes, str]]:
    """Build the multipart ``files`` map for ``POST /transcribe``.

    The v1 STT route takes a file upload (not JSON), so the
    base64 audio the web tree passes around is decoded here.
    """
    return {
        "audio": (filename, base64.b64decode(audio_b64), content_type)
    }


def dialogue_text(data: Any) -> str:
    """Return the text of a ``POST /llm/dialogue`` payload."""
    if not isinstance(data, dict):
        return ""
    if isinstance(data.get("text"), str):
        return str(data.get("text"))
    return completion_text(data)


def tool_result(data: Any) -> dict[str, Any]:
    """Return one ``POST /tools/execute`` result document."""
    if not isinstance(data, dict):
        return {}
    executed = data.get("executed_categories", [])
    attempted = data.get("attempted_categories", [])
    results = data.get("tool_results", [])
    return {
        "tools_executed": bool(data.get("tools_executed", False)),
        "clarification_note": data.get("clarification_note"),
        "executed_categories": (
            [str(c) for c in executed] if isinstance(executed, list)
            else []
        ),
        "attempted_categories": (
            [str(c) for c in attempted] if isinstance(attempted, list)
            else []
        ),
        "tool_results": (
            [str(r) for r in results] if isinstance(results, list)
            else []
        ),
    }


def categories(data: Any) -> dict[str, list[str]]:
    """Return tool categories (wave 2 catalog payload)."""
    if not isinstance(data, dict):
        return {"categories": [], "seeded_categories": []}
    cats = data.get("categories", [])
    seeded = data.get("seeded_categories", [])
    return {
        "categories": (
            [str(c) for c in cats] if isinstance(cats, list) else []
        ),
        "seeded_categories": (
            [str(c) for c in seeded] if isinstance(seeded, list) else []
        ),
    }


def png_validate(data: Any) -> dict[str, Any]:
    """Return one ``POST /art/png/validate`` document."""
    if not isinstance(data, dict):
        return {"valid": False, "error": "bad_shape"}
    return {
        "valid": bool(data.get("valid", False)),
        "format": str(data.get("format", "")),
        "size_bytes": int(data.get("size_bytes") or 0),
        "width": int(data.get("width") or 0),
        "height": int(data.get("height") or 0),
        "error": data.get("error"),
    }


def backfill(data: Any) -> dict[str, Any]:
    """Return one ``POST /llm/rag/backfill`` document."""
    if not isinstance(data, dict):
        return {}
    return {
        "status": str(data.get("status", "")),
        "total_embedded": int(data.get("total_embedded") or 0),
        "errors": int(data.get("errors") or 0),
        "tenant_key": data.get("tenant_key"),
        "cooldown_active": bool(data.get("cooldown_active", False)),
    }


def backfill_vectors(data: Any) -> dict[str, Any]:
    """Return one ``POST /llm/rag/backfill/vectors`` document.

    Plaintext vectors + cursor metadata for local FHE encryption.
    Anything malformed yields an empty-vectors document so the
    caller falls back to the legacy path instead of crashing.
    """
    empty = {
        "status": "",
        "vectors": [],
        "ids": [],
        "cursor": None,
        "total_embedded": 0,
        "errors": 0,
        "tenant_key": None,
        "cooldown_active": False,
        "model": "",
    }
    if not isinstance(data, dict):
        return dict(empty)
    raw_vectors = data.get("vectors", [])
    vectors = [
        _floats(v) for v in raw_vectors
        if isinstance(v, list)
    ] if isinstance(raw_vectors, list) else []
    raw_ids = data.get("ids", [])
    ids: list[int] = []
    if isinstance(raw_ids, list):
        for raw in raw_ids:
            try:
                ids.append(int(raw))
            except (TypeError, ValueError):
                continue
    cursor = data.get("cursor")
    try:
        cursor = int(cursor) if cursor is not None else None
    except (TypeError, ValueError):
        cursor = None
    return {
        "status": str(data.get("status", "")),
        "vectors": vectors,
        "ids": ids,
        "cursor": cursor,
        "total_embedded": int(data.get("total_embedded") or 0),
        "errors": int(data.get("errors") or 0),
        "tenant_key": data.get("tenant_key"),
        "cooldown_active": bool(data.get("cooldown_active", False)),
        "model": str(data.get("model", "")),
    }


def checkpoint_save(data: Any) -> dict[str, Any]:
    """Return one ``POST /checkpoint/save`` document."""
    if not isinstance(data, dict):
        return {"saved": False, "thread_id": "", "checkpoint_id": ""}
    return {
        "saved": bool(data.get("saved", False)),
        "thread_id": str(data.get("thread_id", "")),
        "checkpoint_id": str(data.get("checkpoint_id", "")),
    }


def checkpoint_load(data: Any) -> dict[str, Any]:
    """Return one ``GET /checkpoint/load`` document."""
    if not isinstance(data, dict):
        return {"exists": False, "thread_id": ""}
    checkpoint = data.get("checkpoint")
    metadata = data.get("metadata")
    return {
        "exists": bool(data.get("exists", False)),
        "thread_id": str(data.get("thread_id", "")),
        "checkpoint": (
            dict(checkpoint) if isinstance(checkpoint, dict) else None
        ),
        "metadata": (
            dict(metadata) if isinstance(metadata, dict) else None
        ),
        "checkpoint_id": data.get("checkpoint_id"),
    }


def checkpoint_clear(data: Any) -> dict[str, Any]:
    """Return one ``DELETE /checkpoint/{thread}`` document."""
    if not isinstance(data, dict):
        return {"deleted": False, "thread_id": ""}
    return {
        "deleted": bool(data.get("deleted", False)),
        "thread_id": str(data.get("thread_id", "")),
    }


def checkpoint_list(data: Any) -> dict[str, Any]:
    """Return one ``POST /checkpoint/list`` document."""
    if not isinstance(data, dict):
        return {"checkpoints": [], "total": 0}
    raw = data.get("checkpoints", [])
    items: list[dict[str, Any]] = []
    if isinstance(raw, list):
        for entry in raw:
            if not isinstance(entry, dict):
                continue
            checkpoint = entry.get("checkpoint")
            metadata = entry.get("metadata")
            items.append(
                {
                    "thread_id": str(entry.get("thread_id", "")),
                    "checkpoint_id": str(
                        entry.get("checkpoint_id", "")
                    ),
                    "checkpoint": (
                        dict(checkpoint)
                        if isinstance(checkpoint, dict)
                        else {}
                    ),
                    "metadata": (
                        dict(metadata)
                        if isinstance(metadata, dict)
                        else None
                    ),
                    "version_count": int(
                        entry.get("version_count") or 0
                    ),
                }
            )
    return {
        "checkpoints": items,
        "total": int(data.get("total") or len(items)),
    }


def checkpoint_versions(data: Any) -> dict[str, Any]:
    """Return one ``POST /checkpoint/versions`` document."""
    if not isinstance(data, dict):
        return {
            "thread_id": "",
            "exists": False,
            "versions": [],
            "count": 0,
        }
    raw = data.get("versions", [])
    versions: list[dict[str, Any]] = []
    if isinstance(raw, list):
        for entry in raw:
            if not isinstance(entry, dict):
                continue
            checkpoint = entry.get("checkpoint")
            metadata = entry.get("metadata")
            versions.append(
                {
                    "checkpoint_id": str(
                        entry.get("checkpoint_id", "")
                    ),
                    "checkpoint": (
                        dict(checkpoint)
                        if isinstance(checkpoint, dict)
                        else {}
                    ),
                    "metadata": (
                        dict(metadata)
                        if isinstance(metadata, dict)
                        else None
                    ),
                }
            )
    return {
        "thread_id": str(data.get("thread_id", "")),
        "exists": bool(data.get("exists", False)),
        "versions": versions,
        "count": int(data.get("count") or len(versions)),
    }


def checkpoint_messages(data: Any) -> dict[str, Any]:
    """Return one messages serde document."""
    if not isinstance(data, dict):
        return {"messages": []}
    raw = data.get("messages", [])
    messages: list[dict[str, Any]] = []
    if isinstance(raw, list):
        for entry in raw:
            if isinstance(entry, dict):
                messages.append(dict(entry))
    return {"messages": messages}


def _bridge_events(raw: Any) -> list[dict[str, Any]]:
    """Return bridge-state events as a list of dicts."""
    events: list[dict[str, Any]] = []
    if isinstance(raw, list):
        for entry in raw:
            if isinstance(entry, dict):
                events.append(dict(entry))
    return events


def turn_accumulate(data: Any) -> dict[str, Any]:
    """Return one ``POST /turns/accumulate`` document."""
    if not isinstance(data, dict):
        return {
            "turn_id": "",
            "thread_key": "",
            "total_turns": 0,
            "accumulated_context": "",
            "concern": "",
            "voice": "",
            "events": [],
        }
    return {
        "turn_id": str(data.get("turn_id", "")),
        "thread_key": str(data.get("thread_key", "")),
        "total_turns": int(data.get("total_turns") or 0),
        "accumulated_context": str(data.get("accumulated_context", "")),
        "concern": str(data.get("concern") or ""),
        "voice": str(data.get("voice") or ""),
        "events": _bridge_events(data.get("events")),
    }


def turn_retrieve(data: Any) -> dict[str, Any]:
    """Return one ``POST /turns/retrieve`` document."""
    if not isinstance(data, dict):
        return {
            "results": [],
            "total_turns": 0,
            "thread_key": "",
            "mode": "lexical",
        }
    raw_results = data.get("results", [])
    results: list[dict[str, Any]] = []
    if isinstance(raw_results, list):
        for entry in raw_results:
            if not isinstance(entry, dict):
                continue
            results.append(
                {
                    "turn_id": str(entry.get("turn_id", "")),
                    "role": str(entry.get("role", "")),
                    "content": str(entry.get("content", "")),
                    "score": float(entry.get("score") or 0),
                    "concern": str(entry.get("concern") or ""),
                    "voice": str(entry.get("voice") or ""),
                    "events": _bridge_events(entry.get("events")),
                }
            )
    return {
        "results": results,
        "total_turns": int(data.get("total_turns") or 0),
        "thread_key": str(data.get("thread_key", "")),
        "mode": str(data.get("mode") or "lexical"),
    }


def tool_classify(data: Any) -> dict[str, Any]:
    """Return one ``POST /tools/classify`` document."""
    if not isinstance(data, dict):
        return {
            "categories": [],
            "primary": None,
            "scores": {},
            "seeded_categories": [],
        }
    cats = data.get("categories", [])
    seeded = data.get("seeded_categories", [])
    scores = data.get("scores", {})
    return {
        "categories": (
            [str(c) for c in cats] if isinstance(cats, list) else []
        ),
        "primary": data.get("primary"),
        "scores": (
            {str(k): float(v) for k, v in scores.items()}
            if isinstance(scores, dict) else {}
        ),
        "seeded_categories": (
            [str(c) for c in seeded] if isinstance(seeded, list) else []
        ),
    }


def _str_list(raw: Any) -> list[str]:
    """Coerce *raw* to a list of strings (garbage-tolerant)."""
    if not isinstance(raw, list):
        return []
    return [str(item) for item in raw]


def _float_map(raw: Any) -> dict[str, float]:
    """Coerce *raw* to a float map (garbage-tolerant)."""
    if not isinstance(raw, dict):
        return {}
    out: dict[str, float] = {}
    for key, value in raw.items():
        try:
            out[str(key)] = float(value)
        except (TypeError, ValueError):
            continue
    return out


def tool_classifier_train(data: Any) -> dict[str, Any]:
    """Return one ``POST /tools/classify/train`` document."""
    if not isinstance(data, dict):
        return {
            "model_id": "",
            "categories": [],
            "vocabulary": [],
            "idf": {},
            "coefficients": {},
            "num_examples": 0,
            "num_features": 0,
            "method": "",
        }
    coeffs = data.get("coefficients", {})
    parsed_coeffs: dict[str, dict[str, float]] = {}
    if isinstance(coeffs, dict):
        for cat, terms in coeffs.items():
            parsed_coeffs[str(cat)] = _float_map(terms)
    return {
        "model_id": str(data.get("model_id", "")),
        "categories": _str_list(data.get("categories", [])),
        "vocabulary": _str_list(data.get("vocabulary", [])),
        "idf": _float_map(data.get("idf", {})),
        "coefficients": parsed_coeffs,
        "num_examples": int(data.get("num_examples") or 0),
        "num_features": int(data.get("num_features") or 0),
        "method": str(data.get("method", "")),
    }


def tool_classifier_evaluate(data: Any) -> dict[str, Any]:
    """Return one ``POST /tools/classify/evaluate`` document."""
    if not isinstance(data, dict):
        return {
            "model_id": "",
            "n_total": 0,
            "n_agree": 0,
            "accuracy": 0.0,
            "confusion": {},
            "per_label": {},
            "mismatches": [],
        }
    confusion = data.get("confusion", {})
    parsed_conf: dict[str, dict[str, int]] = {}
    if isinstance(confusion, dict):
        for actual, row in confusion.items():
            if isinstance(row, dict):
                parsed_conf[str(actual)] = {
                    str(k): int(v) for k, v in row.items()
                }
    per_label = data.get("per_label", {})
    parsed_label: dict[str, dict[str, float]] = {}
    if isinstance(per_label, dict):
        for label, stats in per_label.items():
            if isinstance(stats, dict):
                parsed_label[str(label)] = _float_map(stats)
    mismatches = data.get("mismatches", [])
    kept = [
        dict(m) for m in mismatches
        if isinstance(m, dict)
    ] if isinstance(mismatches, list) else []
    return {
        "model_id": str(data.get("model_id", "")),
        "n_total": int(data.get("n_total") or 0),
        "n_agree": int(data.get("n_agree") or 0),
        "accuracy": float(data.get("accuracy") or 0.0),
        "confusion": parsed_conf,
        "per_label": parsed_label,
        "mismatches": kept,
    }


def tool_classifier_score(data: Any) -> dict[str, Any]:
    """Return one ``POST /tools/classify/score`` document."""
    if not isinstance(data, dict):
        return {
            "categories": [],
            "primary": None,
            "scores": {},
            "model_id": "",
            "trained_categories": [],
        }
    primary = data.get("primary")
    return {
        "categories": _str_list(data.get("categories", [])),
        "primary": str(primary) if primary is not None else None,
        "scores": _float_map(data.get("scores", {})),
        "model_id": str(data.get("model_id", "")),
        "trained_categories": _str_list(
            data.get("trained_categories", [])
        ),
    }


def world_tick(data: Any) -> dict[str, Any]:
    """Return one ``POST /world/tick`` document."""
    if not isinstance(data, dict):
        return {
            "tick": 0,
            "clock_seconds": 0.0,
            "num_bots": 0,
            "num_ticked": 0,
            "results": [],
        }
    rows = data.get("results", [])
    kept = [
        {
            "chatbot_id": int(row.get("chatbot_id") or 0),
            "tier": str(row.get("tier", "")),
            "ticked": bool(row.get("ticked", False)),
            "skipped_reason": str(row.get("skipped_reason") or "")
            if row.get("skipped_reason") is not None
            else None,
        }
        for row in rows
        if isinstance(row, dict)
    ] if isinstance(rows, list) else []
    return {
        "tick": int(data.get("tick") or 0),
        "clock_seconds": float(data.get("clock_seconds") or 0.0),
        "num_bots": int(data.get("num_bots") or 0),
        "num_ticked": int(data.get("num_ticked") or 0),
        "results": kept,
    }


def world_status(data: Any) -> dict[str, Any]:
    """Return one ``GET /world/status`` document."""
    if not isinstance(data, dict):
        return {
            "tick": 0,
            "clock_seconds": 0.0,
            "num_scheduled": 0,
            "tiers": {},
            "last_tick_by_bot": {},
        }
    tiers = data.get("tiers", {})
    parsed_tiers: dict[str, int] = {}
    if isinstance(tiers, dict):
        for name, count in tiers.items():
            try:
                parsed_tiers[str(name)] = int(count)
            except (TypeError, ValueError):
                continue
    last = data.get("last_tick_by_bot", {})
    parsed_last: dict[str, float] = {}
    if isinstance(last, dict):
        for bot_id, ts in last.items():
            try:
                parsed_last[str(bot_id)] = float(ts)
            except (TypeError, ValueError):
                continue
    return {
        "tick": int(data.get("tick") or 0),
        "clock_seconds": float(data.get("clock_seconds") or 0.0),
        "num_scheduled": int(data.get("num_scheduled") or 0),
        "tiers": parsed_tiers,
        "last_tick_by_bot": parsed_last,
    }


def world_schedule(data: Any) -> dict[str, Any]:
    """Return one ``POST /world/schedule`` document."""
    if not isinstance(data, dict):
        return {
            "schedule_id": "",
            "chatbot_id": 0,
            "tier": "",
            "interval_seconds": 0.0,
        }
    return {
        "schedule_id": str(data.get("schedule_id", "")),
        "chatbot_id": int(data.get("chatbot_id") or 0),
        "tier": str(data.get("tier", "")),
        "interval_seconds": float(
            data.get("interval_seconds") or 0.0
        ),
    }


def stream_pii(data: Any) -> dict[str, Any]:
    """Return one ``POST /stream/pii`` document."""
    if not isinstance(data, dict):
        return {"chunks": [], "restored": 0}
    rows = data.get("chunks", [])
    kept = [
        str(row) for row in rows if isinstance(row, str)
    ] if isinstance(rows, list) else []
    try:
        restored = int(data.get("restored") or 0)
    except (TypeError, ValueError):
        restored = 0
    return {"chunks": kept, "restored": restored}


__all__ = [
    "art_models",
    "b64encode",
    "backfill",
    "backfill_vectors",
    "categories",
    "checkpoint_clear",
    "checkpoint_list",
    "checkpoint_load",
    "checkpoint_messages",
    "checkpoint_save",
    "checkpoint_versions",
    "completion_text",
    "dialogue_text",
    "model_ids",
    "png_validate",
    "stream_pii",
    "stt_files",
    "tool_classify",
    "tool_classifier_evaluate",
    "tool_classifier_score",
    "tool_classifier_train",
    "tool_result",
    "turn_accumulate",
    "turn_retrieve",
    "vectors",
    "voice_ids",
    "world_schedule",
    "world_status",
    "world_tick",
]
