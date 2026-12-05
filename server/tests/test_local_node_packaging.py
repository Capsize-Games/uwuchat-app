"""Packaged Local Node layout invariants (PKG S5 Linux slice).

The synthetic-bundle tests pin the checker contract without a
multi-gigabyte artifact: entry point present and executable,
no repo-absolute paths baked in, no secrets in our payload,
updates stated disabled, AGPL legal files under ``legal/``.
When ``UWUCHAT_NODE_BUNDLE_DIR``
names a real staged bundle, the same checker must pass on it.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from projects.uwuchat.local_node.packaging_build import (
    _copy_legal,
)
from projects.uwuchat.local_node.packaging_layout import (
    LEGAL_PATHS,
    MANIFEST_NAME,
    REQUIRED_PATHS,
    START_HERE_NAME,
    check_bundle,
    write_manifest,
)

_REAL_BUNDLE_ENV = "UWUCHAT_NODE_BUNDLE_DIR"


def _make_bundle(root: Path) -> Path:
    """Create a minimal synthetic bundle satisfying the layout."""
    bundle = root / "bundle"
    for relative in REQUIRED_PATHS:
        path = bundle / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        text = "updates disabled\n" if relative == "UPDATES.md" \
            else "placeholder\n"
        path.write_text(text, encoding="utf-8")
    (bundle / "uwuchat-node").chmod(0o755)
    write_manifest(bundle, "0.0.0-test")
    return bundle


@pytest.fixture()
def bundle(tmp_path: Path) -> Path:
    """Return one minimal valid synthetic bundle."""
    return _make_bundle(tmp_path)


def test_minimal_bundle_passes(bundle: Path) -> None:
    """A layout-complete bundle has no problems."""
    assert check_bundle(bundle, Path("/nonexistent-repo")) == []


def test_bundle_includes_legal_files(bundle: Path) -> None:
    """The synthetic bundle ships both files under ``legal/``."""
    assert set(LEGAL_PATHS) <= set(REQUIRED_PATHS)
    for relative in LEGAL_PATHS:
        assert (bundle / relative).is_file()
    payload = json.loads(
        (bundle / MANIFEST_NAME).read_text(encoding="utf-8")
    )
    paths = {record["path"] for record in payload["files"]}
    assert set(LEGAL_PATHS) <= paths


@pytest.mark.parametrize("relative", LEGAL_PATHS)
def test_missing_legal_file_fails(
    bundle: Path, relative: str
) -> None:
    """Removing one legal file is reported by name."""
    (bundle / relative).unlink()
    problems = check_bundle(bundle)
    assert f"missing: {relative}" in problems


def _seed_legal_sources(repo: Path) -> Path:
    """Create fake legal sources under a fake repo; return dir."""
    source_dir = repo / "projects" / "uwuchat"
    source_dir.mkdir(parents=True)
    (source_dir / "LICENSE").write_text(
        "fake AGPL text\n", encoding="utf-8"
    )
    (source_dir / "LICENSING.md").write_text(
        "fake scope note\n", encoding="utf-8"
    )
    return source_dir


def test_copy_legal_copies_verbatim(tmp_path: Path) -> None:
    """The builder copies the repo legal files into ``legal/``."""
    repo = tmp_path / "repo"
    source_dir = _seed_legal_sources(repo)
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    _copy_legal(repo, bundle)
    for relative in LEGAL_PATHS:
        copied = (bundle / relative).read_text(encoding="utf-8")
        source = source_dir / Path(relative).name
        assert copied == source.read_text(encoding="utf-8")


def test_copy_legal_missing_source_fails(tmp_path: Path) -> None:
    """A repo without the legal sources fails the build loudly."""
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    with pytest.raises(SystemExit, match="missing legal source"):
        _copy_legal(tmp_path / "repo", bundle)


def test_bundle_requires_start_here_page(
    bundle: Path,
) -> None:
    """The start page ships at the bundle root, in the manifest."""
    assert START_HERE_NAME in REQUIRED_PATHS
    assert (bundle / START_HERE_NAME).is_file()
    payload = json.loads(
        (bundle / MANIFEST_NAME).read_text(encoding="utf-8")
    )
    paths = {record["path"] for record in payload["files"]}
    assert START_HERE_NAME in paths


def test_missing_start_here_page_fails(
    bundle: Path,
) -> None:
    """Removing the start page is reported by name."""
    (bundle / START_HERE_NAME).unlink()
    problems = check_bundle(bundle)
    assert f"missing: {START_HERE_NAME}" in problems


def test_missing_entry_point_fails(bundle: Path) -> None:
    """Removing the launcher is reported by name."""
    (bundle / "uwuchat-node").unlink()
    problems = check_bundle(bundle)
    assert any("uwuchat-node" in problem for problem in problems)


def test_non_executable_launcher_fails(bundle: Path) -> None:
    """A launcher without the execute bit is reported."""
    (bundle / "uwuchat-node").chmod(0o644)
    problems = check_bundle(bundle)
    assert any("not executable" in problem for problem in problems)


def test_repo_absolute_path_fails(
    bundle: Path, tmp_path: Path
) -> None:
    """A baked-in build-repo path is reported."""
    repo = tmp_path / "build-repo"
    repo.mkdir()
    launcher = bundle / "uwuchat-node"
    launcher.write_text(f"exec {repo}/venv/bin/python\n")
    launcher.chmod(0o755)
    problems = check_bundle(bundle, repo)
    assert any("repo-absolute" in problem for problem in problems)


def test_secret_file_in_payload_fails(bundle: Path) -> None:
    """A secret-bearing file in ``app/`` is reported."""
    secret = bundle / "app" / ".env"
    secret.write_text("KEY=value\n", encoding="utf-8")
    problems = check_bundle(bundle)
    assert any("banned file" in problem for problem in problems)


def test_vendored_library_names_are_not_secrets(
    bundle: Path,
) -> None:
    """Library files named like secrets under venv/ pass."""
    vendored = bundle / "venv/lib/site-packages/certifi/cacert.pem"
    vendored.parent.mkdir(parents=True, exist_ok=True)
    vendored.write_text("public CA bundle\n", encoding="utf-8")
    assert check_bundle(bundle, Path("/nonexistent-repo")) == []


def test_manifest_covers_files(bundle: Path) -> None:
    """The manifest records files and the disabled updates."""
    payload = json.loads(
        (bundle / MANIFEST_NAME).read_text(encoding="utf-8")
    )
    assert payload["signed"] is False
    assert "disabled" in payload["updates"]
    assert payload["file_count"] == len(payload["files"])
    paths = {record["path"] for record in payload["files"]}
    assert "uwuchat-node" in paths


@pytest.mark.skipif(
    not os.environ.get(_REAL_BUNDLE_ENV),
    reason="no real staged bundle named by UWUCHAT_NODE_BUNDLE_DIR",
)
def test_real_staged_bundle_passes() -> None:
    """A real staged bundle passes the same checker."""
    bundle = Path(os.environ[_REAL_BUNDLE_ENV])
    repo = Path(__file__).resolve().parents[4]
    assert check_bundle(bundle, repo) == []
