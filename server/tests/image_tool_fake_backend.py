"""ORM and art-runtime stubs for the chat image tool tests."""

from __future__ import annotations

import sys
import types
from types import SimpleNamespace
from typing import Any


class _Field:
    """ORM column stub accepting ==, .is_(), and .desc()."""

    def __eq__(self, other: Any) -> bool:
        del other
        return True

    def is_(self, other: Any) -> bool:
        del other
        return True

    def desc(self) -> _Field:
        return self


class _Query:
    """Chainable query stub returning the state's conversation."""

    def __init__(self, state: dict[str, Any]) -> None:
        self._state = state

    def filter(self, *args: Any, **kwargs: Any) -> _Query:
        return self

    def order_by(self, *args: Any) -> _Query:
        return self

    def first(self) -> Any:
        return self._state["conversation"]


class _Objects:
    """Manager stub capturing reads and update calls."""

    def __init__(self, state: dict[str, Any]) -> None:
        self._state = state

    def query(self) -> _Query:
        return _Query(self._state)

    def get(self, pk: int) -> Any:
        conv = self._state["conversation"]
        if conv is not None and getattr(conv, "id", None) == pk:
            return conv
        return self._state["aimodel_by_id"].get(pk)

    def first(self) -> Any:
        return self._state["settings"]

    def filter_by_first(self, **kwargs: Any) -> Any:
        self._state["txt2img_calls"].append(kwargs)
        results = self._state["txt2img_results"]
        return results.pop(0) if results else None

    def update(self, pk: int, **kwargs: Any) -> bool:
        self._state["updates"].append((pk, kwargs))
        conv = self._state["conversation"]
        if conv is not None and getattr(conv, "id", None) == pk:
            for key, value in kwargs.items():
                setattr(conv, key, value)
        return True


def _module(name: str, **attrs: Any) -> types.ModuleType:
    """Build a stub module with *attrs* and package marker."""
    module = types.ModuleType(name)
    setattr(module, "__path__", [])
    for key, value in attrs.items():
        setattr(module, key, value)
    return module


def install_module(
    monkeypatch: Any, name: str, **attrs: Any
) -> types.ModuleType:
    """Install one stub module under *name* and return it."""
    module = _module(name, **attrs)
    monkeypatch.setitem(sys.modules, name, module)
    return module


def install_database(monkeypatch: Any, state: dict[str, Any]) -> None:
    """Install the stub ORM surface used by the tool and store."""
    install_module(monkeypatch, "airunner_engine.database")
    install_module(monkeypatch, "airunner_engine.database.models")
    _install_conversation(monkeypatch, state)
    _install_generator_settings(monkeypatch, state)
    _install_ai_models(monkeypatch, state)
    _install_conversation_locks(monkeypatch)


def _install_conversation_locks(monkeypatch: Any) -> None:
    """Install the real per-conversation write locks.

    The locks module is stdlib-only, so it loads standalone without
    the stubbed engine packages; the store's lazy import then finds
    it in ``sys.modules``.
    """
    import importlib.util
    from pathlib import Path

    name = "airunner_engine.database.conversation_locks"
    path = (
        Path(__file__).parent.parent.parent.parent.parent
        / "server/src/airunner_engine/database/conversation_locks.py"
    )
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setitem(sys.modules, name, module)


def _install_table(
    monkeypatch: Any, state: dict[str, Any], dotted: str,
    attr: str, cls_name: str, extra: dict[str, Any] | None = None,
) -> None:
    """Install one stub model table with an objects manager."""
    cls = type(cls_name, (), extra or {})
    setattr(cls, "objects", _Objects(state))
    install_module(monkeypatch, dotted, **{attr: cls})


def _install_conversation(monkeypatch: Any, state: dict[str, Any]) -> None:
    """Install the stub Conversation model with an id column."""
    _install_table(
        monkeypatch, state,
        "airunner_engine.database.models.conversation",
        "Conversation", "Conversation",
        {"chatbot_id": _Field(), "current": _Field(), "id": _Field()},
    )


def _install_generator_settings(
    monkeypatch: Any, state: dict[str, Any]
) -> None:
    """Install the stub GeneratorSettings model."""
    _install_table(
        monkeypatch, state,
        "airunner_engine.database.models.generator_settings",
        "GeneratorSettings", "GeneratorSettings",
    )


def _install_ai_models(monkeypatch: Any, state: dict[str, Any]) -> None:
    """Install the stub AIModels table."""
    _install_table(
        monkeypatch, state,
        "airunner_engine.database.models.ai_models",
        "AIModels", "AIModels",
    )


def install_art(monkeypatch: Any, state: dict[str, Any]) -> None:
    """Install the stub art-runtime surface used by the tool."""
    _install_model_management(monkeypatch, state)
    install_module(
        monkeypatch, "airunner_engine.settings",
        AIRUNNER_BASE_PATH=state["base_path"],
    )
    install_module(monkeypatch, "airunner_engine.api")
    install_module(monkeypatch, "airunner_engine.api.routes")
    _install_art_contracts(monkeypatch, state)
    _install_art_envelopes(monkeypatch, state)
    _install_art_response(monkeypatch)


def _install_model_management(
    monkeypatch: Any, state: dict[str, Any]
) -> None:
    """Install the stub resident-model manager and states."""
    states = SimpleNamespace(
        LOADED="loaded", BUSY="busy", UNLOADED="unloaded"
    )

    class _ResourceManager:
        def get_active_models(self) -> list:
            return list(state["active_models"])

    install_module(
        monkeypatch,
        "airunner_engine.model_management",
        ModelResourceManager=_ResourceManager,
        ModelState=states,
    )


def _install_art_contracts(
    monkeypatch: Any, state: dict[str, Any]
) -> None:
    """Install the stub generation-request type."""

    class _GenerationRequest:
        def __init__(self, **kwargs: Any) -> None:
            state["request"] = kwargs

    install_module(
        monkeypatch,
        "airunner_engine.api.routes.art_contracts",
        GenerationRequest=_GenerationRequest,
    )


def _install_art_envelopes(
    monkeypatch: Any, state: dict[str, Any]
) -> None:
    """Install the stub envelope builder."""

    def _build_envelope(job_id: str, request: Any) -> Any:
        state["envelope"] = (job_id, request)
        return ("envelope", job_id)

    install_module(
        monkeypatch,
        "airunner_engine.api.routes.art_job_requests",
        build_art_envelope=_build_envelope,
    )


def _install_art_response(monkeypatch: Any) -> None:
    """Install the stub response decoder."""
    import base64

    def _decode(response: Any) -> bytes:
        images = (response.payload or {}).get("images") or []
        if not images:
            raise ValueError("Art runtime returned no images")
        return base64.b64decode(images[0])

    install_module(
        monkeypatch,
        "airunner_engine.api.routes.art_job_response",
        decode_response_image=_decode,
        response_error_detail=lambda r: "fake art failure",
    )


__all__ = ["install_art", "install_database", "install_module"]
