"""Serve generated chat images to their owning account.

Cutover note (P3 wave 2, 2026-11-29): NOT cut over. This
router serves on-disk PNGs to their owner; its only
``airunner_engine`` import is the ``AIRUNNER_BASE_PATH``
constant. Image generation + PNG validation now have engine
surfaces (see ``tools/image_tools/_art.py``), but file
serving itself has no engine HTTP surface, so the import
stays.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from airunner_engine.settings import AIRUNNER_BASE_PATH
from extensions.auth.server.dependencies import require_auth

router = APIRouter()

# Same root ``images.py`` browses; the chat image tool stores its PNGs
# under ``{root}/{account_id}/{YYYYMMDD}/chat_*.png``.
_IMAGES_BASE = Path(AIRUNNER_BASE_PATH) / "art" / "other" / "images"


def _checked_path(account_id: int, date: str, filename: str) -> Path:
    """Return the on-disk path for one image, or raise 404/422."""
    if len(date) != 8 or not date.isdigit():
        raise HTTPException(422, "Date must be YYYYMMDD")
    _checked_name(filename)
    root = (_IMAGES_BASE / str(account_id)).resolve()
    candidate = (root / date / filename).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        raise HTTPException(404, "Image not found") from None
    if not candidate.is_file():
        raise HTTPException(404, "Image not found")
    return candidate


def _checked_name(filename: str) -> None:
    """Reject anything that is not a plain chat_*.png leaf name."""
    if (
        not filename.endswith(".png")
        or "/" in filename
        or "\\" in filename
        or ".." in filename
        or not filename.startswith("chat_")
    ):
        raise HTTPException(422, "Invalid generated image name")


@router.get("/{date}/{filename}")
async def serve_generated_image(
    date: str,
    filename: str,
    account_id: int = Depends(require_auth),
) -> FileResponse:
    """Return one generated chat image owned by the caller."""
    path = _checked_path(account_id, date, filename)
    return FileResponse(str(path), media_type="image/png")


__all__ = ["router"]
