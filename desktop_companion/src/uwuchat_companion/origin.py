"""Validation for the one trusted UwUchat web origin."""

from __future__ import annotations

import ipaddress
from urllib.parse import urlsplit, urlunsplit


def _is_loopback(host: str) -> bool:
    """Return whether a hostname is a loopback address or localhost."""
    if host.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def normalize_origin(value: str) -> str:
    """Accept HTTPS origins and HTTP loopback origins only."""
    parsed = urlsplit(value.strip())
    if parsed.scheme not in {"https", "http"} or not parsed.hostname:
        raise ValueError("Use an HTTPS origin or an HTTP loopback origin.")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError(
            "Origin cannot contain credentials, query, or fragment."
        )
    if parsed.path not in {"", "/"}:
        raise ValueError("Pass an origin only; the companion route is added.")
    if parsed.scheme == "http" and not _is_loopback(parsed.hostname):
        raise ValueError("Unencrypted HTTP is allowed for loopback only.")
    try:
        parsed.port
    except ValueError as error:
        raise ValueError("Origin contains an invalid port.") from error
    return urlunsplit((parsed.scheme, parsed.netloc, "", "", ""))


def default_api_origin(frontend_origin: str) -> str:
    """Use the local API port for Vite dev; otherwise keep the same origin."""
    parsed = urlsplit(frontend_origin)
    if parsed.scheme != "http" or not _is_loopback(parsed.hostname or ""):
        return frontend_origin
    try:
        is_vite = parsed.port == 5173
    except ValueError:
        return frontend_origin
    if not is_vite:
        return frontend_origin
    host = parsed.hostname or "127.0.0.1"
    if ":" in host:
        host = f"[{host}]"
    return f"http://{host}:8080"
