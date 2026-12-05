"""Build the Windows per-user Setup.exe with Inno Setup.

Runs on native x64 Windows only; never cross-compiled:

    python packaging/windows/build_setup.py

Stages: build venv with pinned inputs, icon/version assets
rendered with the venv's Pillow, frozen onedir bundle, ISCC.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

ISCC_CANDIDATES = (
    Path(r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"),
    Path(r"C:\Program Files\Inno Setup 6\ISCC.exe"),
)


def main(argv: list[str] | None = None) -> int:
    """Freeze the bundle, stamp assets, and compile Setup.exe."""
    args = _arguments(argv)
    windows = Path(__file__).resolve().parent
    packaging = windows.parent
    _require_windows()
    sys.path.insert(0, str(packaging))
    import build_onedir

    version = args.version or _package_version(windows)
    venv_dir = _resolve(args.venv_dir, packaging / ".build" / "venv")
    dist_dir = _resolve(args.dist_dir, packaging / "dist")
    work_dir = _resolve(args.work_dir, packaging / ".build" / "work")
    bundle = _resolve(args.bundle_dir, dist_dir / "uwuchat")
    out_dir = _resolve(args.out_dir, dist_dir)
    assets = _resolve(args.assets_dir, windows / ".build" / "assets")
    root = packaging.parent.parent.parent.parent
    build_onedir.create_venv(venv_dir)
    python = build_onedir.venv_python(venv_dir)
    # Idempotent: seconds when a previous run already installed.
    build_onedir.install_inputs(python, packaging, root)
    icon, version_file = _render_assets(python, windows, assets, version)
    _stamp_freeze_env(icon, version_file)
    if not args.skip_freeze:
        build_onedir.freeze_requirements(python, dist_dir)
        build_onedir.run_pyinstaller(python, packaging, dist_dir, work_dir)
        build_onedir.prune_optional_plugins(dist_dir)
        build_onedir.check_closure(dist_dir)
        build_onedir.report_bundle(dist_dir)
    installer = _compile_setup(windows, bundle, out_dir, version, icon, args.iscc)
    _report(installer)
    return 0


def _arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle-dir", default=None)
    parser.add_argument("--dist-dir", default=None)
    parser.add_argument("--out-dir", default=None)
    parser.add_argument("--work-dir", default=None)
    parser.add_argument("--venv-dir", default=None)
    parser.add_argument("--assets-dir", default=None)
    parser.add_argument("--iscc", default=None)
    parser.add_argument("--version", default=None)
    parser.add_argument("--skip-freeze", action="store_true")
    return parser.parse_args(argv)


def _require_windows() -> None:
    if os.name != "nt":
        raise SystemExit("Setup.exe builds on native Windows only")


def _package_version(windows: Path) -> str:
    pyproject = windows.parent.parent / "pyproject.toml"
    return tomllib.loads(pyproject.read_text())["project"]["version"]


def _resolve(value: str | None, default: Path) -> Path:
    return Path(value).expanduser().resolve() if value else default


def _render_assets(
    python: Path, windows: Path, assets: Path, version: str
) -> tuple[Path, Path]:
    command = [
        str(python),
        str(windows / "make_assets.py"),
        "--assets-dir",
        str(assets),
        "--version",
        version,
    ]
    print(f"+ {' '.join(command)}")
    subprocess.run(command, check=True)
    return assets / "uwuchat.ico", assets / "version_info.txt"


def _stamp_freeze_env(icon: Path, version_file: Path) -> None:
    os.environ["UWUCHAT_WIN_ICON"] = str(icon)
    os.environ["UWUCHAT_WIN_VERSION"] = str(version_file)


def _compile_setup(
    windows: Path,
    bundle: Path,
    out_dir: Path,
    version: str,
    icon: Path,
    iscc_flag: str | None,
) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    command = [
        str(_locate_iscc(iscc_flag)),
        f"/DUwUchatVersion={version}",
        f"/DUwUchatBundle={bundle}",
        f"/DUwUchatIcon={icon}",
        f"/O{out_dir}",
        str(windows / "uwuchat.iss"),
    ]
    print(f"+ {' '.join(command)}")
    subprocess.run(command, check=True)
    installers = sorted(out_dir.glob(f"UwUchat-Setup-{version}-*.exe"))
    if not installers:
        raise SystemExit("ISCC produced no installer")
    return installers[0]


def _locate_iscc(iscc_flag: str | None) -> Path:
    if iscc_flag:
        return Path(iscc_flag)
    found = shutil.which("ISCC")
    if found:
        return Path(found)
    for candidate in ISCC_CANDIDATES:
        if candidate.is_file():
            return candidate
    raise SystemExit("ISCC.exe not found; install Inno Setup 6")


def _report(installer: Path) -> None:
    digest = hashlib.sha256(installer.read_bytes()).hexdigest()
    size = installer.stat().st_size / 1_000_000
    print(f"setup: {installer} ({size:.1f} MB)")
    print(f"sha256: {digest}")


if __name__ == "__main__":
    raise SystemExit(main())
