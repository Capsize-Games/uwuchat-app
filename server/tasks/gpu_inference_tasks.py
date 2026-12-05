"""GPU inference-mode switch Celery task.

Enqueued (fire-and-forget) from ``code_mode_service.set_code_mode``
via ``dispatch.send_task`` so the WebSocket RPC toggle returns
immediately — the actual daemon stop/start (multi-second) happens
asynchronously in the task body.

The task is intentionally dumb: it just calls
``gpu_inference_mode.apply_code_mode(enabled)`` and logs the outcome.
The DIALOGUE routing check (Decision B) reads the persisted
``conversation.user_data["code_mode"]`` state directly, so a chat
message arriving while the switch is still in flight simply uses the
model matching the *new* target state once the daemon is ready — the
switch itself self-heals.

Retry policy: a failed switch retries a few times with a short
countdown — the realistic failure modes (docker socket briefly
unavailable, container mid-restart) are transient. The plain body
has no ``self.retry``/``self.request.retries``: transient failures
raise to the caller, whose retry policy applies (Celery
``self.retry`` in the wrapper below, job-queue attempts under the
in-process runner) — the same mapping ``random_chatbot_tasks``
uses. On the final attempt the body reports the terminal error
itself instead of raising.
"""

from __future__ import annotations

from airunner_engine.tasks.celery_app import app
from celery.exceptions import MaxRetriesExceededError
from celery.utils.log import get_task_logger

logger = get_task_logger(__name__)

TASK_NAME = (
    "projects.uwuchat.server.tasks.gpu_inference_tasks."
    "apply_code_mode_gpu_switch"
)


def _is_final_job_attempt() -> bool:
    """Return whether the job runner is on its last attempt."""
    from airunner_engine.tasks.job_runner import current_job

    job = current_job()
    if job is None:
        return False
    return int(job["attempts"]) >= int(job["max_attempts"])


def _terminal_error(enabled: bool) -> dict:
    """Log the terminal switch failure; return its result dict."""
    from projects.uwuchat.server import gpu_inference_mode

    logger.error(
        "GPU switch (enabled=%s) could not reach target state: %s",
        enabled, gpu_inference_mode.current_mode_description(),
    )
    return {"status": "error", "code_mode": enabled}


def run_code_mode_gpu_switch(enabled: bool) -> dict:
    """Apply the GPU daemon state for the target code-mode state.

    Code mode ON  → code daemon loaded, chat daemon stopped.
    Code mode OFF → chat daemon loaded, code daemon stopped.

    Returns ``{"status": "ok" | "error", ...}``. A transient
    failure (exception, or target state not reached) raises so
    the caller's retry policy applies — except on the job
    runner's final attempt, where the terminal error is
    reported in-body so the job completes with a logged error
    instead of leaving retry state dangling.
    """
    from projects.uwuchat.server import gpu_inference_mode

    try:
        ok = gpu_inference_mode.apply_code_mode(enabled)
    except Exception:
        logger.exception("GPU switch (enabled=%s) failed", enabled)
        if _is_final_job_attempt():
            return _terminal_error(enabled)
        raise
    if ok:
        logger.info(
            "GPU switch applied: code_mode=%s (%s)",
            enabled, gpu_inference_mode.current_mode_description(),
        )
        return {"status": "ok", "code_mode": enabled}
    # apply_code_mode never raises — False means the target state
    # was not reached (transient docker API hiccups). Retry via
    # the caller; on the final attempt report the failure.
    if _is_final_job_attempt():
        return _terminal_error(enabled)
    raise RuntimeError("GPU switch did not reach target state")


@app.task(
    bind=True,
    name=TASK_NAME,
    max_retries=3,
    default_retry_delay=15,
    acks_late=True,
)
def apply_code_mode_gpu_switch(self, enabled: bool) -> dict:
    """Celery wrapper for :func:`run_code_mode_gpu_switch`.

    Never raises past the retry budget (a final failure is
    logged and swallowed so a switch failure cannot wedge the
    Celery worker).
    """
    try:
        return run_code_mode_gpu_switch(enabled)
    except Exception:
        try:
            raise self.retry(countdown=15, max_retries=3)
        except MaxRetriesExceededError:
            return _terminal_error(enabled)


def _register_inprocess_handler() -> None:
    """Register the plain body under its Celery task name."""
    from airunner_engine.tasks.job_runner import register_handler

    register_handler(TASK_NAME, run_code_mode_gpu_switch)


_register_inprocess_handler()


__all__ = ["TASK_NAME", "apply_code_mode_gpu_switch"]
