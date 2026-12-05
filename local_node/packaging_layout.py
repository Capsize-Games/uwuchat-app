"""Local Node bundle layout invariants (PKG S5, Linux slice).

One onedir-shaped bundle is the payload of every OS wrapper
(``LOCAL_NODE_PACKAGING.md`` section 1.2). This module is the
single definition of that layout and the checker the build,
the smoke entry, and the durable tests all assert through.
It performs no writes except the bundle manifest.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

LAUNCHER_NAME = "uwuchat-node"
SMOKE_NAME = "smoke.sh"
MANIFEST_NAME = "bundle-manifest.json"
UPDATES_NAME = "UPDATES.md"
START_HERE_NAME = "START-HERE.html"
CLIENT_INDEX = "app/projects/uwuchat/client/dist/index.html"
NODE_MAIN = "app/projects/uwuchat/local_node/__main__.py"
VENV_PYTHON = "venv/bin/python"
PYTHON_BIN = "python/bin/python3.13"
_EXEMPT_TREES = frozenset({"venv", "python"})
LEGAL_LICENSE = "legal/LICENSE"
LEGAL_LICENSING = "legal/LICENSING.md"
LEGAL_PATHS = (LEGAL_LICENSE, LEGAL_LICENSING)
REQUIRED_PATHS = (
    LAUNCHER_NAME,
    SMOKE_NAME,
    START_HERE_NAME,
    "VERSION",
    MANIFEST_NAME,
    UPDATES_NAME,
    "requirements-frozen.txt",
    CLIENT_INDEX,
    NODE_MAIN,
    VENV_PYTHON,
) + LEGAL_PATHS
BANNED_SUFFIXES = (".env", ".pem", ".key", ".db", ".gguf")
BANNED_FRAGMENTS = ("secret", ".env.")
_TEXT_SUFFIXES = frozenset(
    {".sh", ".md", ".json", ".txt", ".cfg", ".py", ".html", ""}
)


def _is_banned(path: Path) -> bool:
    """Return whether *path* must never ship in our payload.

    The gate covers the bundle root and ``app/`` (our code and
    config). Vendored library trees under ``venv/`` legitimately
    contain files such as certifi's public ``cacert.pem`` and
    modules named ``secret.py``; they are not shipped secrets.
    ``*.example`` env templates carry no values and are allowed.
    """
    name = path.name.lower()
    if name.endswith(".example"):
        return False
    if name.endswith(BANNED_SUFFIXES):
        return True
    return any(fragment in name for fragment in BANNED_FRAGMENTS)


def _banned_files(bundle: Path) -> list[str]:
    """Return bundle-relative names of banned files present."""
    found: list[str] = []
    for path in bundle.rglob("*"):
        parts = path.relative_to(bundle).parts
        if any(part in _EXEMPT_TREES for part in parts):
            continue
        if path.is_file() and _is_banned(path):
            found.append(str(path.relative_to(bundle)))
    return sorted(found)


def _repo_path_hits(bundle: Path, repo_root: Path) -> list[str]:
    """Return text files embedding the build repo's path."""
    needle = str(repo_root).encode()
    hits: list[str] = []
    for path in bundle.rglob("*"):
        if not path.is_file() or path.suffix not in _TEXT_SUFFIXES:
            continue
        if "site-packages" in path.parts or "python" in path.parts:
            continue
        if needle in path.read_bytes():
            hits.append(str(path.relative_to(bundle)))
    return sorted(hits)


def _updates_problem(bundle: Path) -> list[str]:
    """Return a problem if updates are not stated disabled."""
    updates = bundle / UPDATES_NAME
    if not updates.is_file():
        return []
    if "disabled" in updates.read_text(encoding="utf-8").lower():
        return []
    return ["UPDATES.md does not state updates disabled"]


def _missing(bundle: Path, frozen: bool) -> list[str]:
    """Return required paths absent from *bundle*."""
    required = list(REQUIRED_PATHS)
    if frozen:
        required.append(PYTHON_BIN)
    found: list[str] = []
    for relative in required:
        if not (bundle / relative).is_file():
            found.append(f"missing: {relative}")
    return found


def _escaping_links(bundle: Path) -> list[str]:
    """Return absolute symlinks in the interpreter bin dirs."""
    found: list[str] = []
    for base in (bundle / "venv/bin", bundle / "python/bin"):
        if not base.is_dir():
            continue
        for entry in sorted(base.iterdir()):
            target = Path(os.readlink(entry)) \
                if entry.is_symlink() else None
            if target is not None and target.is_absolute():
                found.append(str(entry.relative_to(bundle)))
    return sorted(found)


def check_bundle(
    bundle: Path,
    repo_root: Path | None = None,
    frozen: bool = False,
) -> list[str]:
    """Return layout problems for *bundle*; empty means pass."""
    problems = _missing(bundle, frozen)
    launcher = bundle / LAUNCHER_NAME
    if launcher.is_file() and not os.access(launcher, os.X_OK):
        problems.append(f"not executable: {LAUNCHER_NAME}")
    problems += [f"banned file: {n}" for n in _banned_files(bundle)]
    if frozen:
        links = _escaping_links(bundle)
        problems += [f"absolute symlink: {n}" for n in links]
    if repo_root is not None:
        hits = _repo_path_hits(bundle, repo_root)
        problems += [f"repo-absolute path in: {n}" for n in hits]
    return problems + _updates_problem(bundle)


def _file_records(bundle: Path) -> list[dict[str, object]]:
    """Return sorted sha256 records for every bundle file."""
    records: list[dict[str, object]] = []
    for path in sorted(bundle.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        if path.name == MANIFEST_NAME:
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        records.append(
            {
                "path": str(path.relative_to(bundle)),
                "sha256": digest,
                "size": path.stat().st_size,
            }
        )
    return records


def write_manifest(bundle: Path, version: str) -> Path:
    """Write ``bundle-manifest.json`` covering every bundle byte."""
    records = _file_records(bundle)
    payload = {
        "name": "uwuchat-local-node",
        "version": version,
        "platform": "linux-x86_64",
        "signed": False,
        "updates": "disabled (TODO PKG S6: no update host exists)",
        "file_count": len(records),
        "files": records,
    }
    target = bundle / MANIFEST_NAME
    target.write_text(
        json.dumps(payload, indent=1, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return target


__all__ = [
    "CLIENT_INDEX",
    "LAUNCHER_NAME",
    "LEGAL_LICENSE",
    "LEGAL_LICENSING",
    "LEGAL_PATHS",
    "MANIFEST_NAME",
    "NODE_MAIN",
    "PYTHON_BIN",
    "REQUIRED_PATHS",
    "SMOKE_NAME",
    "START_HERE_NAME",
    "UPDATES_NAME",
    "VENV_PYTHON",
    "check_bundle",
    "write_manifest",
]
