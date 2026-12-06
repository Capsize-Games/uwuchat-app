"""Discover Capsize OIDC configuration from the target API origin."""

from __future__ import annotations

from typing import Any

from .oidc_network import request_data
from .origin import normalize_origin


def fetch_capsize_oidc_config(api_origin: str) -> dict[str, Any]:
    """Fetch ``/api/v1/auth/capsize/config``; return disabled on failure."""
    url = api_origin.rstrip("/") + "/api/v1/auth/capsize/config"
    try:
        data = request_data(url)
    except (RuntimeError, ValueError, OSError):
        return {"enabled": False, "issuer": ""}
    if not isinstance(data, dict):
        return {"enabled": False, "issuer": ""}
    return data


def resolve_oidc_issuer(
    explicit_issuer: str | None, api_origin: str,
) -> str:
    """Resolve the OIDC issuer from CLI flag or server discovery config.

    Returns an empty string when ``--oidc-issuer`` was omitted and the
    server reports Capsize OIDC is disabled (or unavailable). Raises
    ``ValueError`` when an explicitly supplied or advertised issuer is
    not a valid origin.
    """
    if explicit_issuer:
        return normalize_origin(explicit_issuer)
    cfg = fetch_capsize_oidc_config(api_origin)
    if not cfg.get("enabled"):
        return ""
    raw_issuer = str(cfg.get("issuer") or "").strip()
    if not raw_issuer:
        return ""
    try:
        return normalize_origin(raw_issuer)
    except ValueError:
        return ""


__all__ = ["fetch_capsize_oidc_config", "resolve_oidc_issuer"]
