"""Cryptographic and origin checks for explicit paired-instance sync."""

import base64
import json
import os
from argparse import Namespace
from uuid import uuid4

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from pydantic import ValidationError

from projects.uwuchat.server.portable import peer_trust, sync_cli
from projects.uwuchat.server.portable.bundle_schema import PortableBundle
from projects.uwuchat.server.portable.codec import character_revision
from projects.uwuchat.server.portable.conversation_schema import (
    PortableConversation,
)
from projects.uwuchat.server.portable.signed_schema import SignedSnapshot
from projects.uwuchat.server.portable.signed_snapshot import (
    sign_snapshot,
    verify_snapshot,
)
from projects.uwuchat.server.portable.signing_keys import (
    key_id,
    load_private_key,
    public_key_bytes,
)
from projects.uwuchat.server.portable.sync_cli import _token, normalize_origin


def _bundle() -> PortableBundle:
    """Create a minimal synthetic owner snapshot for signature checks."""
    identity = {
        "portable_id": str(uuid4()), "name": "Fixture",
        "botname": "Fixture", "bot_personality": "curious",
        "backstory": "", "gender": "", "species": None,
        "identity_core": {"bio": "Synthetic."},
    }
    return PortableBundle(
        format="uwuchat.character", schema_version=1,
        revision=character_revision(identity), character=identity,
    )


def test_signature_covers_complete_bundle_and_requires_pinned_key() -> None:
    """Content edits and a different instance key invalidate a snapshot."""
    signer = Ed25519PrivateKey.generate()
    other = Ed25519PrivateKey.generate()
    envelope = sign_snapshot(_bundle(), signer)
    public = public_key_bytes(signer)
    assert verify_snapshot(envelope, public)
    assert not verify_snapshot(envelope, public_key_bytes(other))
    changed = envelope.model_copy(update={
        "bundle": envelope.bundle.model_copy(update={
            "conversations": [PortableConversation(source_id=uuid4())]
        })
    })
    assert not verify_snapshot(changed, public)


def test_snapshot_does_not_accept_embedded_trust_key() -> None:
    """An envelope cannot establish trust with an embedded public key."""
    envelope = sign_snapshot(_bundle(), Ed25519PrivateKey.generate())
    with pytest.raises(ValidationError):
        SignedSnapshot.model_validate({
            **envelope.model_dump(), "public_key": "untrusted"
        })


@pytest.mark.parametrize("origin", [
    "http://example.test", "http://192.168.1.7", "https://host.test/path",
    "https://user@host.test", "https://host.test?token=x",
])
def test_sync_origin_rejects_insecure_or_ambiguous_urls(origin: str) -> None:
    """Credentials are never sent to insecure or path-bearing peer URLs."""
    with pytest.raises(ValueError):
        normalize_origin(origin)


@pytest.mark.parametrize("origin", [
    "https://uwu.example", "http://127.0.0.1:8080", "http://[::1]:8080",
])
def test_sync_origin_accepts_tls_or_loopback(origin: str) -> None:
    """Explicit TLS origins and local test instances remain usable."""
    assert normalize_origin(origin).startswith(("https://", "http://"))


def test_token_file_requires_owner_and_exact_origin(tmp_path) -> None:
    """Independent source credentials cannot be sent to another origin."""
    path = tmp_path / "source-token.json"
    path.write_text(json.dumps({
        "origin": "https://source.example",
        "access_token": "synthetic-access-token",
        "refresh_token": "synthetic-refresh-token",
    }))
    os.chmod(path, 0o600)
    assert _token(str(path), "https://source.example") == "synthetic-access-token"
    with pytest.raises(ValueError):
        _token(str(path), "https://destination.example")


def test_token_file_rejects_unbound_legacy_token(tmp_path) -> None:
    """Raw bearer files cannot bypass origin binding by default."""
    path = tmp_path / "raw-token"
    path.write_text("synthetic-access-token")
    os.chmod(path, 0o600)
    with pytest.raises(ValueError):
        _token(str(path), "https://source.example")


def test_instance_key_is_stable_and_private(tmp_path, monkeypatch) -> None:
    """The local signing key persists without exposing group-readable bytes."""
    from airunner_engine import settings

    monkeypatch.setattr(settings, "AIRUNNER_BASE_PATH", str(tmp_path))
    first = load_private_key()
    second = load_private_key()
    assert public_key_bytes(first) == public_key_bytes(second)
    key_file = tmp_path / "uwuchat-portable-sync" / "instance-ed25519.key"
    assert key_file.stat().st_mode & 0o077 == 0


