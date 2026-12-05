"""Hermetic import stubs for the chat image tool tests.

Installs fake ``airunner_engine`` / ``extensions`` / ``projects``
parent modules into ``sys.modules`` so the real
``tools.image_tools`` package and ``generated_image_routes`` module
import without engine dependencies, a database, or GPU libraries.
Every fake reads from one shared *state* dict; tests mutate it to
drive each scenario. Callers must pop the imported real modules in
teardown so the full suite can import the real packages later.
"""

from __future__ import annotations

import base64
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from server.tests.image_tool_fake_backend import (
    install_art,
    install_database,
    install_module,
)

_SUCCEEDED = object()
_FAILED = object()

_FAKE_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
    b"\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00"
    b"\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05"
    b"\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
)

_REAL_TOOLS_DIR = str(Path(__file__).parent.parent / "tools")
_REAL_SERVER_DIR = str(Path(__file__).parent.parent)


def make_state(tmp_path: Path) -> dict[str, Any]:
    """Return the default controllable fake-backend state."""
    return {
        "base_path": str(tmp_path),
        "account_id": 7,
        "active_models": [],
        "conversation": None,
        "updates": [],
        "settings": None,
        "aimodel_by_id": {},
        "txt2img_calls": [],
        "txt2img_results": [],
        "request": None,
        "envelope": None,
        "invoke": "ok",
        "png": _FAKE_PNG,
    }


class _HTTPException(Exception):
    """HTTP error stub carrying status_code and detail."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class _APIRouter:
    """Router stub recording nothing; returns the raw function."""

    def get(self, path: str) -> Any:
        def wrap(func: Any) -> Any:
            return func

        return wrap


class _FileResponse:
    """File response stub carrying path and media type."""

    def __init__(self, path: str, media_type: str) -> None:
        self.path = path
        self.media_type = media_type


def install(monkeypatch: Any, state: dict[str, Any]) -> None:
    """Install all stub modules; real tool modules import after this."""
    _install_engine_shell(monkeypatch, state)
    install_database(monkeypatch, state)
    install_art(monkeypatch, state)
    _install_art_ipc(monkeypatch)
    _install_fastapi(monkeypatch)
    _install_projects(monkeypatch)
    _install_exists(monkeypatch, state)


def _install_engine_shell(monkeypatch: Any, state: dict[str, Any]) -> None:
    """Install the stub engine, tenant, and tool-registry shells."""
    install_module(monkeypatch, "airunner_engine")
    install_module(monkeypatch, "airunner_engine.data")
    install_module(
        monkeypatch,
        "airunner_engine.data.tenant",
        get_account_id=lambda: state["account_id"],
    )
    install_module(monkeypatch, "airunner_engine.llm")
    install_module(monkeypatch, "airunner_engine.llm.core")
    install_module(
        monkeypatch,
        "airunner_engine.llm.core.tool_registry",
        tool=lambda *a, **k: (lambda f: f),
        ToolCategory=SimpleNamespace(IMAGE="image"),
    )


def _install_art_ipc(monkeypatch: Any) -> None:
    """Install the stub envelope-status values."""
    install_module(monkeypatch, "airunner_engine.ipc")
    install_module(
        monkeypatch,
        "airunner_engine.ipc.messages",
        EnvelopeStatus=SimpleNamespace(
            SUCCEEDED=_SUCCEEDED, FAILED=_FAILED
        ),
    )


def _install_fastapi(monkeypatch: Any) -> None:
    """Install minimal FastAPI stubs for the routes module."""
    install_module(
        monkeypatch,
        "fastapi",
        APIRouter=_APIRouter,
        Depends=lambda dep: dep,
        HTTPException=_HTTPException,
    )
    install_module(
        monkeypatch, "fastapi.responses", FileResponse=_FileResponse
    )
    _install_auth_shell(monkeypatch)


def _install_auth_shell(monkeypatch: Any) -> None:
    """Install the stub extensions.auth package shells."""
    install_module(monkeypatch, "extensions")
    install_module(monkeypatch, "extensions.auth")
    install_module(monkeypatch, "extensions.auth.server")
    install_module(
        monkeypatch,
        "extensions.auth.server.dependencies",
        require_auth=lambda: 0,
    )


def _install_projects(monkeypatch: Any) -> None:
    """Install fake parent packages resolving to the real worktree."""
    install_module(monkeypatch, "projects")
    install_module(monkeypatch, "projects.uwuchat")
    install_module(monkeypatch, "projects.uwuchat.server")
    tools = install_module(monkeypatch, "projects.uwuchat.server.tools")
    setattr(tools, "__path__", [_REAL_TOOLS_DIR])
    server_mod = sys.modules["projects.uwuchat.server"]
    setattr(server_mod, "__path__", [_REAL_SERVER_DIR])


def _install_exists(monkeypatch: Any, state: dict[str, Any]) -> None:
    """Pretend model files exist; delegate every other lookup."""
    original = os.path.exists

    def _fake(path: Any) -> bool:
        text = str(path)
        if text.startswith(state["base_path"]):
            return original(path)
        if text.endswith((".safetensors", ".ckpt", ".pt", ".bin")):
            return True
        return original(path)

    monkeypatch.setattr(os.path, "exists", _fake)


def fake_response(state: dict[str, Any]) -> SimpleNamespace:
    """Build the art invoke result dictated by *state*."""
    mode = state["invoke"]
    if isinstance(mode, Exception):
        raise mode
    if mode == "fail-status":
        return SimpleNamespace(status=_FAILED, payload={})
    encoded = base64.b64encode(state["png"]).decode("ascii")
    return SimpleNamespace(
        status=_SUCCEEDED, payload={"images": [encoded]}
    )


def teardown() -> None:
    """Drop real tool modules so later imports resolve the real tree."""
    for name in [
        "projects.uwuchat.server.generated_image_routes",
        "projects.uwuchat.server.tools.image_tools._store",
        "projects.uwuchat.server.tools.image_tools._art",
        "projects.uwuchat.server.tools.image_tools",
    ]:
        sys.modules.pop(name, None)


__all__ = ["fake_response", "install", "make_state", "teardown"]
