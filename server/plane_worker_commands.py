"""Own-worker supervision primitives for the control plane.

Pause/resume/kill scoped to UwUChat's own Celery workers only —
never another agent's. The Celery control object is injected by the
caller (production passes ``celery_app.control``, tests pass a
fake), so this module imports no broker client and stays hermetic.

Pause uses the broker's consumer list (``cancel_consumer`` /
``add_consumer``): queued work waits, in-flight tasks finish, and no
task preamble needs editing. Results are bounded dicts with
redacted error text, never raw tracebacks or paths beyond the
fixed state directory.

Killing one job goes through the same injected seam: Celery
mode revokes via the injected control object; in-process
mode (``AIRUNNER_TASK_RUNNER=inprocess``, no broker) revokes
via an injected ``revoke`` callable when given, else the
job-queue dispatcher default. Either way this module still
imports no broker client at module level.
"""
from __future__ import annotations

import os
import stat
from collections.abc import Callable
from pathlib import Path
from typing import Any

from projects.uwuchat.server.plane_events import redact

WORKER_QUEUES = ("celery", "sync")
PAUSE_SENTINEL = "workers-paused"
DETAIL_LIMIT = 240


def _result(ok: bool, detail: str) -> dict:
    """One bounded supervision result."""
    return {"ok": ok, "detail": redact(detail[:DETAIL_LIMIT])}


def _sentinel(state_dir: Path) -> Path:
    return Path(state_dir) / PAUSE_SENTINEL


def pause_workers(
    control: Any, state_dir: Path, queues: tuple = WORKER_QUEUES
) -> dict:
    """Stop consumption on our queues; in-flight tasks finish."""
    try:
        for queue in queues:
            control.cancel_consumer(queue)
        target = _sentinel(state_dir)
        target.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            os.write(fd, b"paused\n")
        finally:
            os.close(fd)
        os.chmod(target, 0o600)
    except Exception as exc:
        return _result(False, "pause failed: %s" % exc)
    return _result(True, "consumption paused")


def resume_workers(
    control: Any, state_dir: Path, queues: tuple = WORKER_QUEUES
) -> dict:
    """Resume consumption on our queues; missing flag is a no-op."""
    try:
        for queue in queues:
            control.add_consumer(queue)
        try:
            _sentinel(state_dir).unlink()
        except FileNotFoundError:
            pass
    except Exception as exc:
        return _result(False, "resume failed: %s" % exc)
    return _result(True, "consumption resumed")


def workers_paused(state_dir: Path) -> bool:
    """Whether our workers are currently flagged paused."""
    try:
        info = os.lstat(_sentinel(state_dir))
    except OSError:
        return False
    return stat.S_ISREG(info.st_mode) and not stat.S_ISLNK(info.st_mode)


def _inprocess_revoke(job_id: str) -> bool:
    """Revoke one job on the in-DB queue (no broker involved)."""
    from airunner_engine.tasks.dispatch import revoke_task

    return revoke_task(job_id)


def _celery_revoke(control: Any) -> Callable[[str], bool]:
    """Wrap the injected Celery control as a revoke callable."""

    def _revoke(job_id: str) -> bool:
        control.revoke(job_id, terminate=True)
        return True

    return _revoke


def _resolve_kill(
    control: Any, revoke: Callable[[str], bool] | None,
) -> Callable[[str], bool]:
    """Pick the revoke callable behind the injected seam."""
    if revoke is not None:
        return revoke
    from airunner_engine.tasks.dispatch import inprocess_enabled

    if inprocess_enabled():
        return _inprocess_revoke
    return _celery_revoke(control)


def kill_worker(
    control: Any, job_id: str,
    revoke: Callable[[str], bool] | None = None,
) -> dict:
    """Revoke one own-worker job with SIGTERM semantics.

    Injected *revoke* wins (the hermetic seam tests use);
    otherwise in-process mode revokes on the job queue and
    Celery mode uses the injected *control*, as before.
    """
    if not job_id or len(job_id) > 256:
        return _result(False, "invalid job id")
    try:
        revoked = _resolve_kill(control, revoke)(job_id)
    except Exception as exc:
        return _result(False, "kill failed: %s" % exc)
    if not revoked:
        return _result(False, "kill failed: unknown job")
    return _result(True, "job %s revoked" % job_id)


__all__ = [
    "WORKER_QUEUES",
    "kill_worker",
    "pause_workers",
    "resume_workers",
    "workers_paused",
]
