"""Build the unsigned Linux Local Node bundle (PKG S5 slice).

Stages the onedir-shaped payload of ``LOCAL_NODE_PACKAGING.md``
section 1.2 as a plain directory the Linux ``.tar.zst``
fallback (and later the AppImage builder) can wrap unchanged:
node + engine source, the built client, a pinned dependency
venv, a loopback launcher, and a smoke entry. Signing,
notarization, and updates are owner-gated and stay out.

    python -m projects.uwuchat.local_node.packaging_build \
        --client-dist /tmp/client-dist \
        --site-packages /path/to/site-packages \
        --requirements-frozen /path/to/requirements-frozen.txt \
        --out-dir /tmp/bundle
"""

from __future__ import annotations

import argparse
import shutil
import venv
from pathlib import Path

from projects.uwuchat.local_node.packaging_content import (
    FROZEN_LAUNCHER_TEXT,
    LAUNCHER_TEXT,
    SMOKE_TEXT,
    UPDATES_TEXT,
    start_here_html,
)
from projects.uwuchat.local_node.packaging_layout import (
    LAUNCHER_NAME,
    LEGAL_PATHS,
    SMOKE_NAME,
    START_HERE_NAME,
    UPDATES_NAME,
    check_bundle,
    write_manifest,
)
from projects.uwuchat.local_node.packaging_python import (
    frozen_site_packages,
    vendor_python,
)

_IGNORE = shutil.ignore_patterns(
    "__pycache__", "*.pyc", "*.pyo", "node_modules", ".git"
)
_PRUNE_DEPS = frozenset({"nvidia", "triton"})
_SOURCE_TREES = (
    ("server/src", "app/server/src"),
    ("projects", "app/projects"),
    ("extensions", "app/extensions"),
)


