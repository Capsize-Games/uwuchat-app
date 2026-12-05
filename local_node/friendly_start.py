"""Friendly start for the Local Node: plain words first.

This module owns what a person sees at start: the ready
line and where chats are saved, a browser opened once the
node answers, kind answers for already-running and busy
addresses, and the ``node.json`` note. Nothing runs on
import, and none of it touches hosted behavior.
"""

from __future__ import annotations

import json
import os
import socket
import sys
import time
import urllib.request
import webbrowser
from dataclasses import dataclass, replace
from pathlib import Path

from projects.uwuchat.local_node.config import LocalNodeConfig
from projects.uwuchat.local_node.node_log import (
    LOG_DIR_NAME,
    LOG_FILE_NAME,
)

NODE_JSON_NAME = "node.json"
_PORT_SCAN = 50


def display_url(config: LocalNodeConfig) -> str:
    """Return the address a person opens, with trailing slash."""
    return f"{config.origin}/"


def ready_lines(config: LocalNodeConfig) -> tuple[str, str]:
    """Return the two lines shown once UwUChat answers."""
    ready = (
        f"UwUChat is ready: {display_url(config)}  "
        "(keep this window open; Ctrl+C stops it)"
    )
    saved = f"Your chats are saved in {config.data_dir}"
    return ready, saved


def stopped_line(data_dir: Path) -> str:
    """Return the line shown when UwUChat has stopped."""
    return f"UwUChat has stopped. Your chats are saved in {data_dir}"


def already_running_line(config: LocalNodeConfig) -> str:
    """Return the line shown when UwUChat is already up."""
    return f"UwUChat is already running: {display_url(config)}"


def busy_line(config: LocalNodeConfig) -> str:
    """Return the line shown when the usual address is busy."""
    return (
        "That address is busy, so UwUChat will use "
        f"{display_url(config)} instead."
    )


def starting_line() -> str:
    """Return the line shown while UwUChat gets ready."""
    return "Starting UwUChat..."


def copy_hint_line(config: LocalNodeConfig) -> str:
    """Return the line for opening the address by hand."""
    return (
        "If nothing opened, copy this address into "
        f"your web browser: {display_url(config)}"
    )


def could_not_start_line(config: LocalNodeConfig) -> str:
    """Return the line shown when the start does not answer."""
    log = Path(config.data_dir) / LOG_DIR_NAME / LOG_FILE_NAME
    return f"UwUChat could not start. Details are in {log}"


def no_free_address_line(config: LocalNodeConfig) -> str:
    """Return the line shown when no nearby address is free."""
    return (
        "UwUChat could not start because every address near "
        f"{config.port} is busy, so close something using one "
        "of them and try again."
    )


def node_is_answering(origin: str, timeout: float = 1.5) -> bool:
    """Return whether our node answers well at *origin*."""
    try:
        with urllib.request.urlopen(
            f"{origin}/health", timeout=timeout
        ) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (OSError, ValueError):
        return False
    return (
        isinstance(payload, dict)
        and payload.get("status") == "healthy"
        and "version" in payload
    )


def _port_is_free(host: str, port: int) -> bool:
    """Return whether nothing is listening on host:port."""
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    try:
        with socket.socket(family, socket.SOCK_STREAM) as probe:
            probe.bind((host, port))
    except OSError:
        return False
    return True


@dataclass(frozen=True)
class PortChoice:
    """The address one start will use, or that one is taken."""

    port: int
    already_running: bool


def choose_port(config: LocalNodeConfig) -> PortChoice:
    """Pick the wanted port, the next free one, or already-up."""
    if node_is_answering(config.origin):
        return PortChoice(config.port, True)
    last = min(65535, config.port + _PORT_SCAN)
    for candidate in range(config.port, last + 1):
        if _port_is_free(config.host, candidate):
            return PortChoice(candidate, False)
    raise RuntimeError(
        f"Could not find a free address near {config.port}"
    )


def prepare_config(
    config: LocalNodeConfig, open_browser: bool = True
) -> LocalNodeConfig | None:
    """Return the config to serve, or ``None`` if already up."""
    choice = choose_port(config)
    if choice.already_running:
        print(already_running_line(config), flush=True)
        if open_browser:
            open_browser_safely(display_url(config))
        print(copy_hint_line(config), flush=True)
        return None
    if choice.port == config.port:
        return config
    chosen = replace(config, port=choice.port)
    print(busy_line(chosen), flush=True)
    return chosen


def write_node_json(config: LocalNodeConfig) -> Path:
    """Write ``node.json`` naming this process and its port."""
    data_dir = Path(config.data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    target = data_dir / NODE_JSON_NAME
    payload = {
        "port": config.port,
        "pid": os.getpid(),
        "url": display_url(config),
    }
    target.write_text(
        json.dumps(payload) + "\n", encoding="utf-8"
    )
    return target


def wait_for_health(
    origin: str, timeout_seconds: float = 120.0
) -> bool:
    """Wait until our node answers at *origin* (bounded)."""
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        if node_is_answering(origin, timeout=2.0):
            return True
        time.sleep(0.25)
    return node_is_answering(origin, timeout=2.0)


def _screen_is_missing(
    environ: dict[str, str], platform: str
) -> bool:
    """Return whether no screen or chosen browser exists."""
    if not platform.startswith("linux"):
        return False
    return not (
        environ.get("DISPLAY")
        or environ.get("WAYLAND_DISPLAY")
        or environ.get("BROWSER")
    )


def open_browser_safely(
    url: str,
    environ: dict[str, str] | None = None,
    platform: str | None = None,
) -> bool:
    """Open *url* in the usual browser; never raise."""
    env = dict(os.environ) if environ is None else environ
    plat = sys.platform if platform is None else platform
    if _screen_is_missing(env, plat):
        return False
    try:
        return bool(webbrowser.open(url))
    except (webbrowser.Error, OSError, ValueError):
        return False


def announce_when_ready(
    config: LocalNodeConfig, open_browser: bool
) -> None:
    """Print the ready lines; open the browser when asked."""
    if not wait_for_health(config.origin):
        print(could_not_start_line(config), flush=True)
        return
    for line in ready_lines(config):
        print(line, flush=True)
    if open_browser and not open_browser_safely(
        display_url(config)
    ):
        print(copy_hint_line(config), flush=True)


__all__ = [
    "NODE_JSON_NAME",
    "PortChoice",
    "already_running_line",
    "announce_when_ready",
    "busy_line",
    "choose_port",
    "copy_hint_line",
    "could_not_start_line",
    "display_url",
    "no_free_address_line",
    "node_is_answering",
    "open_browser_safely",
    "prepare_config",
    "ready_lines",
    "starting_line",
    "stopped_line",
    "wait_for_health",
    "write_node_json",
]
