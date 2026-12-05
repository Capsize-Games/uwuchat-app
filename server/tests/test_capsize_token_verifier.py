"""Cryptographic and scope checks for trusted Capsize access tokens."""

import datetime
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException

from projects.uwuchat_hosted.server.capsize_identity import token_verifier

_ISSUER = "https://identity.example.invalid"
_AUDIENCE = "capsize-service"


@pytest.fixture()
def signed_identity(monkeypatch: pytest.MonkeyPatch):
    """Create a local RS256 key and pin verifier config to it."""
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    monkeypatch.setenv("CAPSIZE_OIDC_ISSUER", _ISSUER)
    monkeypatch.setenv("CAPSIZE_OIDC_JWKS_URL", "https://jwks.invalid")
    monkeypatch.setenv("CAPSIZE_OIDC_AUDIENCE", _AUDIENCE)
    monkeypatch.setattr(
        token_verifier, "_jwk_client",
        lambda _url: SimpleNamespace(
            get_signing_key_from_jwt=lambda _token: SimpleNamespace(
                key=private.public_key()
            )
        ),
    )
    return private


def _token(private, *, issuer=_ISSUER, scope="uwuchat:chat") -> str:
    """Sign a short-lived test access token with required OIDC claims."""
    now = datetime.datetime.now(datetime.timezone.utc)
    return jwt.encode(
        {
            "iss": issuer, "sub": "opaque-subject",
            "aud": _AUDIENCE, "jti": "one-time-test-id",
            "client_id": "uwuchat-desktop",
            "iat": now, "exp": now + datetime.timedelta(minutes=2),
            "scope": scope,
        },
        private,
        algorithm="RS256",
        headers={"typ": "at+jwt", "kid": "synthetic"},
    )


def test_valid_signed_access_token_and_required_scope(signed_identity) -> None:
    token = _token(signed_identity, scope="profile uwuchat:chat")
    claims = token_verifier.verify_capsize_access_token(
        token, "uwuchat:chat"
    )
    assert claims["sub"] == "opaque-subject"


def test_wrong_issuer_is_rejected(signed_identity) -> None:
    token = _token(signed_identity, issuer="https://other.invalid")
    with pytest.raises(HTTPException) as error:
        token_verifier.verify_capsize_access_token(token, "uwuchat:chat")
    assert error.value.status_code == 401


def test_missing_scope_is_forbidden(signed_identity) -> None:
    token = _token(signed_identity, scope="profile")
    with pytest.raises(HTTPException) as error:
        token_verifier.verify_capsize_access_token(token, "uwuchat:link")
    assert error.value.status_code == 403
