"""Product spelling for the engine chatbot-greeting WS-RPC.

The shipped client sends ``POST /api/v1/llm/uwu-greeting``.
That product name belongs here, not in the engine: this module
registers the same engine handler under the product spelling.
No second implementation exists.
"""

from __future__ import annotations

from airunner_engine.api.routes.events import _rpc_register
from airunner_engine.api.routes.rpc_handlers import (
    _rpc_persist_chatbot_greeting,
)

legacy_greeting_rpc = _rpc_register(
    "POST", "/api/v1/llm/uwu-greeting"
)(_rpc_persist_chatbot_greeting)

__all__ = ["legacy_greeting_rpc"]
