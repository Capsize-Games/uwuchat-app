"""UwUchat extension configuration.

Registers UwUchat with the engine's extension system so the engine does
not have to name UwUchat's modules itself. Enable by adding
``projects.uwuchat.config`` to ``AIRUNNER_EXTENSIONS``.

Route, model and middleware auto-discovery are deliberately off: those
are still wired by ``api/server_routes*.py`` and the existing model
imports. Turning them on here would register everything twice. They get
switched on as that older wiring is removed — see
``plans/repo-separation.md`` phases 1 and 2.

Hook implementations live in ``hooks/`` (one mixin per concern,
mirroring the engine's own ``extensions/hooks/`` split) once they grew
past this file's line cap.
"""

from __future__ import annotations

from airunner_engine.extensions.config import ExtensionConfig
from projects.uwuchat.hooks.celery import CeleryHooksMixin
from projects.uwuchat.hooks.lifecycle import LifecycleHooksMixin
from projects.uwuchat.hooks.pipeline import PipelineHooksMixin
from projects.uwuchat.hooks.routes import RouteHooksMixin
from projects.uwuchat.hooks.tools import ToolHooksMixin


class UwuchatExtension(
    CeleryHooksMixin,
    RouteHooksMixin,
    ToolHooksMixin,
    PipelineHooksMixin,
    LifecycleHooksMixin,
    ExtensionConfig,
):
    """UwUchat, as an extension of the AIRunner engine."""

    name = "uwuchat"
    label = "UwUchat"
    description = "The UwUchat product built on the AIRunner engine."

    autodiscover_routes = False
    autodiscover_models = False
    autodiscover_middleware = False
