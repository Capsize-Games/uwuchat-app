"""Canonical signing and verification for complete portable snapshots."""

import base64
import hashlib
import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

from projects.uwuchat.server.portable.bundle_schema import PortableBundle
from projects.uwuchat.server.portable.signed_schema import SignedSnapshot
from projects.uwuchat.server.portable.signing_keys import (
    key_id as fingerprint,
)
from projects.uwuchat.server.portable.signing_keys import (
    public_key_bytes,
)

_DOMAIN = b"uwuchat-portable-snapshot-v1\x00"


def canonical_bundle(bundle: PortableBundle) -> bytes:
    """Serialize every schema-approved bundle field deterministically."""
    payload = bundle.model_dump(mode="json", exclude_none=False)
    return json.dumps(
        payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")


def _message(key: str, digest: str) -> bytes:
    """Create the versioned, domain-separated signature message."""
    return _DOMAIN + key.encode("ascii") + b"\x00" + digest.encode("ascii")


def sign_snapshot(
    bundle: PortableBundle, private_key: Ed25519PrivateKey
) -> SignedSnapshot:
    """Sign the full snapshot content, including memory and transcripts."""
    public = public_key_bytes(private_key)
    digest = hashlib.sha256(canonical_bundle(bundle)).hexdigest()
    identifier = fingerprint(public)
    signature = private_key.sign(_message(identifier, digest))
    return SignedSnapshot(
        schema_version=1,
        key_id=identifier,
        content_sha256=digest,
        bundle=bundle,
        signature=base64.b64encode(signature).decode("ascii"),
    )


def verify_snapshot(
    envelope: SignedSnapshot, trusted_public_key: bytes
) -> bool:
    """Verify key pin, whole-bundle digest and Ed25519 signature."""
    if fingerprint(trusted_public_key) != envelope.key_id:
        return False
    digest = hashlib.sha256(canonical_bundle(envelope.bundle)).hexdigest()
    if digest != envelope.content_sha256:
        return False
    try:
        signature = base64.b64decode(envelope.signature, validate=True)
        Ed25519PublicKey.from_public_bytes(trusted_public_key).verify(
            signature, _message(envelope.key_id, digest)
        )
    except (ValueError, InvalidSignature):
        return False
    return True


__all__ = ["canonical_bundle", "sign_snapshot", "verify_snapshot"]
