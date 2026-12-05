"""Verify scoped Capsize access tokens for UwUChat resource endpoints."""

from __future__ import annotations

import os
from functools import lru_cache

import jwt
from fastapi import HTTPException


def _settings() -> tuple[str, str, str]:
    """Read fixed trusted issuer, JWKS URL, and product audience."""
    issuer = os.environ.get("CAPSIZE_OIDC_ISSUER", "").rstrip("/")
    jwks_url = os.environ.get("CAPSIZE_OIDC_JWKS_URL", "")
    audience = os.environ.get(
        "CAPSIZE_OIDC_AUDIENCE", "capsize-service"
    )
    if not issuer or not jwks_url or not audience:
        raise HTTPException(503, "Capsize sign-in is unavailable")
    return issuer, jwks_url, audience


@lru_cache(maxsize=2)
def _jwk_client(url: str):
    """Cache the configured issuer's bounded JWKS client."""
    return jwt.PyJWKClient(url, timeout=5, lifespan=300)


def verify_capsize_access_token(token: str, required_scope: str) -> dict:
    """Validate signature, issuer, audience, and endpoint scope."""
    issuer, jwks_url, audience = _settings()
    try:
        claims = _decode_signed_token(token, issuer, jwks_url, audience)
    except jwt.PyJWKClientConnectionError as exc:
        raise HTTPException(
            503, "Capsize identity service is unavailable"
        ) from exc
    except jwt.PyJWTError:
        raise HTTPException(401, "Invalid Capsize access token") from None
    if required_scope not in _scopes(claims):
        raise HTTPException(403, "Capsize token lacks required permission")
    return claims


def _decode_signed_token(
    token: str, issuer: str, jwks_url: str, audience: str
) -> dict:
    """Verify a signed JWT using the static trusted JWKS endpoint."""
    _validate_header(token)
    key = _jwk_client(jwks_url).get_signing_key_from_jwt(token).key
    claims = _decode_claims(token, key, issuer, audience)
    _validate_claims(claims, audience)
    return claims


def _validate_header(token: str) -> None:
    """Require the issuer's expected signed JWT form."""
    header = jwt.get_unverified_header(token)
    if header.get("alg") != "RS256" or header.get("typ") != "at+jwt":
        raise jwt.InvalidTokenError("Unsupported token header")


def _decode_claims(token: str, key, issuer: str, audience: str) -> dict:
    """Decode required claims while enforcing the configured trust tuple."""
    return jwt.decode(
        token, key, algorithms=["RS256"], issuer=issuer,
        audience=audience,
        options={
            "require": [
                "exp", "iat", "iss", "sub", "aud", "jti",
                "client_id", "scope",
            ]
        }, leeway=15,
    )


def _validate_claims(claims: dict, audience: str) -> None:
    """Enforce the product's single audience and bounded subject format."""
    if (
        claims.get("aud") != audience
        or not isinstance(claims.get("sub"), str)
        or not claims["sub"]
        or len(claims["sub"]) > 255
        or not isinstance(claims.get("client_id"), str)
    ):
        raise jwt.InvalidTokenError("Unexpected identity claims")


def _scopes(claims: dict) -> set[str]:
    """Parse the issuer's space-delimited scope claim."""
    value = claims.get("scope", "")
    return set(value.split()) if isinstance(value, str) else set()


__all__ = ["verify_capsize_access_token"]
