"""UwUChat greeting alias routes (WS-RPC only).

Defines no HTTP endpoints. Importing this module runs the
``@_rpc_register`` call in :mod:`greeting_rpc`, mirroring
``host_exec_routes.py``.
"""

from __future__ import annotations

import importlib

from fastapi import APIRouter

router = APIRouter()

importlib.import_module(f"{__package__}.greeting_rpc")
