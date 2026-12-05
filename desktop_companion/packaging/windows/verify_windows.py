"""Verify the Windows bundle and Setup.exe payload.

Checks installer policy in the Inno script, the frozen bundle
layout, excluded server/model components, and the installer
binary. The self-test gate uses the exit code because the
windowed executable has no console output:

    python packaging/windows/verify_windows.py --bundle-dir dist/uwuchat
"""

from __future__ import annotations

import argparse
import subprocess
import tomllib
from pathlib import Path

ENGINE_FILES = (
    "QtWebEngineProcess.exe",
    "qtwebengine_resources.pak",
    "icudtl.dat",
)
TRANSCRIPT_FILES = (
    "index.html",
    "uwuchat-ghost.png",
    "TRANSCRIPT_THIRD_PARTY_NOTICES.txt",
)
MODEL_SUFFIXES = {".pt", ".pth", ".onnx", ".gguf", ".safetensors"}
MIN_INSTALLER_BYTES = 50_000_000
ISS_POLICY = (
    "PrivilegesRequired=lowest",
    "ArchitecturesAllowed=x64compatible",
    "{localappdata}\\UwUchat",
    "restartreplace",
    "DelTree(",
)


def main(argv: list[str] | None = None) -> int:
    """Check the script policy, bundle, installer, and self-test."""
    args = _arguments(argv)
    windows = Path(__file__).resolve().parent
    version = args.version or _package_version(windows)
    _check_iss(windows / "uwuchat.iss")
    if args.iss_only:
        print("WINDOWS ISS VERIFY PASS")
        return 0
    bundle = _resolve(args.bundle_dir, windows.parent / "dist" / "uwuchat")
    _check_bundle(bundle, version)
    if args.installer:
        _check_installer(Path(args.installer), version)
    if args.self_test:
        _check_self_test(bundle, args.timeout)
    print("WINDOWS VERIFY PASS")
    return 0


def _arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle-dir", default=None)
    parser.add_argument("--installer", default=None)
    parser.add_argument("--version", default=None)
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--iss-only", action="store_true")
    return parser.parse_args(argv)


def _package_version(windows: Path) -> str:
    pyproject = windows.parent.parent / "pyproject.toml"
    return tomllib.loads(pyproject.read_text())["project"]["version"]


def _resolve(value: str | None, default: Path) -> Path:
    return Path(value).expanduser().resolve() if value else default


def _check_iss(script: Path) -> None:
    text = script.read_text()
    missing = [line for line in ISS_POLICY if line not in text]
    if missing:
        raise SystemExit(f".iss policy lacks: {', '.join(missing)}")
    print("verify: Inno Setup policy: PASS")


def _check_bundle(bundle: Path, version: str) -> None:
    executable = bundle / "uwuchat.exe"
    if not executable.is_file():
        raise SystemExit(f"bundle lacks uwuchat.exe: {bundle}")
    if executable.read_bytes()[:2] != b"MZ":
        raise SystemExit("uwuchat.exe is not a Windows executable")
    payload = bundle / "_internal" / "uwuchat_companion"
    missing_dirs = [
        str(path) for path in (payload, payload / "transcript") if not path.is_dir()
    ]
    if missing_dirs:
        raise SystemExit(f"bundle layout lacks: {', '.join(missing_dirs)}")
    names = {path.name for path in bundle.rglob("*") if path.is_file()}
    missing = [name for name in ENGINE_FILES + TRANSCRIPT_FILES if name not in names]
    if missing:
        raise SystemExit(f"bundle lacks: {', '.join(missing)}")
    _check_excluded(bundle)
    _check_version_stamp(executable, version)
    print("verify: Windows bundle payload: PASS")


BANNED_MODULES = (
    "uvicorn",
    "fastapi",
    "starlette",
    "torch",
    "diffusers",
    "transformers",
    "onnxruntime",
    "accelerate",
    "huggingface_hub",
    "safetensors",
    "mcp",
)


def _check_excluded(bundle: Path) -> None:
    offenders = sorted(
        str(path)
        for path in bundle.rglob("*")
        if path.suffix.lower() in MODEL_SUFFIXES
        or any(banned in path.name.lower() for banned in BANNED_MODULES)
    )
    if offenders:
        raise SystemExit(f"excluded payload leaked in: {offenders[0]}")


def _check_version_stamp(executable: Path, version: str) -> None:
    blob = executable.read_bytes()
    if version.encode("utf-16-le") not in blob:
        raise SystemExit("uwuchat.exe lacks the version resource")


def _check_installer(installer: Path, version: str) -> None:
    if not installer.is_file():
        raise SystemExit(f"installer is missing: {installer}")
    if version not in installer.name:
        raise SystemExit("installer name lacks the version")
    blob = installer.read_bytes()
    if blob[:2] != b"MZ":
        raise SystemExit("installer is not a Windows executable")
    if len(blob) < MIN_INSTALLER_BYTES:
        raise SystemExit("installer is too small to hold the payload")
    print("verify: Setup.exe binary: PASS")


def _check_self_test(bundle: Path, timeout: int) -> None:
    completed = subprocess.run(
        [str(bundle / "uwuchat.exe"), "--self-test"],
        capture_output=True,
        timeout=timeout,
    )
    if completed.returncode != 0:
        raise SystemExit("Windows self-test exited nonzero")
    print("verify: Windows self-test exit code: PASS")


if __name__ == "__main__":
    raise SystemExit(main())
