"""Native authorization-code PKCE flow for the Capsize identity issuer."""

from __future__ import annotations

import base64
import hashlib
import secrets
import time
import webbrowser
from urllib.parse import urlencode

import jwt

from .oidc_callback import (
    receive_authorization_code, start_callback_server,
)
from .oidc_network import request_data, validate_endpoint, validate_issuer

CLIENT_ID = "uwuchat-desktop"
REDIRECT_URI = "http://127.0.0.1:18763/callback"
AUDIENCE = "capsize-service"
IDENTITY_AUDIENCE = CLIENT_ID


def _metadata(issuer: str) -> dict:
    issuer = validate_issuer(issuer)
    value = request_data(issuer + "/.well-known/openid-configuration")
    if value.get("issuer") != issuer:
        raise RuntimeError("Capsize OIDC issuer does not match configuration")
    return _trusted_endpoints(value, issuer)


def _trusted_endpoints(metadata: dict, issuer: str) -> dict:
    keys = ("authorization_endpoint", "token_endpoint", "jwks_uri",
            "userinfo_endpoint", "revocation_endpoint")
    for key in keys:
        value = metadata.get(key)
        if value:
            validate_endpoint(str(value), issuer)
    return metadata


def _random_value(size: int = 32) -> str:
    return base64.urlsafe_b64encode(secrets.token_bytes(size)).decode().rstrip("=")


def _challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode()).digest()
    return base64.urlsafe_b64encode(digest).decode().rstrip("=")


def _authorization_url(metadata: dict, scopes: set[str], state: str,
                       nonce: str, challenge: str) -> str:
    query = urlencode({
        "client_id": CLIENT_ID, "redirect_uri": REDIRECT_URI,
        "response_type": "code", "scope": " ".join(sorted(scopes)),
        "state": state, "nonce": nonce, "code_challenge": challenge,
        "code_challenge_method": "S256", "audience": AUDIENCE,
    })
    return str(metadata["authorization_endpoint"]) + "?" + query


def authorize(issuer: str, scopes: set[str]) -> dict:
    """Authorize once in the system browser and validate its signed identity."""
    metadata = _metadata(issuer)
    scopes = set(scopes) | {"openid"}
    state, nonce, verifier = _random_value(), _random_value(), _random_value(48)
    callback_code = _receive_code(_authorization_url(
        metadata, scopes, state, nonce, _challenge(verifier)
    ), state)
    tokens = _exchange_code(metadata, callback_code, verifier)
    claims = _verify_identity(metadata, tokens.get("id_token", ""), nonce)
    _verify_userinfo(metadata, tokens.get("access_token", ""), claims["sub"])
    return _authorized_session(issuer, scopes, tokens, claims)


def _receive_code(url: str, state: str) -> str:
    server = start_callback_server(state)
    try:
        if not webbrowser.open(url, new=1, autoraise=True):
            raise RuntimeError("Could not open the system browser")
        server_code, error = receive_authorization_code(server)
    except OSError:
        raise RuntimeError("Native sign-in callback address is unavailable") from None
    finally:
        server.server_close()
    if not server_code or error:
        raise RuntimeError("Capsize authorization was not completed")
    return server_code


def _exchange_code(metadata: dict, code: str, verifier: str) -> dict:
    body = urlencode({
        "grant_type": "authorization_code", "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI, "code": code,
        "code_verifier": verifier,
    }).encode()
    result = request_data(str(metadata["token_endpoint"]), body,
                         "application/x-www-form-urlencoded")
    if not result.get("access_token"):
        raise RuntimeError("Capsize did not issue an access token")
    return result


def refresh_session(session: dict) -> dict:
    """Renew one stored token pair using the issuer refresh endpoint."""
    metadata = _metadata(str(session["issuer"]))
    refresh = str(session.get("refresh_token", ""))
    if not refresh:
        raise RuntimeError("Capsize sign-in expired; authorize again")
    body = urlencode({
        "grant_type": "refresh_token", "client_id": CLIENT_ID,
        "refresh_token": refresh,
    }).encode()
    result = request_data(str(metadata["token_endpoint"]), body,
                         "application/x-www-form-urlencoded")
    return _updated_session(session, result)


def _updated_session(session: dict, result: dict) -> dict:
    if not result.get("access_token"):
        raise RuntimeError("Capsize did not renew the access token")
    updated = dict(session)
    updated["access_token"] = str(result["access_token"])
    updated["refresh_token"] = str(result.get("refresh_token") or session.get("refresh_token", ""))
    updated["scope"] = str(result.get("scope") or session["scope"])
    updated["expires_at"] = time.time() + int(result.get("expires_in", 3600))
    if result.get("id_token"):
        updated["id_token"] = str(result["id_token"])
    return updated


def revoke_session(session: dict) -> None:
    """Revoke the stored refresh token at its trusted issuer endpoint."""
    metadata = _metadata(str(session["issuer"]))
    endpoint = metadata.get("revocation_endpoint")
    token = str(session.get("refresh_token") or session.get("access_token", ""))
    if not endpoint or not token:
        return
    body = urlencode({"token": token, "client_id": CLIENT_ID}).encode()
    request_data(str(endpoint), body, "application/x-www-form-urlencoded",
                 allow_empty=True)


def _verify_identity(metadata: dict, token: str, nonce: str) -> dict:
    if not token:
        raise RuntimeError("Capsize did not return an identity token")
    header = jwt.get_unverified_header(token)
    key = _signing_key(metadata, str(header.get("kid", "")))
    claims = jwt.decode(
        token, key=key, algorithms=["RS256"], issuer=metadata["issuer"],
        audience=IDENTITY_AUDIENCE,
        options={"require": ["iss", "exp", "aud", "sub", "nonce"]},
    )
    if not secrets.compare_digest(str(claims.get("nonce", "")), nonce):
        raise RuntimeError("Capsize identity nonce did not match")
    return claims


def _signing_key(metadata: dict, kid: str):
    result = request_data(str(metadata["jwks_uri"]))
    for key_data in result.get("keys", []):
        if key_data.get("kid") == kid and key_data.get("kty") == "RSA":
            return jwt.PyJWK.from_dict(key_data, algorithm="RS256").key
    raise RuntimeError("Capsize signing key was not found")


def _verify_userinfo(metadata: dict, access: str, subject: str) -> None:
    endpoint = metadata.get("userinfo_endpoint")
    if not endpoint:
        return
    profile = request_data(str(endpoint), None, bearer=access)
    if profile.get("sub") != subject or not access:
        raise RuntimeError("Capsize user profile did not match sign-in")


def _authorized_session(issuer: str, scopes: set[str], tokens: dict,
                        claims: dict) -> dict:
    return {
        "issuer": issuer, "client_id": CLIENT_ID,
        "scope": str(tokens.get("scope") or " ".join(sorted(scopes))),
        "access_token": str(tokens["access_token"]),
        "refresh_token": str(tokens.get("refresh_token") or ""),
        "id_token": str(tokens.get("id_token") or ""),
        "subject": str(claims["sub"]),
        "expires_at": time.time() + int(tokens.get("expires_in", 3600)),
    }


__all__ = [
    "AUDIENCE", "CLIENT_ID", "IDENTITY_AUDIENCE", "REDIRECT_URI", "authorize",
    "refresh_session", "revoke_session",
]
