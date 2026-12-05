"""Friendly Local Node start: the words and the address.

These pin what a person sees when they start UwUChat on
their own computer: the exact ready and stopped lines,
the next free address when the usual one is busy, a
polite answer when UwUChat is already running, the
``node.json`` note, and the health wait behind the ready
line. A tiny stub server speaks our health answer so no
full node boots here. Browser, log, entry point, and
bundle words live in ``test_local_node_start_here``.
"""

from __future__ import annotations

import json
import os
import socket
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from projects.uwuchat.local_node import friendly_start as friendly
from projects.uwuchat.local_node.config import LocalNodeConfig
from projects.uwuchat.local_node.friendly_start import (
    already_running_line,
    busy_line,
    choose_port,
    copy_hint_line,
    could_not_start_line,
    no_free_address_line,
    prepare_config,
    ready_lines,
    starting_line,
    stopped_line,
    wait_for_health,
    write_node_json,
)
from projects.uwuchat.local_node.node_log import line_for_screen


class _HealthHandler(BaseHTTPRequestHandler):
    """Answer our health payload, and nothing else."""

    def do_GET(self) -> None:
        """Serve the health body on /health; 404 elsewhere."""
        body = b'{"status": "healthy", "version": "test"}'
        code = 200 if self.path == "/health" else 404
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture()
def health_port() -> Iterator[int]:
    """Yield the port of a stub speaking our health answer."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), _HealthHandler)
    thread = threading.Thread(target=server.serve_forever)
    thread.daemon = True
    thread.start()
    yield server.server_address[1]
    server.shutdown()
    server.server_close()


def _config(tmp_path: Path, port: int) -> LocalNodeConfig:
    """Return one node config on *port* under *tmp_path*."""
    return LocalNodeConfig(data_dir=tmp_path, port=port)


def _free_port() -> int:
    """Return a port that was free a moment ago."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def _busy_socket() -> tuple[socket.socket, int]:
    """Hold one listening port; return the socket and port."""
    held = socket.socket()
    held.bind(("127.0.0.1", 0))
    held.listen(1)
    return held, int(held.getsockname()[1])


def test_ready_lines_are_exact_and_plain(tmp_path: Path) -> None:
    """The ready lines name the address and the data folder."""
    ready, saved = ready_lines(_config(tmp_path, 8188))
    assert ready == (
        "UwUChat is ready: http://127.0.0.1:8188/  "
        "(keep this window open; Ctrl+C stops it)"
    )
    assert saved == f"Your chats are saved in {tmp_path}"


def test_stopped_and_already_lines(tmp_path: Path) -> None:
    """Stopped and already-running lines name the facts."""
    assert stopped_line(tmp_path) == (
        f"UwUChat has stopped. Your chats are saved in {tmp_path}"
    )
    config = _config(tmp_path, 8188)
    assert already_running_line(config) == (
        "UwUChat is already running: http://127.0.0.1:8188/"
    )
    assert busy_line(config).endswith("8188/ instead.")


def test_choose_port_free_keeps_wanted(tmp_path: Path) -> None:
    """A free wanted port is kept as-is."""
    port = _free_port()
    choice = choose_port(_config(tmp_path, port))
    assert choice.port == port
    assert choice.already_running is False


def test_choose_port_busy_picks_next_free(tmp_path: Path) -> None:
    """A busy port moves to a later free one."""
    held, port = _busy_socket()
    try:
        choice = choose_port(_config(tmp_path, port))
    finally:
        held.close()
    assert choice.port > port
    assert choice.already_running is False


def test_choose_port_already_running(
    tmp_path: Path, health_port: int) -> None:
    """Our health answer on the port means already running."""
    choice = choose_port(_config(tmp_path, health_port))
    assert choice.port == health_port
    assert choice.already_running is True


