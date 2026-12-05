"""Verify the Linux installers without installing anything.

Extracts the .deb data tree and the AppImage payload, checks their
structure, then runs the frozen self-test from each tree:

    python packaging/linux/verify_installers.py --deb dist/pkg.deb \\
        --appimage dist/UwUchat.AppImage
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    """Check installer structure and run both self-tests."""
    args = _arguments(argv)
    linux = Path(__file__).resolve().parent
    work = _resolve(args.work_dir, linux.parent / ".build" / "verify")
    deb_tree = _check_deb(Path(args.deb).expanduser().resolve(), work)
    app_tree = _check_appimage(
        Path(args.appimage).expanduser().resolve(),
        work,
    )
    with _display():
        _self_test(linux.parent / "verify_bundle.py", deb_tree, args.timeout)
        _self_test(linux.parent / "verify_bundle.py", app_tree, args.timeout)
        _self_test_through_apprun(app_tree, args.timeout)
    print("INSTALLERS VERIFY PASS")
    return 0


def _arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--deb", required=True)
    parser.add_argument("--appimage", required=True)
    parser.add_argument("--work-dir", default=None)
    parser.add_argument("--timeout", type=int, default=240)
    return parser.parse_args(argv)


def _resolve(value: str | None, default: Path) -> Path:
    return Path(value).expanduser().resolve() if value else default


def _check_deb(deb: Path, work: Path) -> Path:
    """Validate the .deb members and extract its data tree."""
    members = _read_ar(deb)
    if [name for name, _ in members] != [
        "debian-binary",
        "control.tar.gz",
        "data.tar.gz",
    ]:
        raise SystemExit(f".deb members are wrong: {deb}")
    control = _read_control(members[1][1])
    for field in (
        "Package: uwuchat",
        "Architecture: amd64",
        "Maintainer: Capsize LLC <contact@uwuchat.com>",
    ):
        if field not in control:
            raise SystemExit(f".deb control lacks {field!r}")
    tree = work / "deb"
    if tree.exists():
        shutil.rmtree(tree)
    tree.mkdir(parents=True)
    with tempfile.NamedTemporaryFile(suffix=".tar.gz") as handle:
        handle.write(members[2][1])
        handle.flush()
        with tarfile.open(handle.name) as tar:
            names = tar.getnames()
            if any(part == "DEBIAN" for name in names for part in Path(name).parts):
                raise SystemExit(".deb data tree contains DEBIAN")
            tar.extractall(tree, filter="fully_trusted")
    expected = [
        tree / "opt" / "uwuchat" / "uwuchat",
        tree / "usr" / "bin" / "uwuchat",
        tree / "usr" / "share" / "applications" / "uwuchat.desktop",
    ]
    missing = [str(path) for path in expected if not path.is_file()]
    if missing:
        raise SystemExit(f".deb tree is missing: {', '.join(missing)}")
    print("verify: .deb structure: PASS")
    return tree / "opt" / "uwuchat"


def _read_ar(deb: Path) -> list[tuple[str, bytes]]:
    data = deb.read_bytes()
    if not data.startswith(b"!<arch>\n"):
        raise SystemExit(f"not an ar archive: {deb}")
    members = []
    offset = 8
    while offset < len(data):
        header = data[offset : offset + 60]
        name = header[0:16].decode().strip().rstrip("/")
        size = int(header[48:58].decode().strip())
        start = offset + 60
        members.append((name, data[start : start + size]))
        offset = start + size + (size % 2)
    return members


def _read_control(blob: bytes) -> str:
    with tempfile.NamedTemporaryFile(suffix=".tar.gz") as handle:
        handle.write(blob)
        handle.flush()
        with tarfile.open(handle.name) as tar:
            member = tar.extractfile("./control")
            if member is None:
                raise SystemExit(".deb control archive lacks control")
            return member.read().decode()


def _check_appimage(image: Path, work: Path) -> Path:
    """Validate the AppImage header and extract its payload."""
    magic = image.read_bytes()[:4]
    if magic != b"\x7fELF":
        raise SystemExit(f"not an ELF AppImage: {image}")
    root = work / "appimage"
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True)
    subprocess.run(
        [str(image), "--appimage-extract"], check=True, cwd=root, capture_output=True
    )
    tree = root / "squashfs-root" / "usr" / "bin" / "uwuchat"
    apprun = root / "squashfs-root" / "AppRun"
    if not (tree / "uwuchat").is_file() or not apprun.is_file():
        raise SystemExit("AppImage payload lacks the bundle or AppRun")
    for name in (
        "QTWEBENGINEPROCESS_PATH",
        "QTWEBENGINE_RESOURCES_PATH",
        "QTWEBENGINE_LOCALES_PATH",
    ):
        if name not in apprun.read_text():
            raise SystemExit(f"AppRun lacks {name}")
    print("verify: AppImage structure: PASS")
    return tree


def _self_test(verify: Path, bundle: Path, timeout: int) -> None:
    completed = subprocess.run(
        [sys.executable, str(verify), "--bundle-dir", str(bundle), "--self-test-only"],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if "SELFTEST PASS" not in completed.stdout:
        print(completed.stdout[-2000:])
        print(completed.stderr[-2000:])
        raise SystemExit(f"self-test failed for {bundle}")
    print(f"verify: self-test from {bundle.parent.name}: PASS")


def _self_test_through_apprun(bundle: Path, timeout: int) -> None:
    """Run the self-test via AppRun to exercise its relocation."""
    apprun = bundle.parent.parent.parent / "AppRun"
    completed = subprocess.run(
        [str(apprun), "--self-test"],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if "SELFTEST PASS" not in completed.stdout:
        print(completed.stdout[-2000:])
        print(completed.stderr[-2000:])
        raise SystemExit("self-test through AppRun failed")
    print("verify: self-test through AppRun: PASS")


class _display:
    """Ensure child processes inherit a working X display."""

    def __init__(self) -> None:
        self.server: subprocess.Popen[bytes] | None = None

    def __enter__(self) -> None:
        if _display_ready(os.environ.get("DISPLAY")):
            return
        if shutil.which("Xvfb") is None:
            return
        self.server = subprocess.Popen(
            ["Xvfb", ":98", "-screen", "0", "1280x1024x24", "-nolisten", "tcp", "-ac"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        _wait_for_socket(":98")
        os.environ["DISPLAY"] = ":98"
        os.environ.setdefault("QT_QPA_PLATFORM", "xcb")

    def __exit__(self, *exc: object) -> None:
        if self.server is not None:
            self.server.terminate()
            self.server.wait(timeout=10)


def _display_ready(display: str | None) -> bool:
    if not display or os.name != "posix":
        return False
    number = display.rsplit(":", 1)[-1].split(".")[0]
    return Path(f"/tmp/.X11-unix/X{number}").exists()


def _wait_for_socket(display: str) -> None:
    number = display.rsplit(":", 1)[-1]
    path = Path(f"/tmp/.X11-unix/X{number}")
    for _ in range(100):
        if path.exists():
            return
        time.sleep(0.1)
    raise SystemExit("Xvfb did not start")


if __name__ == "__main__":
    raise SystemExit(main())
