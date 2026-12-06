"""CLI entry point for the optional UwUchat desktop companion window."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import QApplication

from .companion_settings import selected_theme
from .instance import CompanionInstance
from .local_node import (
    default_origin,
    find_node_launcher,
    is_loopback_origin,
    node_is_up,
)
from .node_wait import NodeWaitWindow
from .oidc_config import resolve_oidc_issuer
from .origin import default_api_origin, normalize_origin
from .profile import resolve_base_path
from .selftest import run_self_test
from .splash import LoadingSplash
from .theme import apply_theme
from .window import CompanionWindow


def _arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    _add_origin_arguments(parser)
    _add_api_arguments(parser)
    commands = parser.add_mutually_exclusive_group()
    _add_command_arguments(commands)
    return parser.parse_args(argv)


def _add_origin_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--origin",
        help=(
            "Trusted UwUchat HTTPS or loopback origin, without a "
            "path. If omitted, the UwUChat app on this computer "
            "is used."
        ),
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Render the packaged transcript headlessly and exit.",
    )


def _add_api_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--api-origin",
        help=(
            "Trusted API origin; defaults to local port 8080 or "
            "the app origin."
        ),
    )
    parser.add_argument(
        "--oidc-issuer",
        help="Capsize issuer; discovered from /api/v1/auth/capsize/config if omitted.",
    )
def _add_command_arguments(commands) -> None:
    for command in ("toggle", "background", "quit"):
        commands.add_argument(f"--{command}", action="store_true")


def main(argv: list[str] | None = None) -> int:
    """Run the native companion window with an existing UwUchat account."""
    args = _arguments(argv)
    if args.self_test:
        return run_self_test()
    raw_origin = args.origin or default_origin()
    origins = _parse_origins(raw_origin, args.api_origin)
    if not origins:
        return 2
    explicit_issuer = bool(args.oidc_issuer)
    issuer = _parse_issuer(args.oidc_issuer, origins[1])
    if issuer is None:
        return 2
    if os.name == "posix":
        os.umask(0o077)
    QCoreApplication.setOrganizationName("UwUchat")
    QCoreApplication.setApplicationName("UwUchat")
    command = next((name for name in ("toggle", "background", "quit")
                    if getattr(args, name)), "show")
    return _run_window(*origins, issuer, command, explicit_issuer)


def _parse_issuer(value: str | None, api_origin: str) -> str | None:
    try:
        return resolve_oidc_issuer(value, api_origin)
    except ValueError as error:
        print(f"Invalid OIDC issuer: {error}", file=sys.stderr)
        return None


def _parse_origins(
    raw_origin: str, raw_api_origin: str | None
) -> tuple[str, str] | None:
    try:
        origin = normalize_origin(raw_origin)
        api_origin = (
            normalize_origin(raw_api_origin)
            if raw_api_origin
            else default_api_origin(origin)
        )
        return origin, api_origin
    except ValueError as error:
        print(f"Invalid origin: {error}", file=sys.stderr)
        return None


def _run_window(
    origin: str, api_origin: str, issuer: str, command: str,
    explicit_issuer: bool = False,
) -> int:
    app = QApplication(sys.argv[:1])
    app.setQuitOnLastWindowClosed(False)
    try:
        base_path = resolve_base_path()
    except OSError as error:
        print(
            f"Cannot prepare private companion data directory: {error}",
            file=sys.stderr,
        )
        return 1
    theme_name = selected_theme(base_path)
    apply_theme(app, theme_name)
    return _serve_window(app, origin, api_origin, issuer,
                         base_path, command, theme_name, explicit_issuer)


def _serve_window(app, origin, api_origin, issuer, base_path, command,
                  theme_name: str = "UwU", explicit_issuer: bool = False) -> int:
    instance = CompanionInstance(base_path)
    try:
        if not instance.start_or_send(command):
            return 0
    except OSError as error:
        print(f"Cannot contact companion: {error}", file=sys.stderr)
        return 1
    if command == "quit":
        return 0
    keep: list[object] = []
    _open_when_ready(app, instance, keep, origin, api_origin,
                     issuer, base_path, command, theme_name, explicit_issuer)
    return app.exec()


def _needs_wait(api_origin: str) -> bool:
    """Return whether this computer's UwUChat is closed."""
    return is_loopback_origin(api_origin) and not node_is_up(api_origin)


def _follow_found(
    origin: str, api_origin: str, issuer: str, found: str
) -> tuple[str, str, str]:
    """Move addresses that matched the old one to *found*."""
    if not found or found == api_origin:
        return origin, api_origin, issuer
    new_origin = found if origin == api_origin else origin
    new_issuer = found if issuer == api_origin else issuer
    return new_origin, found, new_issuer


def _open_when_ready(app: QApplication, instance: CompanionInstance,
                     keep: list[object], origin: str, api_origin: str,
                     issuer: str, base_path: Path, command: str,
                     theme_name: str, explicit_issuer: bool = False) -> None:
    def open_main(found: str = "") -> None:
        new_origin, new_api_origin, resolved_issuer = _follow_found(
            origin, api_origin, issuer, found
        )
        if not explicit_issuer:
            resolved_issuer = resolve_oidc_issuer(None, new_api_origin)
        _open_main_window(
            app, instance, keep, new_origin, new_api_origin,
            resolved_issuer, base_path, command, theme_name,
        )

    if not _needs_wait(api_origin):
        open_main()
        return
    wait = NodeWaitWindow(api_origin, find_node_launcher())
    keep.append(wait)
    wait.ready.connect(open_main)
    wait.cancelled.connect(app.quit)
    wait.show()


def _open_main_window(app: QApplication, instance: CompanionInstance,
                      keep: list[object], origin: str, api_origin: str,
                      issuer: str, base_path: Path, command: str,
                      theme_name: str) -> None:
    splash = LoadingSplash()
    splash.show()
    app.processEvents()
    window = CompanionWindow(origin, api_origin, base_path, issuer,
                             theme_name)
    keep.append(window)
    instance.command_received.connect(window.handle_command)
    window.handle_command(command)
    splash.close()
