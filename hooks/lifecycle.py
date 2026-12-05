"""Lifecycle hooks for ``UwuchatExtension``."""

from __future__ import annotations

import importlib
import logging

logger = logging.getLogger(__name__)


class LifecycleHooksMixin:
    """UwUchat's startup/shutdown work."""

    def ready(self) -> None:
        """Import UwUchat's tool modules and register its startup
        signal handlers.

        The framework's own eager-import fallback (bottom of
        tool_registry.py) only fires when AIRUNNER_PROJECT is set,
        which it currently isn't anywhere in this deployment's
        config - so project tools were silently never registered in
        the running server, despite registering correctly in every
        isolated test (the exact failure mode the Celery hooks'
        celery_beat_schedule already warns about). Importing here -
        the same way extensions/fastsearch's ready() does - doesn't
        depend on that.
        """
        try:
            importlib.import_module("projects.uwuchat.server.tools")
        except ImportError:
            logger.error(
                "projects.uwuchat.server.tools failed to import - "
                "UwUchat's own tools will not be callable.",
                exc_info=True,
            )
        from projects.uwuchat.lifecycle import register_startup_signals

        register_startup_signals()

    def start_background_tasks(self):
        """Start UwUchat's background asyncio tasks."""
        from projects.uwuchat.lifecycle import start_background_tasks

        return start_background_tasks()

    async def stop_background_tasks(self, tasks) -> None:
        """Stop UwUchat's background asyncio tasks."""
        from projects.uwuchat.lifecycle import stop_background_tasks

        await stop_background_tasks(tasks)
