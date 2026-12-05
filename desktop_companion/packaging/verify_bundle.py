"""Verify a built onedir bundle without shipping anything.

python packaging/verify_bundle.py --bundle-dir packaging/dist/uwuchat
"""

from __future__ import annotations

import argparse
import contextlib
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from subprocess import CompletedProcess


def main(argv: list[str] | None = None) -> int:
    """Check bundle layout, closure, and the headless self-test."""
    args = _arguments(argv)
    packaging = Path(__file__).resolve().parent
    bundle = _bundle_dir(args.bundle_dir, packaging)
    if args.self_test_only:
        with _display() as env:
            _run(
                [str(_executable(bundle)), "--self-test"],
                args.timeout,
                marker="SELFTEST PASS",
                env=env,
            )
        return 0
    _check_layout(bundle)
    _check_no_local_server(bundle, packaging)
    _check_help(bundle, args.timeout)
    _check_self_test(bundle, args.timeout, args.net_off)
    print("VERIFY PASS")
    return 0


def _arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle-dir", default=None)
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument(
        "--net-off",
        action="store_true",
        help="run the self-test without network when able",
    )
    parser.add_argument("--self-test-only", action="store_true", help=argparse.SUPPRESS)
    return parser.parse_args(argv)


def _bundle_dir(value: str | None, packaging: Path) -> Path:
    if value:
        return Path(value).expanduser().resolve()
    return packaging / "dist" / "uwuchat"


def _check_layout(bundle: Path) -> None:
    suffix = ".exe" if sys.platform == "win32" else ""
    data_roots = [bundle / "_internal", bundle]
    expected = [bundle / f"uwuchat{suffix}"]
    for relative in (
        "uwuchat_companion/transcript/index.html",
        "uwuchat_companion/uwuchat-ghost.png",
    ):
        if not any((root / relative).is_file() for root in data_roots):
            expected.append(bundle / relative)
    missing = [str(path) for path in expected if not path.is_file()]
    if missing:
        raise SystemExit(f"bundle layout is missing: {', '.join(missing)}")
    print("verify: bundle layout: PASS")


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


def _check_no_local_server(bundle: Path, packaging: Path) -> None:
    offenders = sorted(
        str(path)
        for path in bundle.rglob("*")
        if any(banned in path.name.lower() for banned in BANNED_MODULES)
    )
    pins = [packaging / "requirements-build.txt"]
    frozen = bundle.parent / "requirements-frozen.txt"
    if frozen.is_file():
        pins.append(frozen)
    for pin in pins:
        text = pin.read_text().lower()
        offenders.extend(
            f"{pin}:{banned}" for banned in BANNED_MODULES if banned in text
        )
    if offenders:
        raise SystemExit(f"excluded runtime leaked in: {offenders[0]}")
    print("verify: no server/model/MCP runtime in bundle or pins: PASS")


def _check_help(bundle: Path, timeout: int) -> None:
    result = _run([str(_executable(bundle)), "--help"], timeout)
    if "--self-test" not in result.stdout:
        raise SystemExit("frozen --help lacks the self-test flag")
    print("verify: frozen --help: PASS")


def _check_self_test(bundle: Path, timeout: int, net_off: bool) -> None:
    if net_off and _network_isolation_available():
        # Xvfb starts inside the namespace too: X clients reach it
        # over the abstract socket, which a net namespace isolates.
        script = str(Path(__file__).resolve())
        _run(
            [
                "unshare",
                "-rn",
                "--",
                sys.executable,
                script,
                "--bundle-dir",
                str(bundle),
                "--self-test-only",
            ],
            timeout,
            marker="SELFTEST PASS",
        )
    else:
        if net_off:
            print("verify: network isolation unavailable; ran with network")
        with _display() as env:
            _run(
                [str(_executable(bundle)), "--self-test"],
                timeout,
                marker="SELFTEST PASS",
                env=env,
            )
    print("verify: headless self-test: PASS")


@contextlib.contextmanager
def _display():
    """Yield child env with a working X display on Linux.

    A preset DISPLAY is only trusted when something answers on it;
    otherwise a private Xvfb starts on :99.
    """
    if os.name != "posix":
        yield None
        return
    if _display_ready(os.environ.get("DISPLAY")):
        yield None
        return
    if shutil.which("Xvfb") is None:
        print("verify: Xvfb unavailable; trying the native platform")
        yield None
        return
    server = subprocess.Popen(
        ["Xvfb", ":99", "-screen", "0", "1280x1024x24", "-nolisten", "tcp", "-ac"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        _wait_for_xvfb()
        yield {"DISPLAY": ":99", "QT_QPA_PLATFORM": "xcb"}
    finally:
        server.terminate()
        server.wait(timeout=10)


def _display_ready(display: str | None) -> bool:
    """Return whether a local X display answers on its socket."""
    if not display or os.name != "posix":
        return False
    host, _, screen = display.partition(":")
    number = screen.split(".")[0]
    if host not in ("", "localhost", "unix") or not number.isdigit():
        return True
    return _socket_answers(f"\0/tmp/.X11-unix/X{number}")


def _socket_answers(address: str) -> bool:
    import socket as socket_module

    try:
        probe = socket_module.socket(socket_module.AF_UNIX, socket_module.SOCK_STREAM)
        probe.settimeout(1)
        probe.connect(address)
        probe.close()
        return True
    except OSError:
        return False


def _wait_for_xvfb() -> None:
    """Wait until Xvfb accepts connections, not just creates a socket."""
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if _socket_answers("\0/tmp/.X11-unix/X99"):
            return
        time.sleep(0.2)


def _network_isolation_available() -> bool:
    """Return whether a network-namespace subprocess can run here."""
    if os.name != "posix" or shutil.which("unshare") is None:
        return False
    probe = subprocess.run(
        ["unshare", "-rn", "true"],
        capture_output=True,
    )
    return probe.returncode == 0


def _executable(bundle: Path) -> Path:
    suffix = ".exe" if sys.platform == "win32" else ""
    return bundle / f"uwuchat{suffix}"


def _run(
    command: list[str],
    timeout: int,
    marker: str = "",
    env: dict[str, str] | None = None,
) -> CompletedProcess[str]:
    child_env = dict(os.environ, **env) if env else None
    completed = subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=child_env,
    )
    print(completed.stdout[-2000:])
    if completed.returncode != 0:
        raise SystemExit(
            f"{command[-1]} exited {completed.returncode}: {completed.stderr[-500:]}"
        )
    if marker and marker not in completed.stdout:
        raise SystemExit(f"missing marker: {marker}")
    return completed


if __name__ == "__main__":
    raise SystemExit(main())
