"""Celery hooks for ``UwuchatExtension``."""

from __future__ import annotations

import importlib
import logging

logger = logging.getLogger(__name__)

_TASKS = "projects.uwuchat.server.tasks"

# Periodic schedules live on the project's own periodic_tasks module.
# They are read by name because Beat needs the built dict, not the
# module.
_SCHEDULE_ATTRS = (
    "PERIODIC_EMAIL_SYNC_SCHEDULE",
    "PERIODIC_HEADLESSCODE_POLL_SCHEDULE",
    "PERIODIC_PRIVATE_KNOWLEDGE_SYNC_SCHEDULE",
)


class CeleryHooksMixin:
    """UwUchat's Celery task modules, routes and Beat schedule."""

    def celery_task_modules(self) -> list[str]:
        """Return UwUchat's Celery task modules."""
        return [
            f"{_TASKS}.email_tasks",
            f"{_TASKS}.email_indexing_tasks",
            f"{_TASKS}.periodic_tasks",
            f"{_TASKS}.headlesscode_tasks",
            f"{_TASKS}.headlesscode_poll_tasks",
            f"{_TASKS}.random_chatbot_tasks",
            f"{_TASKS}.gpu_inference_tasks",
            f"{_TASKS}.personal_knowledge_sync",
        ]

    def celery_task_routes(self) -> dict:
        """Return the queue each UwUchat task family runs on.

        Email sync gets its own queue so one large mailbox backfill
        cannot starve everyone else's quick tasks. The headlesscode
        and GPU-inference families are short and must not queue
        behind those backfills, so they stay on ``default``.
        """
        sync = {"queue": "sync"}
        default = {"queue": "default"}
        return {
            f"{_TASKS}.email_tasks.*": sync,
            f"{_TASKS}.periodic_tasks.*": sync,
            f"{_TASKS}.personal_knowledge_sync.*": sync,
            f"{_TASKS}.headlesscode_tasks.*": default,
            f"{_TASKS}.headlesscode_poll_tasks.*": default,
            f"{_TASKS}.gpu_inference_tasks.*": default,
        }

    def celery_beat_schedule(self) -> dict:
        """Return UwUchat's periodic-task schedule."""
        schedule: dict = {}
        module = f"{_TASKS}.periodic_tasks"
        try:
            mod = importlib.import_module(module)
        except ImportError:
            # An empty schedule means email sync and headlesscode
            # polling silently never run. This hid a real outage
            # once already, so it is logged at error level.
            logger.error(
                "%s failed to import — UwUchat periodic tasks "
                "(email sync, headlesscode polling) will never run.",
                module,
                exc_info=True,
            )
            return schedule
        for attr in _SCHEDULE_ATTRS:
            entry = getattr(mod, attr, None)
            if entry:
                schedule.update(entry)
        return schedule
