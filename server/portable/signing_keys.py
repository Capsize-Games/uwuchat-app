"""Owner-local storage for UwUChat instance signing material."""

import hashlib
import os
import tempfile
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def _sync_dir() -> Path:
    """Return the private portability directory under AIRUNNER_BASE_PATH."""
    from airunner_engine.settings import AIRUNNER_BASE_PATH

    path = Path(AIRUNNER_BASE_PATH).expanduser() / "uwuchat-portable-sync"
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.chmod(0o700)
    return path


def load_private_key() -> Ed25519PrivateKey:
    """Load or atomically create this instance's private signing key."""
    path = _sync_dir() / "instance-ed25519.key"
    if path.exists():
        path.chmod(0o600)
        raw = path.read_bytes()
        return serialization.load_pem_private_key(raw, password=None)
    _create_key_file(path)
    return serialization.load_pem_private_key(path.read_bytes(), password=None)


def _create_key_file(path: Path) -> None:
    """Publish complete key bytes atomically; concurrent creators converge."""
    raw = _private_pem()
    descriptor, temporary = tempfile.mkstemp(dir=path.parent)
    try:
        _write_temporary(descriptor, temporary, path, raw)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _private_pem() -> bytes:
    """Generate PKCS8 bytes for a new local Ed25519 key."""
    key = Ed25519PrivateKey.generate()
    return key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )


def _write_temporary(
    descriptor: int, temporary: str, path: Path, raw: bytes
) -> None:
    """Fsync private bytes before linking without replacing a peer winner."""
    os.fchmod(descriptor, 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        os.link(temporary, path)
    except FileExistsError:
        return


def public_key_bytes(key: Ed25519PrivateKey) -> bytes:
    """Serialize the public key in raw Ed25519 wire format."""
    return key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )


def key_id(public_key: bytes) -> str:
    """Identify a public key by its SHA-256 fingerprint."""
    return hashlib.sha256(public_key).hexdigest()


__all__ = ["key_id", "load_private_key", "public_key_bytes"]
