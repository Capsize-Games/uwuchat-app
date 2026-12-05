"""Vendored standalone CPython staging for frozen bundles.

A frozen bundle carries its own CPython 3.13 (a
python-build-standalone prefix, copied verbatim) under
``python/`` so no host Python is needed at all. The
pinned dependencies are staged into that interpreter's
own ``site-packages`` -- the same merge the venv bundle
uses -- so ``.pth`` handling stays the interpreter's
native behavior. ``venv/`` remains only as a relative
symlink shim for tools that resolve ``venv/bin/python``.
"""

from __future__ import annotations

import shutil
from pathlib import Path

VENDORED_DIR = "python"
VENDORED_BIN = "python/bin/python3.13"
_SITE_PARTS = ("lib", "python3.13", "site-packages")
_BIN_NAMES = ("python", "python3", "python3.13")
_BIN_TARGET = "../../python/bin/python3.13"
_SITE_TARGET = "../../../python/lib/python3.13/site-packages"


def vendor_python(prefix: Path, bundle: Path) -> Path:
    """Copy a standalone CPython 3.13 prefix into *bundle*."""
    binary = prefix / "bin" / "python3.13"
    stdlib = prefix.joinpath("lib", "python3.13")
    if not binary.is_file() or not stdlib.is_dir():
        raise SystemExit(f"not a CPython 3.13 prefix: {prefix}")
    target = bundle / VENDORED_DIR
    shutil.copytree(prefix, target, symlinks=True)
    return target / "bin" / "python3.13"


def _venv_shim(bundle: Path) -> None:
    """Point ``venv/`` at the vendored interpreter, relatively."""
    bin_dir = bundle / "venv" / "bin"
    bin_dir.mkdir(parents=True)
    for name in _BIN_NAMES:
        (bin_dir / name).symlink_to(_BIN_TARGET)
    alias = bundle.joinpath("venv", *_SITE_PARTS)
    alias.parent.mkdir(parents=True)
    alias.symlink_to(_SITE_TARGET, target_is_directory=True)


def frozen_site_packages(bundle: Path) -> Path:
    """Return the vendored interpreter's own ``site-packages``."""
    site = (bundle / VENDORED_DIR).joinpath(*_SITE_PARTS)
    if not site.is_dir():
        raise SystemExit(f"vendored python lacks site dir: {site}")
    _venv_shim(bundle)
    return site


__all__ = [
    "VENDORED_BIN",
    "VENDORED_DIR",
    "frozen_site_packages",
    "vendor_python",
]
