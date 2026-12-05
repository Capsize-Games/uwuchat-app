"""Wrap the Local Node bundle in a versioned x86_64 AppImage.

Mirrors ``desktop_companion/packaging/linux/build_appimage.py``:
stage an AppDir around the onedir-shaped bundle from
``packaging_build.py``, then compress it with the pinned
``appimagetool``. Unsigned technical artifact only.

    python packaging/linux/build_appimage.py \
        --bundle-dir /tmp/b19/bundle/<bundle> \
        --out-dir /tmp/b19/dist --work-dir /tmp/b19/appdir-work \
        --tools-dir /tmp/b19/tools
"""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import stat
import subprocess
import urllib.request
from pathlib import Path

APPIMAGETOOL_VERSION = "1.9.1"
APPIMAGETOOL_URL = (
    "https://github.com/AppImage/appimagetool/releases/download/"
    f"{APPIMAGETOOL_VERSION}/appimagetool-x86_64.AppImage"
)
APPIMAGETOOL_SIZE = 15092216
APPIMAGETOOL_SHA256 = (
    "ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0"
)
PAYLOAD_PARTS = ("usr", "lib", "uwuchat-local-node")
REQUIRED_BUNDLE_FILES = (
    "uwuchat-node",
    "VERSION",
    "bundle-manifest.json",
    "legal/LICENSE",
)


def main(argv: list[str] | None = None) -> int:
    """Stage an AppDir and compress it into a versioned AppImage."""
    args = _arguments(argv)
    linux = Path(__file__).resolve().parent
    bundle = Path(args.bundle_dir).expanduser().resolve()
    _require_bundle(bundle)
    version = args.version or _bundle_version(bundle)
    out_dir = _resolve(args.out_dir, linux.parents[1] / "dist")
    work_dir = _resolve(args.work_dir, linux.parents[1] / ".build")
    tools_dir = _resolve(args.tools_dir, work_dir / "tools")
    tool = _ensure_appimagetool(tools_dir)
    appdir = _stage_appdir(linux, bundle, work_dir)
    artifact = _run_appimagetool(tool, appdir, out_dir, version)
    _report(artifact)
    return 0


def _arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle-dir", required=True)
    parser.add_argument("--out-dir", default=None)
    parser.add_argument("--work-dir", default=None)
    parser.add_argument("--tools-dir", default=None)
    parser.add_argument("--version", default=None)
    return parser.parse_args(argv)


def _bundle_version(bundle: Path) -> str:
    return (bundle / "VERSION").read_text(encoding="utf-8").strip()


def _resolve(value: str | None, default: Path) -> Path:
    return Path(value).expanduser().resolve() if value else default


def _require_bundle(bundle: Path) -> None:
    for relative in REQUIRED_BUNDLE_FILES:
        if not (bundle / relative).is_file():
            raise SystemExit(f"bundle is missing {relative}: {bundle}")


def _ensure_appimagetool(tools_dir: Path) -> Path:
    """Return the pinned appimagetool AppRun, fetching if needed."""
    tools_dir.mkdir(parents=True, exist_ok=True)
    name = f"appimagetool-{APPIMAGETOOL_VERSION}-x86_64.AppImage"
    image = tools_dir / name
    if not _verified(image):
        _fetch_appimagetool(image)
    if not _verified(image):
        raise SystemExit("appimagetool failed its digest check")
    image.chmod(image.stat().st_mode | stat.S_IXUSR)
    return _extract_appimagetool(tools_dir, image)


def _fetch_appimagetool(image: Path) -> None:
    try:
        print(f"downloading {APPIMAGETOOL_URL}")
        with urllib.request.urlopen(APPIMAGETOOL_URL) as response:
            image.write_bytes(response.read())
    except OSError as error:
        if not _verified(image):
            raise SystemExit(f"appimagetool fetch failed: {error}")
        print("download failed; reusing the verified cached copy")


def _verified(image: Path) -> bool:
    if not image.is_file():
        return False
    if image.stat().st_size != APPIMAGETOOL_SIZE:
        return False
    digest = hashlib.sha256(image.read_bytes()).hexdigest()
    return digest == APPIMAGETOOL_SHA256


def _extract_appimagetool(tools_dir: Path, image: Path) -> Path:
    root = tools_dir / "appimagetool-root"
    extracted = root / "squashfs-root" / "AppRun"
    if not extracted.is_file():
        root.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [str(image), "--appimage-extract"], check=True, cwd=root
        )
    return extracted


def _stage_appdir(linux: Path, bundle: Path, work_dir: Path) -> Path:
    appdir = work_dir / "UwUChat-LocalNode.AppDir"
    if appdir.exists():
        shutil.rmtree(appdir)
    payload = appdir.joinpath(*PAYLOAD_PARTS)
    shutil.copytree(bundle, payload, symlinks=True)
    apprun = appdir / "AppRun"
    shutil.copy(linux / "AppRun", apprun)
    apprun.chmod(0o755)
    desktop = "uwuchat-local-node.desktop"
    shutil.copy(linux / desktop, appdir / desktop)
    icon = appdir / "uwuchat-local-node.svg"
    shutil.copy(_package_icon(linux), icon)
    link = appdir / ".DirIcon"
    link.symlink_to("uwuchat-local-node.svg")
    return appdir


def _package_icon(linux: Path) -> Path:
    uwuchat = linux.parents[2]
    return (
        uwuchat
        / "desktop_companion"
        / "src"
        / "uwuchat_companion"
        / "uwuchat-icon.svg"
    )


def _run_appimagetool(
    tool: Path, appdir: Path, out_dir: Path, version: str
) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    artifact = out_dir / f"UwUChat-LocalNode-{version}-x86_64.AppImage"
    if artifact.exists():
        artifact.unlink()
    env = dict(os.environ, ARCH="x86_64")
    command = [str(tool), str(appdir), str(artifact)]
    print(f"+ {' '.join(command)}")
    completed = subprocess.run(
        command, check=False, env=env, capture_output=True, text=True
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
