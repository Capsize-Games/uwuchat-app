"""Frozen Local Node bundle invariants (vendored CPython).

A frozen bundle carries a standalone CPython 3.13 under
``python/`` and needs no host Python: the launcher execs
only the in-bundle interpreter, every interpreter symlink
stays relative, and the layout checker says so when told
the bundle is frozen. Synthetic prefixes keep this fast.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from projects.uwuchat.local_node.packaging_content import (
    FROZEN_LAUNCHER_TEXT,
    WRONG_PYTHON_SENTENCE,
    start_here_html,
)
from projects.uwuchat.local_node.packaging_layout import (
    PYTHON_BIN,
    REQUIRED_PATHS,
    check_bundle,
    write_manifest,
)
from projects.uwuchat.local_node.packaging_python import (
    frozen_site_packages,
    vendor_python,
)


def _fake_prefix(root: Path) -> Path:
    """Create a minimal standalone-shaped CPython prefix."""
    prefix = root / "prefix"
    binary = prefix / "bin" / "python3.13"
    binary.parent.mkdir(parents=True)
    binary.write_text("#!/bin/sh\n", encoding="utf-8")
    binary.chmod(0o755)
    site = prefix / "lib" / "python3.13" / "site-packages"
    site.mkdir(parents=True)
    return prefix


def _make_frozen_bundle(root: Path) -> Path:
    """Create a minimal layout-complete frozen bundle."""
    bundle = root / "bundle"
    for relative in REQUIRED_PATHS:
        if relative == "venv/bin/python":
            continue
        path = bundle / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        text = "updates disabled\n" if relative == "UPDATES.md" \
            else "placeholder\n"
        path.write_text(text, encoding="utf-8")
    (bundle / "uwuchat-node").chmod(0o755)
    vendor_python(_fake_prefix(root), bundle)
    frozen_site_packages(bundle)
    write_manifest(bundle, "0.0.0-test")
    return bundle


@pytest.fixture()
def frozen_bundle(tmp_path: Path) -> Path:
    """Return one minimal valid frozen bundle."""
    return _make_frozen_bundle(tmp_path)


def test_frozen_bundle_passes_when_frozen(
    frozen_bundle: Path,
) -> None:
    """A complete frozen bundle has no layout problems."""
    problems = check_bundle(
        frozen_bundle, Path("/nonexistent-repo"), frozen=True
    )
    assert problems == []


def test_frozen_check_requires_vendored_python(
    frozen_bundle: Path,
) -> None:
    """Removing the vendored interpreter is reported by name."""
    (frozen_bundle / PYTHON_BIN).unlink()
    problems = check_bundle(frozen_bundle, frozen=True)
    assert f"missing: {PYTHON_BIN}" in problems


def test_plain_check_needs_no_vendored_python(
    frozen_bundle: Path,
) -> None:
    """Without ``frozen``, no vendored path is required."""
    (frozen_bundle / PYTHON_BIN).unlink()
    problems = check_bundle(frozen_bundle)
    assert f"missing: {PYTHON_BIN}" not in problems


def test_absolute_python_symlink_fails(
    frozen_bundle: Path,
) -> None:
    """A venv python pointing at the host is the W16 defect."""
    link = frozen_bundle / "venv" / "bin" / "python"
    link.unlink()
    link.symlink_to("/usr/bin/python3.13")
    problems = check_bundle(frozen_bundle, frozen=True)
    assert any("absolute symlink" in p for p in problems)


def test_venv_python_resolves_inside_bundle(
    frozen_bundle: Path,
) -> None:
    """The venv shim python resolves to the vendored binary."""
    resolved = (frozen_bundle / "venv/bin/python").resolve()
    assert resolved == (frozen_bundle / PYTHON_BIN).resolve()
    site = frozen_bundle / "venv/lib/python3.13/site-packages"
    target = "python/lib/python3.13/site-packages"
    assert site.resolve() == (frozen_bundle / target).resolve()


def test_vendor_python_rejects_bad_prefix(tmp_path: Path) -> None:
    """A prefix without a 3.13 interpreter fails loudly."""
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    with pytest.raises(SystemExit, match="not a CPython 3.13"):
        vendor_python(tmp_path, bundle)


def test_frozen_launcher_never_looks_up_host() -> None:
    """The frozen launcher execs only the in-bundle python."""
    assert 'PY="$BUNDLE/python/bin/python3.13"' \
        in FROZEN_LAUNCHER_TEXT
    assert "command -v" not in FROZEN_LAUNCHER_TEXT
    assert WRONG_PYTHON_SENTENCE not in FROZEN_LAUNCHER_TEXT
    assert "dirname" not in FROZEN_LAUNCHER_TEXT


def test_frozen_start_page_skips_host_python() -> None:
    """The frozen start page promises nothing to install."""
    frozen = start_here_html(frozen=True)
    assert "carries its own Python 3.13" in frozen
    assert "add Python 3.13" not in frozen
    assert "add Python 3.13" in start_here_html()
