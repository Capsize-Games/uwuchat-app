"""Explicit owner-run snapshot sync between two UwUChat instances."""

import argparse
import base64
import json
import os
import stat
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from projects.uwuchat.server.portable.peer_trust import load_peers, trust_path
from projects.uwuchat.server.portable.signed_schema import SignedSnapshot
from projects.uwuchat.server.portable.signed_snapshot import verify_snapshot
from projects.uwuchat.server.portable.signing_keys import key_id

_MAX_BYTES = 20 * 1024 * 1024
_TIMEOUT = httpx.Timeout(30.0, connect=10.0)


def normalize_origin(value: str) -> str:
    """Accept only an HTTPS origin or an HTTP loopback origin."""
    if not isinstance(value, str):
        raise TypeError("Origin must be text")
    parts = urlsplit(value)
    host = (parts.hostname or "").lower().rstrip(".")
    loopback = host in {"localhost", "127.0.0.1", "::1"}
    if parts.scheme != "https" and not (parts.scheme == "http" and loopback):
        raise ValueError("Origins require HTTPS; HTTP is loopback-only")
    if not host or parts.username or parts.password or parts.query or parts.fragment:
        raise ValueError("Origin contains invalid URL components")
    if parts.path not in {"", "/"}:
        raise ValueError("Origin must not contain an API path")
    port = parts.port
    if port is not None and not 1 <= port <= 65535:
        raise ValueError("Origin contains an invalid port")
    host_text = f"[{host}]" if ":" in host else host
    suffix = f":{port}" if port is not None else ""
    return f"{parts.scheme}://{host_text}{suffix}"


def _token(path: str, expected_origin: str) -> str:
    """Read owner-owned token JSON bound to the requested instance origin."""
    token_path = Path(path).expanduser()
    info = token_path.stat(follow_symlinks=False)
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("Token file must be a regular file")
    if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077:
        raise ValueError("Token file permissions must be owner-only")
    bundle = json.loads(token_path.read_text(encoding="utf-8"))
    token = bundle.get("access_token") if isinstance(bundle, dict) else None
    if not isinstance(token, str) or not token:
        raise ValueError("Token file must contain an origin-bound login bundle")
    if normalize_origin(bundle.get("origin", "")) != expected_origin:
        raise ValueError("Token file is bound to a different instance origin")
    return token


def _request(origin: str, token: str, method: str, path: str, body=None):
    """Make a bounded authenticated request without following redirects."""
    with httpx.Client(
        timeout=_TIMEOUT, follow_redirects=False, verify=True,
        trust_env=False,
    ) as client:
        response = _bounded_request(client, origin, token, method, path, body)
    if response.is_redirect:
        raise ValueError("Peer redirected the request; sync stopped")
    return response


def _bounded_request(client, origin, token, method, path, body):
    """Stream a peer response into memory only up to the fixed byte cap."""
    url = f"{origin}/api/v1/uwuchat/portable/{path}"
    encoded = _encode_body(body)
    headers = {"Authorization": f"Bearer {token}"}
    if encoded is not None:
        headers["Content-Type"] = "application/json"
    with client.stream(
        method, url, headers=headers, content=encoded
    ) as response:
        content = bytearray()
        for chunk in response.iter_bytes():
            content.extend(chunk)
            if len(content) > _MAX_BYTES:
                raise ValueError("Peer response exceeds the snapshot size limit")
        return httpx.Response(
            response.status_code, headers=response.headers,
            content=bytes(content), request=response.request,
        )


