"""Bounded, redirect-free requests for the configured OIDC issuer."""

from __future__ import annotations

import json
import ipaddress
from urllib.error import HTTPError, URLError
from typing import Any
from urllib.parse import urlsplit
from urllib.request import (
    HTTPRedirectHandler, ProxyHandler, Request, build_opener,
)


class _NoRedirect(HTTPRedirectHandler):
    """Do not follow issuer redirects while handling login credentials."""

    def redirect_request(self, request, response, code, message, url):
        return None


def _is_loopback(host: str) -> bool:
    """Return whether an issuer hostname is loopback-only."""
    if host.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def validate_issuer(issuer: str) -> str:
    """Validate a configured HTTPS issuer or loopback HTTP issuer."""
    parsed = urlsplit(issuer.rstrip("/"))
    safe = parsed.scheme == "https" or (
        parsed.scheme == "http" and _is_loopback(parsed.hostname or "")
    )
    if not safe or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Use a trusted HTTPS or loopback OIDC issuer")
    if parsed.query or parsed.fragment:
        raise ValueError("OIDC issuer cannot contain query or fragment")
    return issuer.rstrip("/")


def validate_endpoint(url: str, issuer: str) -> str:
    """Restrict discovery endpoints to the configured issuer origin."""
    candidate = urlsplit(url)
    base = urlsplit(issuer)
    if (candidate.scheme, candidate.netloc) != (base.scheme, base.netloc):
        raise ValueError("OIDC discovery endpoint changed issuer origin")
    return url


def request_data(url: str, body: bytes | None = None,
                 content_type: str = "application/json",
                 bearer: str | None = None,
                 allow_empty: bool = False,
                 method: str | None = None) -> Any:
    """Read bounded JSON from an issuer endpoint without following redirects."""
    verb = method or ("POST" if body is not None else "GET")
    if verb not in {"GET", "POST", "DELETE"}:
        raise ValueError("Unsupported OIDC HTTP method")
    request = Request(url, data=body, method=verb, headers={
        "Accept": "application/json", "Content-Type": content_type,
        "Cache-Control": "no-store",
    })
    if bearer:
        request.add_header("Authorization", "Bearer " + bearer)
    return _read_json(request, allow_empty)


def _read_json(request: Request, allow_empty: bool) -> Any:
    opener = build_opener(ProxyHandler({}), _NoRedirect())
    try:
        with opener.open(request, timeout=20) as response:
            raw = response.read(1_000_001)
            value = {} if allow_empty and not raw else json.loads(raw)
    except (HTTPError, URLError, TimeoutError, ValueError):
        raise RuntimeError("Capsize sign-in request failed") from None
    if not isinstance(value, (dict, list)):
        raise RuntimeError("Capsize returned an invalid sign-in response")
    return value


__all__ = ["request_data", "validate_endpoint", "validate_issuer"]
