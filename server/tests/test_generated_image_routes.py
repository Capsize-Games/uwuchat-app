"""Tests for the generated chat image bytes route (stubbed)."""

from __future__ import annotations

import asyncio
import importlib
from typing import Any

import pytest

from server.tests import image_tool_fakes as fakes


@pytest.fixture
def routes(monkeypatch: pytest.MonkeyPatch, tmp_path: Any) -> Any:
    """Install stubs and import the real routes module."""
    state = fakes.make_state(tmp_path)
    # Drop any real modules imported earlier in the session (e.g. by
    # app-construction tests): import_module returns the cached copy,
    # whose globals are bound to the real engine instead of the fakes.
    fakes.teardown()
    fakes.install(monkeypatch, state)
    module = importlib.import_module(
        "projects.uwuchat.server.generated_image_routes"
    )
    yield module
    fakes.teardown()


def _stored_png(tmp_path: Any, owner: str = "7") -> Any:
    """Write one PNG into the fake account image store."""
    target = (
        tmp_path / "art" / "other" / "images" / owner / "20240102"
        / "chat_11_ab12cd34.png"
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"fake-png-bytes")
    return target


def test_serves_owned_image(routes: Any, tmp_path: Any) -> None:
    """The owning account receives its PNG with the image MIME."""
    target = _stored_png(tmp_path)
    response = asyncio.run(
        routes.serve_generated_image("20240102", target.name, 7)
    )
    assert response.path == str(target)
    assert response.media_type == "image/png"


def test_missing_file_is_404(routes: Any) -> None:
    """An unknown filename raises 404, not a server error."""
    try:
        routes._checked_path(7, "20240102", "chat_11_nope.png")
    except Exception as exc:
        assert exc.status_code == 404
    else:
        raise AssertionError("expected HTTPException")


def test_bad_date_is_422(routes: Any) -> None:
    """A non-YYYYMMDD date component is rejected."""
    try:
        routes._checked_path(7, "2024-01-02", "chat_11_ab.png")
    except Exception as exc:
        assert exc.status_code == 422
    else:
        raise AssertionError("expected HTTPException")


@pytest.mark.parametrize(
    "filename",
    [
        "../20240102/chat_11_ab.png",
        "20240102/chat_11_ab.png",
        "..\\chat_11_ab.png",
        "chat_11_ab.jpg",
        "avatar.png",
    ],
)
def test_bad_filename_is_422(routes: Any, filename: str) -> None:
    """Traversal, separators, and non-chat PNGs are rejected."""
    try:
        routes._checked_path(7, "20240102", filename)
    except Exception as exc:
        assert exc.status_code == 422
    else:
        raise AssertionError("expected HTTPException")


def test_other_account_is_isolated(
    routes: Any, tmp_path: Any
) -> None:
    """One account cannot fetch another account's image path."""
    _stored_png(tmp_path, owner="7")
    try:
        routes._checked_path(9, "20240102", "chat_11_ab12cd34.png")
    except Exception as exc:
        assert exc.status_code == 404
    else:
        raise AssertionError("expected HTTPException")
