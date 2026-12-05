"""SQLite schema creation for the Local Node.

Two steps, ordered by import timing: the squashed core
baseline (:func:`init_local_database`) can run before the app
exists, while the remaining ORM tables only register on the
shared metadata once ``create_app`` has imported the route
and extension modules that own them — so
:func:`ensure_full_schema` runs after app construction. Both
are no-ops for tables that already exist, which makes every
restart of the node safe against its own data directory.
"""

from __future__ import annotations

from types import ModuleType

import sqlalchemy as sa

from projects.uwuchat.local_node.config import LocalNodeConfig


def init_local_database(config: LocalNodeConfig) -> sa.Engine:
    """Create the squashed core schema; return the node engine."""
    from airunner_engine.database.sqlite_baseline import (
        init_sqlite_database,
    )

    return init_sqlite_database(config.db_path)


def _import_model_modules(package: ModuleType) -> None:
    """Import every model module under one models package."""
    import importlib
    import pkgutil

    prefix = f"{package.__name__}."
    for info in pkgutil.walk_packages(package.__path__, prefix):
        importlib.import_module(info.name)


def _register_all_models() -> None:
    """Register every ORM model on the shared metadata.

    Some models are only imported lazily inside request
    handlers (push subscriptions, posts), so app construction
    alone does not register them; without this walk their
    tables never exist on SQLite and the handlers 500.
    """
    import airunner_engine.database.models as engine_models

    import projects.uwuchat.server.models as product_models

    _import_model_modules(engine_models)
    _import_model_modules(product_models)


def ensure_full_schema(engine: sa.Engine) -> tuple[str, ...]:
    """Create every registered ORM table still missing.

    Returns the database's table names after creation. Must be
    called after the application was constructed so extension
    and product models are part of the shared metadata.
    """
    from airunner_engine.database.base import Base

    _register_all_models()
    Base.metadata.create_all(engine, checkfirst=True)
    return tuple(sorted(sa.inspect(engine).get_table_names()))


__all__ = ["ensure_full_schema", "init_local_database"]
