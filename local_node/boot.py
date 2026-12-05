"""Local Node boot sequence and loopback serving.

Boot order is the contract: private data directory, node
environment (offline gate, in-process task runner, SQLite
URL, single tenancy — this process only), cached-engine
reset so the new URL is honored, squashed SQLite baseline,
the existing application factory unchanged, then the
remaining ORM schema. ``serve`` binds loopback only; the
host was already validated at config resolution and is
re-checked here so a hand-built config cannot widen it.
"""

from __future__ import annotations

import importlib
import logging
import os
import threading
from types import TracebackType
from typing import Self

import sqlalchemy as sa
from fastapi import FastAPI

from projects.uwuchat.local_node.config import (
    LocalNodeConfig,
    require_loopback_host,
)
from projects.uwuchat.local_node.database import (
    ensure_full_schema,
    init_local_database,
)
from projects.uwuchat.local_node.environment import (
    PreviousEnv,
    apply_local_environment,
    restore_environment,
)
from projects.uwuchat.local_node.friendly_start import (
    announce_when_ready,
    write_node_json,
)
from projects.uwuchat.local_node.llm_backend import (
    register_node_llm,
)
from projects.uwuchat.local_node.model_routes import (
    router as model_router,
)

logger = logging.getLogger(__name__)

_WS_MAX_SIZE = 16 * 1024 * 1024


def _reset_engine_state() -> None:
    """Drop cached settings/engines so new env values take effect."""
    from airunner_engine.database.session import reset_engine

    reset_engine()


def _engage_offline_gate() -> None:
    """Assert the offline master gate reads on in this process."""
    from airunner_engine.conf.env_flags import is_offline_mode

    if not is_offline_mode():
        raise RuntimeError(
            "Local Node boot failed: the offline master gate "
            "(AIRUNNER_OFFLINE_MODE=1) did not engage"
        )


def _create_app() -> FastAPI:
    """Construct the existing application via its own factory."""
    from airunner_engine.api.server import create_app

    return create_app()


def _include_before_catch_all(app: FastAPI) -> None:
    """Mount local-model routes ahead of the catch-all mount.

    The engine factory ends with a root mount that swallows
    every path; appended routes would never be reached.
    """
    routes, before = app.router.routes, len(app.router.routes)
    app.include_router(
        model_router,
        prefix="/api/v1/uwuchat/local-model",
        tags=["local-model"],
    )
    added = routes[before:]
    mount_at = next(
        (i for i, r in enumerate(routes[:before])
         if type(r).__name__ == "Mount" and r.path in {"", "/"}),
        before,
    )
    del routes[before:]
    routes[mount_at:mount_at] = added


class LocalNode:
    """One booted (or bootable) single-tenant Local Node."""

    def __init__(self, config: LocalNodeConfig) -> None:
        """Bind the resolved config; nothing boots yet."""
        self._config = config
        self._app: FastAPI | None = None
        self._engine: sa.Engine | None = None
        self._previous_env: PreviousEnv | None = None

    @property
    def config(self) -> LocalNodeConfig:
        """Return this node's resolved configuration."""
        return self._config

    @property
    def app(self) -> FastAPI | None:
        """Return the built application, or ``None`` before boot."""
        return self._app

    @property
    def engine(self) -> sa.Engine | None:
        """Return the node database engine, or ``None`` pre-boot."""
        return self._engine

    def _ensure_data_dir(self) -> None:
        """Create the data directory user-only when missing."""
        os.makedirs(self._config.data_dir, mode=0o700, exist_ok=True)
        try:
            os.chmod(self._config.data_dir, 0o700)
        except OSError:
            pass

    def _boot_sequence(self) -> tuple[FastAPI, int]:
        """Run the boot steps; return the app and table count."""
        _engage_offline_gate()
        _reset_engine_state()
        self._engine = init_local_database(self._config)
        app = _create_app()
        return app, len(ensure_full_schema(self._engine))

    def build_app(self) -> FastAPI:
        """Boot the node posture and construct the application."""
        if self._app is not None:
            return self._app
        self._ensure_data_dir()
        self._previous_env = apply_local_environment(self._config)
        try:
            app, table_count = self._boot_sequence()
        except Exception:
            self.close()
            raise
        app.state.local_node_config = self._config
        # The your-data restore route disposes this engine so
        # no connection holds the database file it replaces.
        app.state.local_node_engine = self._engine
        rpc_module = importlib.import_module(
            "projects.uwuchat.local_node.model_rpc"
        )
        app.state.local_model_rpc = rpc_module

        _include_before_catch_all(app)
        backend = register_node_llm(
            app, data_dir=self._config.data_dir
        )
        if backend is not None:
            logger.info(
                "Local Node LLM backend: %s (%s)",
                backend.provider,
                backend.model,
            )
        self._app = app
        logger.info(
            "Local Node booted at %s (%d tables, %s)",
            self._config.origin,
            table_count,
            self._config.db_path,
        )
        return app

    def serve(self, open_browser: bool = True) -> None:
        """Serve the booted application on loopback (blocking)."""
        require_loopback_host(self._config.host)
        import uvicorn

        app = self.build_app()
        write_node_json(self._config)
        threading.Thread(
            target=announce_when_ready,
            args=(self._config, open_browser),
            daemon=True,
        ).start()
        uvicorn.run(
            app,
            host=self._config.host,
            port=self._config.port,
            ws_max_size=_WS_MAX_SIZE,
        )

    def close(self) -> None:
        """Dispose the engine and restore the prior environment."""
        if self._engine is not None:
            self._engine.dispose()
            self._engine = None
        self._app = None
        if self._previous_env is not None:
            restore_environment(self._previous_env)
            self._previous_env = None
            _reset_engine_state()

    def __enter__(self) -> Self:
        """Boot on context entry and return the node."""
        self.build_app()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Close the node on context exit."""
        self.close()


__all__ = ["LocalNode"]
