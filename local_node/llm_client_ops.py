"""Put/remove the node chat client on a booted app.

Split out of ``llm_backend`` to keep that module within the
file-size limit; resolution stays there.
"""

from __future__ import annotations

from typing import Any

from projects.uwuchat.local_node.llm_backend import NodeLLMBackend

_MODES = ("default", "local_fallback")


def _routes() -> list[Any]:
    """Return the LLM routes the node client answers for."""
    from airunner_engine.contract_enums import ModelService
    from airunner_engine.runtimes.contracts import RuntimeKind
    from airunner_engine.runtimes.registry import RuntimeRoute

    return [
        RuntimeRoute(
            RuntimeKind.LLM,
            provider=ModelService.LOCAL.value,
            deployment_mode=mode,
        )
        for mode in _MODES
    ]


def register_client(app: Any, backend: NodeLLMBackend) -> Any:
    """Register the direct client on the app's LLM routes."""
    from airunner_engine.runtimes.direct_llm_client import (
        DirectLLMClient,
    )

    client = DirectLLMClient(
        provider=backend.provider,
        model=backend.model,
        base_url=backend.base_url,
        api_key=backend.api_key,
    )
    for route in _routes():
        app.state.runtime_registry.register(route, client)
    return client


def clear_client(app: Any) -> None:
    """Remove the node chat client from the app, if present."""
    registry = getattr(app.state, "runtime_registry", None)
    if registry is None:
        return
    for route in _routes():
        registry.unregister(route)
    app.state.local_node_llm = None


__all__ = ["clear_client", "register_client"]
