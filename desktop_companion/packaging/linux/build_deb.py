"""Assemble a version-stamped amd64 .deb from the onedir bundle.

Pure Python (no dpkg-deb needed). Run from anywhere:

    python packaging/linux/build_deb.py
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import tarfile
import tempfile
import tomllib
from pathlib import Path

# Ubuntu 24.04 (noble) package names, including the time_t64 renames.
DEPENDS = [
    "libc6",
    "libatomic1",
    "libasound2",
    "libatk1.0-0",
    "libatk-bridge2.0-0",
    "libbsd0",
    "libcups2",
    "libdbus-1-3",
    "libdrm2",
    "libegl1",
    "libexpat1",
    "libffi8",
    "libfontconfig1",
    "libfreetype6",
    "libgbm1",
    "libgcc-s1",
    "libgl1",
    "libglib2.0-0t64",
    "libgssapi-krb5-2",
    "libmd0",
    "libnspr4",
    "libnss3",
    "libopengl0",
    "libpcre2-8-0",
    "libpng16-16t64",
    "libpulse0",
    "libstdc++6",
    "libuuid1",
    "libvulkan1",
    "libx11-6",
    "libx11-xcb1",
    "libxau6",
    "libxcb-cursor0",
    "libxcb-icccm4",
    "libxcb-image0",
    "libxcb-keysyms1",
    "libxcb-randr0",
    "libxcb-render-util0",
    "libxcb-shape0",
    "libxcb-shm0",
    "libxcb-sync1",
    "libxcb-xfixes0",
    "libxcb-xinerama0",
    "libxcb-xkb1",
    "libxcomposite1",
    "libxcursor1",
    "libxdamage1",
    "libxdmcp6",
    "libxext6",
    "libxfixes3",
    "libxi6",
    "libxkbcommon-x11-0",
    "libxrandr2",
    "libxrender1",
    "libxshmfence1",
    "libxslt1.1",
    "libxtst6",
    "zlib1g",
]
MAINTAINER = "Capsize LLC <contact@uwuchat.com>"
DESCRIPTION = """UwUchat desktop companion
 API-only native chat client for UwUchat instances.
 Ships its own Qt/WebEngine runtime; per-user data stays in the
 user's data directory and no services or users are installed."""


def main(argv: list[str] | None = None) -> int:
    """Stage package trees and write a versioned .deb archive."""
    args = _arguments(argv)
    linux = Path(__file__).resolve().parent
    version = args.version or _package_version(linux)
    bundle = _resolve(args.bundle_dir, linux.parent / "dist" / "uwuchat")
    out_dir = _resolve(args.out_dir, linux.parent / "dist")
    work_dir = _resolve(args.work_dir, linux.parent / ".build" / "deb")
    _require_bundle(bundle)
    root = _stage(linux, bundle, work_dir, version)
    artifact = _write_deb(root, out_dir, version)
    _report(artifact)
    return 0


def _arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle-dir", default=None)
    parser.add_argument("--out-dir", default=None)
    parser.add_argument("--work-dir", default=None)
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


def _stage(linux: Path, bundle: Path, work_dir: Path, version: str) -> Path:
    root = work_dir / "debroot"
    if root.exists():
        shutil.rmtree(root)
    target = root / "opt" / "uwuchat"
    shutil.copytree(bundle, target, symlinks=True)
    launcher = root / "usr" / "bin" / "uwuchat"
    launcher.parent.mkdir(parents=True)
    shutil.copy(linux / "uwuchat.sh", launcher)
    launcher.chmod(0o755)
    applications = root / "usr" / "share" / "applications"
    applications.mkdir(parents=True)
    shutil.copy(linux / "uwuchat.desktop", applications / "uwuchat.desktop")
    icons = root / "usr" / "share" / "icons" / "hicolor" / "scalable" / "apps"
    icons.mkdir(parents=True)
    shutil.copy(_package_icon(linux), icons / "uwuchat.svg")
    debian = root / "DEBIAN"
    debian.mkdir(parents=True)
    size_kb = _installed_size(root)
    (debian / "control").write_text(_control(version, size_kb))
    return root


def _installed_size(root: Path) -> int:
    """Return the installed data-tree size in KiB, excluding DEBIAN."""
    total = 0
    for path in root.rglob("*"):
        if path.is_file() and not path.is_symlink():
            if root / "DEBIAN" not in path.parents:
                total += path.stat().st_size
    return max(1, total // 1024)


def _package_icon(linux: Path) -> Path:
    return linux.parent.parent / "src" / "uwuchat_companion" / "uwuchat-icon.svg"


def _control(version: str, size_kb: int) -> str:
    depends = ", ".join(DEPENDS)
    return (
        "Package: uwuchat\n"
        f"Version: {version}\n"
        "Section: net\n"
        "Priority: optional\n"
        "Architecture: amd64\n"
        f"Maintainer: {MAINTAINER}\n"
        f"Depends: {depends}\n"
        f"Installed-Size: {size_kb}\n"
        f"Description: {DESCRIPTION}\n"
    )


def _write_deb(root: Path, out_dir: Path, version: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    artifact = out_dir / f"uwuchat_{version}_amd64.deb"
    with tempfile.TemporaryDirectory() as temporary:
        staging = Path(temporary)
        _tar(root / "DEBIAN", staging / "control.tar.gz", arcname=".")
        data = staging / "data.tar.gz"
        _tar(root, data, arcname=".", exclude={"DEBIAN"})
        members = [
            ("debian-binary", b"2.0\n"),
            ("control.tar.gz", (staging / "control.tar.gz").read_bytes()),
            ("data.tar.gz", data.read_bytes()),
        ]
        artifact.write_bytes(_ar(members))
    return artifact


def _tar(
    source: Path, output: Path, arcname: str, exclude: set[str] | None = None
) -> None:
    excluded = exclude or set()

    def _clean(info: tarfile.TarInfo) -> tarfile.TarInfo:
        info.uid = info.gid = 0
        info.uname = info.gname = "root"
        if info.isdir():
            info.mode = 0o755
        elif info.isfile():
            info.mode = 0o755 if info.mode & 0o111 else 0o644
        return info

    # GNU format: dpkg rejects the PAX extended headers PAX_FORMAT emits.
    with tarfile.open(output, "w:gz", format=tarfile.GNU_FORMAT) as handle:
        for path in sorted(source.rglob("*")):
            if excluded & set(path.relative_to(source).parts):
                continue
            name = f"{arcname}/{path.relative_to(source)}"
            handle.add(path, arcname=name, recursive=False, filter=_clean)


def _ar(members: list[tuple[str, bytes]]) -> bytes:
    chunks = [b"!<arch>\n"]
    for name, data in members:
        header = (
            f"{name}/".ljust(16)
            + "0".ljust(12)
            + "0".ljust(6)
            + "0".ljust(6)
            + "100644  "
            + str(len(data)).ljust(10)
            + "`\n"
        )
        chunks.append(header.encode("ascii"))
        chunks.append(data)
        if len(data) % 2:
            chunks.append(b"\n")
    return b"".join(chunks)


def _report(artifact: Path) -> None:
    digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
    size = artifact.stat().st_size / 1_000_000
    print(f"deb: {artifact} ({size:.1f} MB)")
    print(f"sha256: {digest}")


if __name__ == "__main__":
    raise SystemExit(main())