def _encode_body(body) -> bytes | None:
    """Serialize outgoing JSON and enforce the same import byte limit."""
    if body is None:
        return None
    encoded = json.dumps(
        body, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    if len(encoded) > _MAX_BYTES:
        raise ValueError("Snapshot request exceeds the size limit")
    return encoded


def _pin(origin: str, identifier: str) -> bytes:
    """Find an exact source-origin and fingerprint owner pin."""
    for peer in load_peers():
        if peer["origin"] == origin and peer["key_id"] == identifier:
            return base64.b64decode(peer["public_key"], validate=True)
    raise ValueError("Source origin and signing key are not explicitly trusted")


def _write_peers(peers: list[dict[str, str]]) -> None:
    """Atomically persist operator-approved public peer pins."""
    path = trust_path()
    payload = json.dumps({"schema_version": 1, "peers": peers}, indent=2)
    descriptor, temporary = tempfile.mkstemp(dir=path.parent)
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def trust(args: argparse.Namespace) -> int:
    """Add a public key pin after an explicit operator action."""
    origin = normalize_origin(args.origin)
    payload = json.loads(Path(args.key_file).read_text(encoding="utf-8"))
    public = base64.b64decode(payload["public_key"], validate=True)
    identifier = key_id(public)
    if identifier != payload["key_id"]:
        raise ValueError("Public key fingerprint does not match key ID")
    peers = [p for p in load_peers() if not (
        p["origin"] == origin and p["key_id"] == identifier
    )]
    peers.append({"origin": origin, "key_id": identifier,
                  "public_key": base64.b64encode(public).decode("ascii")})
    _write_peers(peers)
    print(f"Trusted {origin} key {identifier}")
    return 0


def sync(args: argparse.Namespace) -> int:
    """Pull a signed source snapshot and push it to the destination owner."""
    source = normalize_origin(args.source_origin)
    target = normalize_origin(args.destination_origin)
    source_token = _token(args.source_token_file, source)
    target_token = _token(args.destination_token_file, target)
    return _sync_snapshot(source, source_token, target, target_token, args.portable_id)


def _sync_snapshot(source: str, source_token: str, target: str,
                   target_token: str, portable_id: str) -> int:
    """Fetch, verify and apply one explicit source identity snapshot."""
    response = _request(source, source_token, "GET", "instance-key")
    response.raise_for_status()
    source_key = response.json()
    public = _pin(source, source_key["key_id"])
    envelope_response = _request(
        source, source_token, "GET",
        f"characters/{portable_id}/signed-bundle",
    )
    envelope_response.raise_for_status()
    envelope = SignedSnapshot.model_validate(envelope_response.json())
    if envelope.bundle.character.portable_id != portable_id:
        raise ValueError("Source returned a different character identity")
    if envelope.key_id != source_key["key_id"] or not verify_snapshot(envelope, public):
        raise ValueError("Source snapshot signature verification failed")
    return _push(target, target_token, envelope)


def _push(target: str, token: str, envelope: SignedSnapshot) -> int:
    """Apply a verified snapshot and preserve destination HTTP conflicts."""
    response = _request(
        target, token, "POST", "import-signed",
        envelope.model_dump(mode="json"),
    )
    if response.status_code == 409:
        print("Destination conflict (HTTP 409); no automatic merge was attempted.")
        return 2
    response.raise_for_status()
    print("Signed snapshot applied to the authenticated destination account.")
    return 0


def _parser() -> argparse.ArgumentParser:
    """Build the trust and one-shot sync command interface."""
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    pin = commands.add_parser("trust", help="pin an instance public key")
    pin.add_argument("--origin", required=True)
    pin.add_argument("--key-file", required=True)
    pin.set_defaults(handler=trust)
    transfer = commands.add_parser("sync", help="sync one character snapshot")
    transfer.add_argument("--source-origin", required=True)
    transfer.add_argument("--source-token-file", required=True)
    transfer.add_argument("--destination-origin", required=True)
    transfer.add_argument("--destination-token-file", required=True)
    transfer.add_argument("--portable-id", required=True)
    transfer.set_defaults(handler=sync)
    return parser


def main() -> int:
    """Run an explicit operator command without background connections."""
    try:
        args = _parser().parse_args()
        return args.handler(args)
    except (TypeError, ValueError, OSError, httpx.HTTPError) as error:
        print(f"UwUChat portable sync failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