def _arguments(argv: list[str] | None) -> argparse.Namespace:
    """Parse the bundle-build command line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=None)
    parser.add_argument("--client-dist", type=Path, required=True)
    parser.add_argument(
        "--site-packages", type=Path, action="append", required=True
    )
    parser.add_argument(
        "--requirements-frozen", type=Path, required=True
    )
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument(
        "--vendored-python",
        type=Path,
        default=None,
        help="standalone CPython 3.13 prefix to carry in-bundle",
    )
    parser.add_argument("--version", default="0.1.0")
    return parser.parse_args(argv)


def _repo_root(explicit: Path | None) -> Path:
    """Resolve the repository root from this file or the flag."""
    if explicit is not None:
        return explicit.resolve()
    return Path(__file__).resolve().parents[3]


def _copy_source(repo: Path, bundle: Path) -> None:
    """Copy engine, project, and extension source into ``app/``."""
    for source_rel, target_rel in _SOURCE_TREES:
        if source_rel == "projects":
            continue
        shutil.copytree(
            repo / source_rel, bundle / target_rel, ignore=_IGNORE
        )
    _copy_project(repo, bundle)


def _copy_project(repo: Path, bundle: Path) -> None:
    """Copy only the UwUChat project tree the node imports."""
    src = repo / "projects" / "uwuchat"
    dst = bundle / "app" / "projects" / "uwuchat"
    for name in ("local_node", "server", "hooks"):
        shutil.copytree(src / name, dst / name, ignore=_IGNORE)
    for name in ("config.py", "lifecycle.py", "tool_config.py"):
        shutil.copy2(src / name, dst / name)
    for parent in (repo / "projects", src):
        init = parent / "__init__.py"
        if init.is_file():
            rel = parent.relative_to(repo)
            shutil.copy2(init, bundle / "app" / rel / "__init__.py")


def _copy_legal(repo: Path, bundle: Path) -> None:
    """Copy Apache-2.0 ``LICENSE`` + ``LICENSING.md`` into ``legal/``."""
    candidate = repo / "projects" / "uwuchat"
    source_dir = candidate if candidate.is_dir() else repo
    (bundle / "legal").mkdir(parents=True, exist_ok=True)
    for relative in LEGAL_PATHS:
        source = source_dir / Path(relative).name
        if not source.is_file():
            raise SystemExit(f"missing legal source: {source}")
        shutil.copy2(source, bundle / relative)


def _prune_tests(bundle: Path) -> None:
    """Drop test trees from the staged app payload."""
    for tests in sorted((bundle / "app").rglob("tests")):
        if tests.is_dir():
            shutil.rmtree(tests)


def _site_packages(bundle: Path) -> Path:
    """Create the bundle venv skeleton; return its site dir."""
    venv.create(bundle / "venv", with_pip=False, symlinks=True)
    found = sorted((bundle / "venv").rglob("site-packages"))
    if not found:
        raise SystemExit("venv creation produced no site-packages")
    return found[0]


def _copy_deps(sources: list[Path], site: Path) -> None:
    """Merge pinned site-packages trees into the bundle venv."""
    for source in sources:
        for entry in sorted(source.iterdir()):
            if entry.name in _PRUNE_DEPS or entry.name == "__pycache__":
                continue
            target = site / entry.name
            if target.exists():
                continue
            _copy_entry(entry, target)


def _copy_entry(entry: Path, target: Path) -> None:
    """Copy one site-packages entry without bytecode caches."""
    if entry.is_dir() and not entry.is_symlink():
        shutil.copytree(entry, target, ignore=_IGNORE)
    else:
        shutil.copy2(entry, target, follow_symlinks=False)


def _write_text(path: Path, text: str, executable: bool) -> None:
    """Write one bundle text file, optionally executable."""
    path.write_text(text, encoding="utf-8")
    if executable:
        path.chmod(0o755)


def _stage_python(args: argparse.Namespace, bundle: Path) -> Path:
    """Stage the interpreter; return the deps target dir."""
    if args.vendored_python is not None:
        vendor_python(args.vendored_python.resolve(), bundle)
        return frozen_site_packages(bundle)
    return _site_packages(bundle)


def build_bundle(args: argparse.Namespace) -> Path:
    """Stage the full bundle directory; return its path."""
    repo = _repo_root(args.repo_root)
    bundle = args.out_dir.resolve()
    if bundle.exists():
        raise SystemExit(f"refusing existing out-dir: {bundle}")
    bundle.mkdir(parents=True)
    _copy_source(repo, bundle)
    _prune_tests(bundle)
    client = bundle / "app/projects/uwuchat/client/dist"
    shutil.copytree(args.client_dist, client)
    _copy_deps(args.site_packages, _stage_python(args, bundle))
    _copy_legal(repo, bundle)
    frozen = bundle / "requirements-frozen.txt"
    shutil.copy2(args.requirements_frozen, frozen)
    _write_bundle_texts(
        bundle, args.version, args.vendored_python is not None
    )
    return bundle


def _write_bundle_texts(
    bundle: Path, version: str, frozen: bool = False
) -> None:
    """Write the launcher, smoke, start page, and notes."""
    launcher = FROZEN_LAUNCHER_TEXT if frozen else LAUNCHER_TEXT
    _write_text(bundle / LAUNCHER_NAME, launcher, True)
    _write_text(bundle / SMOKE_NAME, SMOKE_TEXT, True)
    _write_text(bundle / UPDATES_NAME, UPDATES_TEXT, False)
    _write_text(
        bundle / START_HERE_NAME, start_here_html(frozen), False
    )
    _write_text(bundle / "VERSION", f"{version}\n", False)


def main(argv: list[str] | None = None) -> int:
    """Build, manifest, and layout-check one bundle."""
    args = _arguments(argv)
    bundle = build_bundle(args)
    write_manifest(bundle, args.version)
    problems = check_bundle(
        bundle,
        _repo_root(args.repo_root),
        frozen=args.vendored_python is not None,
    )
    if problems:
        raise SystemExit("bundle check failed: " + "; ".join(problems))
    print(f"bundle: {bundle}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