def test_cli_sync_uses_distinct_origin_bound_owners(
    tmp_path, monkeypatch
) -> None:
    """A signed pull/apply targets the two explicit authenticated origins."""
    signer = Ed25519PrivateKey.generate()
    result, calls, source, destination = _run_pair_sync(
        tmp_path, monkeypatch, signer
    )
    assert result == 0 and [(c[0], c[1], c[2]) for c in calls] == [
        (source, "source-owner-token", "GET"),
        (source, "source-owner-token", "GET"),
        (destination, "destination-owner-token", "POST"),
    ]


def _run_pair_sync(tmp_path, monkeypatch, signer):
    """Exercise the full CLI flow against a synthetic signed peer pair."""
    public = public_key_bytes(signer)
    source, target, source_file, target_file = _configure_pair(
        tmp_path, monkeypatch, public
    )
    envelope = sign_snapshot(_bundle(), signer)
    calls = _stub_peer_requests(monkeypatch, public, envelope)
    args = Namespace(
        source_origin=source, destination_origin=target,
        source_token_file=str(source_file),
        destination_token_file=str(target_file),
        portable_id=envelope.bundle.character.portable_id,
    )
    return sync_cli.sync(args), calls, source, target


def test_cli_sync_preserves_destination_conflict(monkeypatch) -> None:
    """An HTTP 409 stops sync without automatic overwrite or merge."""
    import httpx

    monkeypatch.setattr(
        sync_cli, "_request",
        lambda *args, **kwargs: httpx.Response(
            409, request=httpx.Request("POST", "https://target.example")
        ),
    )
    envelope = sign_snapshot(_bundle(), Ed25519PrivateKey.generate())
    assert sync_cli._push("https://target.example", "synthetic-token", envelope) == 2


def test_sync_payload_size_is_bounded(monkeypatch) -> None:
    """The client refuses an import request larger than its protocol cap."""
    monkeypatch.setattr(sync_cli, "_MAX_BYTES", 8)
    with pytest.raises(ValueError):
        sync_cli._encode_body({"content": "too-large"})


def _configure_pair(tmp_path, monkeypatch, public: bytes):
    """Create isolated trust and owner token fixtures for two origins."""
    monkeypatch.setattr(peer_trust, "AIRUNNER_BASE_PATH", str(tmp_path))
    origin = "https://source.example"
    sync_cli._write_peers([{
        "origin": origin, "key_id": key_id(public),
        "public_key": base64.b64encode(public).decode("ascii"),
    }])
    target = "https://destination.example"
    source_file = tmp_path / "source.json"
    target_file = tmp_path / "destination.json"
    _token_file(source_file, origin, "source-owner-token")
    _token_file(target_file, target, "destination-owner-token")
    return origin, target, source_file, target_file


def _token_file(path, origin: str, token: str) -> None:
    """Create one mode-0600 synthetic origin-bound login bundle."""
    path.write_text(json.dumps({"origin": origin, "access_token": token}))
    os.chmod(path, 0o600)


def _stub_peer_requests(monkeypatch, public: bytes, envelope):
    """Simulate only the HTTP boundary between two synthetic origins."""
    calls = []
    public_response = {
        "key_id": key_id(public),
        "public_key": base64.b64encode(public).decode("ascii"),
    }
    monkeypatch.setattr(
        sync_cli, "_request", _request_stub(calls, public_response, envelope)
    )
    return calls


def _request_stub(calls, public_response, envelope):
    """Build a safe in-memory HTTP response function for the pair test."""
    import httpx

    def request(origin, token, method, path, body=None):
        calls.append((origin, token, method, path, body))
        value = _response_payload(path, public_response, envelope)
        return _fake_response(httpx, origin, method, value)

    return request


def _response_payload(path, public_response, envelope):
    """Select only protocol fixture data for a synthetic HTTP call."""
    if path == "instance-key":
        return public_response
    return envelope.model_dump(mode="json")


def _fake_response(httpx, origin: str, method: str, value):
    """Return the expected fixture response for an API operation."""
    request = httpx.Request(method, origin)
    if method == "POST":
        return httpx.Response(200, json={"created": False}, request=request)
    return httpx.Response(200, json=value, request=request)
