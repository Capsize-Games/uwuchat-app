"""Assemble a version-stamped x86_64 AppImage from the onedir bundle.

Run from anywhere; paths resolve from this file:

    python packaging/linux/build_appimage.py
"""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import stat
import subprocess
import tomllib
import urllib.request
from pathlib import Path

APPIMAGETOOL_VERSION = "1.9.1"
APPIMAGETOOL_URL = (
    "https://github.com/AppImage/appimagetool/releases/download/"
    f"{APPIMAGETOOL_VERSION}/appimagetool-x86_64.AppImage"
)
APPIMAGETOOL_SIZE = 15092216
APPIMAGETOOL_SHA256 = "ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0"


def main(argv: list[str] | None = None) -> int:
    """Stage an AppDir and compress it into a versioned AppImage."""
    args = _arguments(argv)
    linux = Path(__file__).resolve().parent
    version = args.version or _package_version(linux)
    bundle = _resolve(args.bundle_dir, linux.parent / "dist" / "uwuchat")
    out_dir = _resolve(args.out_dir, linux.parent / "dist")
    work_dir = _resolve(args.work_dir, linux.parent / ".build" / "appimage")
    tools_dir = _resolve(args.tools_dir, linux.parent / ".build" / "tools")
    _require_bundle(bundle)
    tool = _ensure_appimagetool(tools_dir)
    appdir = _stage_appdir(linux, bundle, work_dir)
    artifact = _run_appimagetool(tool, appdir, out_dir, version)
    _report(artifact)
    return 0


def _arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle-dir", default=None)
    parser.add_argument("--out-dir", default=None)
    parser.add_argument("--work-dir", default=None)
    parser.add_argument("--tools-dir", default=None)
    parser.add_argument("--version", default=None)
    return parser.parse_args(argv)


def _package_version(linux: Path) -> str:
    pyproject = linux.parent.parent / "pyproject.toml"
    return tomllib.loads(pyproject.read_text())["project"]["version"]


def _resolve(value: str | None, default: Path) -> Path:
    return Path(value).expanduser().resolve() if value else default


def _require_bundle(bundle: Path) -> None:
    if not (bundle / "uwuchat").is_file():
        raise SystemExit(f"onedir bundle is missing: {bundle}")


def _ensure_appimagetool(tools_dir: Path) -> Path:
    """Fetch the pinned appimagetool and return a runnable extractor.

    The binary is pinned by sha256. A cached copy that verifies is
    reused without network; a failed download falls back to such a
    cache instead of failing the build.
    """
    tools_dir.mkdir(parents=True, exist_ok=True)
    image = tools_dir / f"appimagetool-{APPIMAGETOOL_VERSION}-x86_64.AppImage"
    if not _verified(image):
        try:
            print(f"downloading {APPIMAGETOOL_URL}")
            with urllib.request.urlopen(APPIMAGETOOL_URL) as response:
                image.write_bytes(response.read())
        except OSError as error:
            if not _verified(image):
                raise SystemExit(f"appimagetool fetch failed: {error}")
            print("download failed; reusing the verified cached copy")
    if not _verified(image):
        raise SystemExit("appimagetool failed its digest check")
    image.chmod(image.stat().st_mode | stat.S_IXUSR)
    root = tools_dir / "appimagetool-root"
    extracted = root / "squashfs-root" / "AppRun"
    if not extracted.is_file():
        root.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [str(image), "--appimage-extract"],
            check=True,
            cwd=root,
        )
    return extracted


def _verified(image: Path) -> bool:
    if not image.is_file():
        return False
    if image.stat().st_size != APPIMAGETOOL_SIZE:
        return False
    digest = hashlib.sha256(image.read_bytes()).hexdigest()
    return digest == APPIMAGETOOL_SHA256


def _stage_appdir(linux: Path, bundle: Path, work_dir: Path) -> Path:
    appdir = work_dir / "UwUchat.AppDir"
    if appdir.exists():
        shutil.rmtree(appdir)
    target = appdir / "usr" / "bin" / "uwuchat"
    shutil.copytree(bundle, target, symlinks=True)
    apprun = appdir / "AppRun"
    shutil.copy(linux / "AppRun", apprun)
    apprun.chmod(0o755)
    shutil.copy(linux / "uwuchat.desktop", appdir / "uwuchat.desktop")
    icon = appdir / "uwuchat.svg"
    shutil.copy(_package_icon(linux), icon)
    link = appdir / ".DirIcon"
    if link.is_symlink() or link.exists():
        link.unlink()
    link.symlink_to("uwuchat.svg")
    return appdir


def _package_icon(linux: Path) -> Path:
    return linux.parent.parent / "src" / "uwuchat_companion" / "uwuchat-icon.svg"


def _run_appimagetool(tool: Path, appdir: Path, out_dir: Path, version: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    artifact = out_dir / f"UwUchat-{version}-x86_64.AppImage"
    if artifact.exists():
        artifact.unlink()
    env = dict(os.environ, ARCH="x86_64")
    command = [str(tool), str(appdir), str(artifact)]
    print(f"+ {' '.join(command)}")
    completed = subprocess.run(
        command,
        env=env,
        capture_output=True,
        text=True,
    )
    print(completed.stdout[-1500:])
    if completed.returncode != 0:
        print(completed.stderr[-1500:])
        raise SystemExit("appimagetool failed")
    return artifact


def _report(artifact: Path) -> None:
    digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
    size = artifact.stat().st_size / 1_000_000
    print(f"appimage: {artifact} ({size:.1f} MB)")
    print(f"sha256: {digest}")


if __name__ == "__main__":
    raise SystemExit(main())
