"""Packaged resource lookup for source checkouts and frozen bundles."""

from __future__ import annotations

import sys
from pathlib import Path


def package_file(*names: str) -> Path:
    """Return the path of a file shipped inside this package."""
    root = _package_root()
    path = root.joinpath(*names)
    if not path.is_file():
        raise FileNotFoundError(f"Packaged resource is missing: {path}")
    return path


def package_dir(*names: str) -> Path:
    """Return the path of a directory shipped inside this package."""
    path = _package_root().joinpath(*names)
    if not path.is_dir():
        raise FileNotFoundError(f"Packaged resource is missing: {path}")
    return path


def _package_root() -> Path:
    frozen = getattr(sys, "frozen", False)
    bundle = getattr(sys, "_MEIPASS", None)
    if frozen and isinstance(bundle, str):
        root = Path(bundle)
        internal = root / "_internal" / "uwuchat_companion"
        if internal.is_dir():
            return internal
        return root / "uwuchat_companion"
    return Path(__file__).resolve().parent


__all__ = ["package_dir", "package_file"]
