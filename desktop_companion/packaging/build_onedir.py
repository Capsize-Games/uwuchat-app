"""Build the versioned onedir desktop bundle in an isolated venv.

Run from anywhere; paths resolve from this file:

    python projects/uwuchat/desktop_companion/packaging/build_onedir.py
"""

from __future__ import annotations

import argparse
import os
import subprocess
import venv
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    """Create the venv, install pinned inputs, and run PyInstaller."""
    args = _arguments(argv)
    packaging = Path(__file__).resolve().parent
    root = packaging.parent.parent.parent.parent
    venv_dir = _resolve(args.venv_dir, packaging / ".build" / "venv")
    dist_dir = _resolve(args.dist_dir, packaging / "dist")
    work_dir = _resolve(args.work_dir, packaging / ".build" / "work")
    create_venv(venv_dir)
    python = venv_python(venv_dir)
    install_inputs(python, packaging, root)
    freeze_requirements(python, dist_dir)
    run_pyinstaller(python, packaging, dist_dir, work_dir)
    prune_optional_plugins(dist_dir)
    check_closure(dist_dir)
    report_bundle(dist_dir)
    return 0


def _arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--venv-dir", default=None)
    parser.add_argument("--dist-dir", default=None)
    parser.add_argument("--work-dir", default=None)
    return parser.parse_args(argv)


def _resolve(value: str | None, default: Path) -> Path:
    return Path(value).expanduser().resolve() if value else default


def create_venv(venv_dir: Path) -> None:
    if venv_python(venv_dir).exists():
        print(f"reusing build venv: {venv_dir}")
        return
    print(f"creating build venv: {venv_dir}")
    venv.create(venv_dir, with_pip=True)


def venv_python(venv_dir: Path) -> Path:
    binary = "Scripts" if os.name == "nt" else "bin"
    suffix = ".exe" if os.name == "nt" else ""
    return venv_dir / binary / f"python{suffix}"


def install_inputs(python: Path, packaging: Path, root: Path) -> None:
    _pip(python, "install", "-r", str(packaging / "requirements-build.txt"))
    api_client = os.environ.get("UWUCHAT_API_CLIENT_PATH", "").strip()
    if api_client:
        _pip(python, "install", api_client)
    elif (root / "packages" / "uwuchat-api-client").is_dir():
        _pip(python, "install", str(root / "packages" / "uwuchat-api-client"))
    _pip(python, "install", str(packaging.parent))


def _pip(python: Path, *args: str) -> None:
    command = [str(python), "-m", "pip", *args]
    print(f"+ {' '.join(command)}")
    subprocess.run(command, check=True)


def freeze_requirements(python: Path, dist_dir: Path) -> None:
    dist_dir.mkdir(parents=True, exist_ok=True)
    frozen = subprocess.run(
        [str(python), "-m", "pip", "freeze"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    (dist_dir / "requirements-frozen.txt").write_text(frozen)
    print(f"wrote {dist_dir / 'requirements-frozen.txt'}")


def run_pyinstaller(
    python: Path, packaging: Path, dist_dir: Path, work_dir: Path
) -> None:
    env = dict(os.environ, PYTHONHASHSEED="0")
    command = [
        str(python),
        "-m",
        "PyInstaller",
        str(packaging / "uwuchat.spec"),
        "--noconfirm",
        "--clean",
        "--distpath",
        str(dist_dir),
        "--workpath",
        str(work_dir),
    ]
    print(f"+ {' '.join(command)}")
    subprocess.run(command, check=True, env=env)


def prune_optional_plugins(dist_dir: Path) -> None:
    """Drop Qt plugins whose system dependencies we do not ship.

    libqgtk3 applies the GTK3 desktop theme; without the GTK3 stack
    Qt skips it, so shipping it only adds unresolved libraries.
    """
    for plugin in (dist_dir / "uwuchat").rglob("libqgtk3.so"):
        plugin.unlink()
        print(f"pruned optional plugin: {plugin.name}")


def check_closure(dist_dir: Path) -> None:
    """Fail when any bundled library misses a dependency.

    Runs where the bundle was built, so every system library the
    build image provides resolves; anything still missing is a
    bundle defect minimal targets would hit.
    """
    if os.name == "nt":
        return
    bundle = dist_dir / "uwuchat"
    missing: dict[str, list[str]] = {}
    targets = sorted(bundle.rglob("*.so*"))
    targets += sorted(bundle.rglob("libexec/*"))
    targets.append(bundle / "uwuchat")
    for target in targets:
        if target.is_symlink() or not target.is_file():
            continue
        result = subprocess.run(
            ["ldd", str(target)],
            capture_output=True,
            text=True,
        )
        for line in result.stdout.splitlines():
            if "not found" not in line:
                continue
            missing.setdefault(line.split()[0], []).append(
                str(target.relative_to(bundle)),
            )
    if missing:
        details = "; ".join(
            f"{lib} (wanted by {', '.join(sorted(set(users)))})"
            for lib, users in sorted(missing.items())
        )
        raise SystemExit(f"bundle closure is missing: {details}")
    print("build: shared-library closure: PASS")


def report_bundle(dist_dir: Path) -> None:
    bundle = dist_dir / "uwuchat"
    size = sum(
        path.stat().st_size
        for path in bundle.rglob("*")
        if path.is_file() and not path.is_symlink()
    )
    print(f"bundle: {bundle} ({size / 1_000_000:.1f} MB)")


if __name__ == "__main__":
    raise SystemExit(main())
