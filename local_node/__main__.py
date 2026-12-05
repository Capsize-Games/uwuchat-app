"""``python -m projects.uwuchat.local_node`` entry point.

With no subcommand (or ``serve``) this runs the node, exactly
as before. The operator subcommands the node owner invokes
explicitly are ``grant-admin``, ``backup``, and ``restore``;
each takes ``--data-dir`` with the same resolution as serve.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from projects.uwuchat.local_node.config import (
    DEFAULT_PORT,
    LOOPBACK_HOST,
    LocalNodeConfig,
    resolve_config,
    resolve_data_dir,
)
from projects.uwuchat.local_node.friendly_start import (
    no_free_address_line,
    prepare_config,
)
from projects.uwuchat.local_node.operator_errors import (
    LocalNodeOperatorError,
)
from projects.uwuchat.local_node.serve_run import serve_friendly

OPERATOR_COMMANDS = ("grant-admin", "backup", "restore")


def build_parser() -> argparse.ArgumentParser:
    """Return the Local Node command-line parser."""
    parser = argparse.ArgumentParser(
        prog="uwuchat-local-node",
        description=(
            "Run the UwUChat Local Node: single-tenant, "
            "SQLite-backed, offline-first, loopback only."
        ),
        epilog=(
            "Operator subcommands: grant-admin, backup, "
            "restore (each accepts --help)."
        ),
    )
    _add_location_args(parser)
    _add_bind_args(parser)
    _add_browser_arg(parser)
    return parser


def _add_data_dir_arg(parser: argparse.ArgumentParser) -> None:
    """Add the shared data-dir argument."""
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=None,
        help="Data directory (default: per-user application data)",
    )


def _add_location_args(parser: argparse.ArgumentParser) -> None:
    """Add the data-dir and static-dir arguments."""
    _add_data_dir_arg(parser)
    parser.add_argument(
        "--static-dir",
        type=Path,
        default=None,
        help="Built client directory to serve at /",
    )


def _add_bind_args(parser: argparse.ArgumentParser) -> None:
    """Add the loopback host and port arguments."""
    parser.add_argument(
        "--host",
        default=LOOPBACK_HOST,
        help=f"Loopback host to bind (default: {LOOPBACK_HOST})",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help=f"Port to listen on (default: {DEFAULT_PORT})",
    )


def _add_browser_arg(parser: argparse.ArgumentParser) -> None:
    """Add the do-not-open-the-browser argument."""
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Do not open the web browser when ready",
    )


def _resolved_config(
    parser: argparse.ArgumentParser,
    args: argparse.Namespace,
) -> LocalNodeConfig:
    """Resolve the serve config, or end with a usage error."""
    try:
        return resolve_config(
            data_dir=args.data_dir,
            host=args.host,
            port=args.port,
            static_dir=args.static_dir,
        )
    except ValueError as exc:
        parser.error(str(exc))
        raise


def _run_serve(argv: Sequence[str]) -> int:
    """Resolve config and serve the Local Node until stopped."""
    parser = build_parser()
    args = parser.parse_args(argv)
    config = _resolved_config(parser, args)
    try:
        chosen = prepare_config(config, not args.no_browser)
    except RuntimeError:
        print(no_free_address_line(config), flush=True)
        return 1
    if chosen is None:
        return 0
    return serve_friendly(chosen, not args.no_browser)


def _operator_parser(command: str) -> argparse.ArgumentParser:
    """Return the parser for one operator subcommand."""
    parser = argparse.ArgumentParser(
        prog=f"uwuchat-local-node {command}"
    )
    _add_data_dir_arg(parser)
    if command == "grant-admin":
        parser.add_argument("--email", required=True)
    elif command == "backup":
        parser.add_argument("--out", type=Path, required=True)
    else:
        parser.add_argument(
            "--from", dest="archive", type=Path, required=True
        )
        parser.add_argument("--force", action="store_true")
    return parser


def _operator_config(data_dir: Path | None) -> LocalNodeConfig:
    """Resolve the data-dir config an operator command owns."""
    return LocalNodeConfig(
        data_dir=resolve_data_dir(
            data_dir, os.environ, Path.home(), sys.platform
        )
    )


def _do_grant_admin(
    config: LocalNodeConfig, args: argparse.Namespace
) -> None:
    """Grant superuser and print exactly what changed."""
    from projects.uwuchat.local_node.grant_admin import grant_admin

    account_id, stored, changed = grant_admin(config, args.email)
    if changed:
        print(
            f"grant-admin: account {account_id} ({stored}): "
            "is_superuser False -> True"
        )
    else:
        print(
            f"grant-admin: account {account_id} ({stored}): "
            "already is_superuser; no change"
        )


def _do_backup(
    config: LocalNodeConfig, args: argparse.Namespace
) -> None:
    """Create a backup archive and print what it holds."""
    from projects.uwuchat.local_node.backup import create_backup

    manifest = create_backup(config, args.out)
    print(f"backup: wrote {args.out} (mode 0600)")
    print(
        f"backup: database snapshot with "
        f"{manifest['table_count']} tables"
    )
    if manifest["jwt_secret"] is not None:
        print(
            "backup: jwt-secret included; this archive "
            "contains credentials, store it like a password"
        )
    else:
        print("backup: no jwt-secret file found; none archived")


def _do_restore(
    config: LocalNodeConfig, args: argparse.Namespace
) -> None:
    """Restore a backup archive and print what was installed."""
    from projects.uwuchat.local_node.restore import restore_backup

    manifest = restore_backup(config, args.archive, args.force)
    print(
        f"restore: restored {config.db_path} "
        f"from {args.archive}"
    )
    print(
        f"restore: backup created at {manifest['created_at']}, "
        f"{manifest['table_count']} tables"
    )
    if manifest.get("jwt_secret") is not None:
        print(f"restore: jwt-secret restored to {config.jwt_secret_path}")


def _run_operator(command: str, argv: Sequence[str]) -> int:
    """Run one operator subcommand; return its exit code."""
    args = _operator_parser(command).parse_args(argv)
    config = _operator_config(args.data_dir)
    actions = {
        "grant-admin": _do_grant_admin,
        "backup": _do_backup,
        "restore": _do_restore,
    }
    try:
        actions[command](config, args)
    except LocalNodeOperatorError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Serve the node, or run one operator subcommand."""
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] in OPERATOR_COMMANDS:
        return _run_operator(args[0], args[1:])
    if args and args[0] == "serve":
        args = args[1:]
    return _run_serve(args)


if __name__ == "__main__":
    raise SystemExit(main())
