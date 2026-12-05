"""Your-data routes for a UwUChat Local Node only.

These routes answer only when this process is a Local Node:
the boot path records its config on ``app.state`` and turns
the offline gate on (see ``local_node/boot.py`` and
``local_node/environment.py``). Every other deployment gets
404, so hosted behaviour is unchanged. Backup and restore
call the same functions the command line uses
(``local_node/backup.py`` and ``local_node/restore.py``);
this module only moves the archive over HTTP.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Request,
    UploadFile,
)
from fastapi.responses import FileResponse
from pydantic import BaseModel
from starlette.background import BackgroundTask

from extensions.auth.server.dependencies import require_auth
from projects.uwuchat.local_node.config import (
    LocalNodeConfig,
    resolve_data_dir,
)
from projects.uwuchat.local_node.operator_errors import (
    LocalNodeOperatorError,
)

router = APIRouter()

BACKUP_FILENAME = "uwuchat-backup.tar"


class LocalDataInfo(BaseModel):
    """Where this Local Node keeps the user's chats."""

    data_dir: str
    log_path: str | None


class RestoreResult(BaseModel):
    """What one finished restore put back, in plain fields."""

    restored: bool
    backup_created_at: str


def _env_config() -> LocalNodeConfig | None:
    """Return the node config named by the environment."""
    from airunner_engine.conf.env_flags import is_offline_mode

    if not is_offline_mode():
        return None
    base = os.environ.get("AIRUNNER_BASE_PATH", "").strip()
    if base:
        return LocalNodeConfig(data_dir=Path(base))
    data = resolve_data_dir(
        None, os.environ, Path.home(), sys.platform
    )
    return LocalNodeConfig(data_dir=data)


def _local_config(request: Request) -> LocalNodeConfig:
    """Return this node's config, or 404 when not local."""
    config = getattr(
        request.app.state, "local_node_config", None
    )
    if isinstance(config, LocalNodeConfig):
        return config
    fallback = _env_config()
    if fallback is None:
        raise HTTPException(status_code=404, detail="Not found")
    return fallback


def _reset_engine() -> None:
    """Drop pooled database connections in this process."""
    from airunner_engine.database.session import reset_engine

    reset_engine()


@router.get("/info", response_model=LocalDataInfo)
async def local_data_info(
    request: Request,
    _account_id: int = Depends(require_auth),
) -> LocalDataInfo:
    """Show the folder where chats are kept on this computer."""
    config = _local_config(request)
    return LocalDataInfo(
        data_dir=str(config.data_dir),
        log_path=_log_path(Path(config.data_dir)),
    )


def _log_path(data_dir: Path) -> str | None:
    """Return the node's log file path when one exists."""
    for candidate in (
        data_dir / "logs" / "node.log",
        data_dir / "node.log",
    ):
        if candidate.is_file():
            return str(candidate)
    return None


def _backup_response(config: LocalNodeConfig) -> FileResponse:
    """Make one backup with ``create_backup``; stream it."""
    from projects.uwuchat.local_node.backup import create_backup

    work = Path(tempfile.mkdtemp(prefix="uwuchat-backup-"))
    out = work / BACKUP_FILENAME
    try:
        create_backup(config, out)
    except LocalNodeOperatorError as exc:
        shutil.rmtree(work, ignore_errors=True)
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return FileResponse(
        str(out),
        media_type="application/x-tar",
        filename=BACKUP_FILENAME,
        background=BackgroundTask(
            shutil.rmtree, str(work), ignore_errors=True
        ),
    )


@router.get("/backup")
async def download_backup(
    request: Request,
    _account_id: int = Depends(require_auth),
) -> FileResponse:
    """Send one backup file made by ``create_backup``."""
    return _backup_response(_local_config(request))


def _save_upload(upload: UploadFile, dest: Path) -> None:
    """Copy one uploaded backup file to *dest*."""
    with dest.open("wb") as stream:
        shutil.copyfileobj(upload.file, stream)


def _dispose_node_engine(request: Request) -> None:
    """Close the boot engine so nothing holds the old file."""
    engine = getattr(
        request.app.state, "local_node_engine", None
    )
    if engine is not None:
        engine.dispose()


def _restore(
    request: Request, config: LocalNodeConfig, source: Path
) -> dict:
    """Restore with idle connections; the CLI stops the node.

    The command line asks the owner to stop the node first
    so nothing holds the database file. Over HTTP the node
    is this process, so its pooled connections are closed
    instead, then the same ``restore_backup`` runs.
    """
    from projects.uwuchat.local_node.restore import (
        restore_backup,
    )

    _dispose_node_engine(request)
    _reset_engine()
    try:
        return restore_backup(config, source, force=True)
    finally:
        _reset_engine()


def _restore_upload(
    request: Request,
    config: LocalNodeConfig,
    upload: UploadFile,
) -> dict:
    """Save one uploaded backup and restore from it."""
    handle, name = tempfile.mkstemp(
        prefix="uwuchat-restore-", suffix=".tar"
    )
    os.close(handle)
    source = Path(name)
    try:
        _save_upload(upload, source)
        return _restore(request, config, source)
    finally:
        source.unlink(missing_ok=True)


@router.post("/restore", response_model=RestoreResult)
async def upload_restore(
    request: Request,
    upload: Annotated[UploadFile, File()],
    _account_id: int = Depends(require_auth),
) -> RestoreResult:
    """Put back a backup file made by ``create_backup``."""
    try:
        manifest = _restore_upload(
            request, _local_config(request), upload
        )
    except LocalNodeOperatorError as exc:
        raise HTTPException(
            status_code=400, detail=str(exc)
        ) from exc
    return RestoreResult(
        restored=True,
        backup_created_at=str(manifest.get("created_at", "")),
    )
