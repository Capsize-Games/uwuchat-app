"""Serve one Local Node the friendly way.

``__main__`` resolves and prepares the config (already
running, or the next free address); this module owns the
serving itself: mirror the window into the log file, run
until stopped, treat Ctrl+C as a normal way to end, and
say where the chats are saved as the last line.
"""

from __future__ import annotations

from pathlib import Path

from projects.uwuchat.local_node.boot import LocalNode
from projects.uwuchat.local_node.config import LocalNodeConfig
from projects.uwuchat.local_node.friendly_start import (
    starting_line,
    stopped_line,
)
from projects.uwuchat.local_node.node_log import install_log_tee


def _serve_node(
    config: LocalNodeConfig, open_browser: bool
) -> None:
    """Serve until stopped; Ctrl+C is a normal way to end."""
    node = LocalNode(config)
    try:
        node.serve(open_browser=open_browser)
    except KeyboardInterrupt:
        pass
    finally:
        node.close()


def serve_friendly(
    config: LocalNodeConfig, open_browser: bool
) -> int:
    """Serve with the log file and the stopped line."""
    tee = install_log_tee(Path(config.data_dir))
    try:
        print(starting_line(), flush=True)
        _serve_node(config, open_browser)
        print(stopped_line(Path(config.data_dir)), flush=True)
    finally:
        tee.close()
    return 0


__all__ = ["serve_friendly"]