def test_prepare_already_running_prints(
    tmp_path: Path, health_port: int,
    capsys: pytest.CaptureFixture[str]) -> None:
    """Preparing against a live node prints and serves not."""
    config = _config(tmp_path, health_port)
    assert prepare_config(config, open_browser=False) is None
    out = capsys.readouterr().out
    assert "UwUChat is already running:" in out
    assert f":{health_port}/" in out
    assert "copy this address" in out


def test_prepare_busy_prints_new_address(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Preparing against a busy port prints the new address."""
    held, port = _busy_socket()
    try:
        chosen = prepare_config(_config(tmp_path, port))
    finally:
        held.close()
    assert chosen is not None and chosen.port > port
    out = capsys.readouterr().out
    assert f"http://127.0.0.1:{chosen.port}/" in out


def test_write_node_json_names_port_and_pid(tmp_path: Path) -> None:
    """node.json records this process and the chosen port."""
    target = write_node_json(_config(tmp_path, 8199))
    payload = json.loads(target.read_text(encoding="utf-8"))
    assert target == tmp_path / "node.json"
    assert payload["port"] == 8199
    assert payload["pid"] == os.getpid()
    assert payload["url"] == "http://127.0.0.1:8199/"


def test_wait_for_health_true_and_false(health_port: int) -> None:
    """The health wait answers for live and closed ports."""
    live = f"http://127.0.0.1:{health_port}"
    assert wait_for_health(live, timeout_seconds=5.0) is True
    closed = f"http://127.0.0.1:{_free_port()}"
    assert wait_for_health(closed, timeout_seconds=0.01) is False


def test_new_plain_lines(tmp_path: Path) -> None:
    """Starting, hint, failure lines plain; all screen."""
    config = _config(tmp_path, 8188)
    assert starting_line() == "Starting UwUChat..."
    assert "copy this address" in copy_hint_line(config)
    failed = could_not_start_line(config)
    assert "could not start" in failed
    assert failed.endswith("logs/node.log")
    busy = no_free_address_line(config)
    assert busy.count(".") == 1 and "8188" in busy
    lines = [*ready_lines(config), starting_line(),
             copy_hint_line(config), failed, stopped_line(tmp_path)]
    assert all(line_for_screen(line) for line in lines)
    assert not line_for_screen("INFO:     Uvicorn running")


def test_prepare_already_tries_browser(
    tmp_path: Path, health_port: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Already running still asks the browser to open."""
    calls: list[str] = []
    monkeypatch.setattr(
        friendly, "open_browser_safely",
        lambda url: calls.append(url) or True,
    )
    assert prepare_config(_config(tmp_path, health_port)) is None
    assert calls == [f"http://127.0.0.1:{health_port}/"]


def test_announce_timeout_names_the_log(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str]) -> None:
    """No health answer points at the log, not silence."""
    monkeypatch.setattr(friendly, "wait_for_health",
                        lambda origin: False)
    config = _config(tmp_path, 8188)
    friendly.announce_when_ready(config, open_browser=False)
    out = capsys.readouterr().out
    assert "could not start" in out and "logs/node.log" in out


def test_announce_browser_miss_prints_hint(
    tmp_path: Path, health_port: int, monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A browser that did not open leaves the copy hint."""
    monkeypatch.setattr(friendly, "open_browser_safely",
                        lambda url: False)
    config = _config(tmp_path, health_port)
    friendly.announce_when_ready(config, open_browser=True)
    assert "copy this address" in capsys.readouterr().out


def test_main_no_free_address_one_sentence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str]) -> None:
    """No free address: exit 1, one sentence, no traceback."""
    def full(config: LocalNodeConfig) -> object:
        raise RuntimeError("full")
    monkeypatch.setattr(friendly, "choose_port", full)
    from projects.uwuchat.local_node.__main__ import main
    args = ["--data-dir", str(tmp_path), "--port", "8188",
            "--no-browser"]
    assert main(args) == 1
    out = capsys.readouterr().out.strip()
    assert out.count(".") == 1 and "Traceback" not in out
