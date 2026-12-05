"""Friendly start, part two: browser, log, entry, bundle.

The browser is opened only when there is a screen and a
browser failure never crashes the start; the ready lines
print once the node answers; what the window shows is
mirrored into the log file; the command line honors
``--no-browser`` and a second start exits politely; and
the bundle's start page and launcher say the right plain
words, including the one sentence for a wrong Python.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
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
    open_browser_safely,
    ready_lines,
    stopped_line,
)
from projects.uwuchat.local_node.node_log import install_log_tee
from projects.uwuchat.local_node.packaging_content import (
    LAUNCHER_TEXT,
    WRONG_PYTHON_SENTENCE,
    start_here_html,
)

_BANNED_WORDS = ("runtime", "backend", "endpoint")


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


def test_browser_skips_without_a_screen(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """No screen on Linux means no browser try, no crash."""
    calls: list[str] = []
    monkeypatch.setattr(
        friendly.webbrowser, "open", calls.append
    )
    opened = open_browser_safely(
        "http://127.0.0.1:8188/", environ={}, platform="linux"
    )
    assert opened is False
    assert calls == []


def test_browser_opens_with_a_screen(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """With a screen, the usual browser is asked to open."""
    calls: list[str] = []
    monkeypatch.setattr(
        friendly.webbrowser,
        "open",
        lambda url: calls.append(url) or True,
    )
    opened = open_browser_safely(
        "http://127.0.0.1:8188/",
        environ={"DISPLAY": ":0"},
        platform="linux",
    )
    assert opened is True
    assert calls == ["http://127.0.0.1:8188/"]


def test_browser_failure_never_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A browser error is a quiet False, never a crash."""

    def broken(url: str) -> bool:
        raise friendly.webbrowser.Error(url)

    monkeypatch.setattr(friendly.webbrowser, "open", broken)
    opened = open_browser_safely(
        "http://127.0.0.1:8188/",
        environ={"DISPLAY": ":0"},
        platform="linux",
    )
    assert opened is False


def test_announce_prints_ready_and_opens(
    tmp_path: Path,
    health_port: int,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Once health answers, ready prints; browser is asked."""
    calls: list[str] = []
    monkeypatch.setattr(
        friendly,
        "open_browser_safely",
        lambda url: calls.append(url) or True,
    )
    friendly.announce_when_ready(
        _config(tmp_path, health_port), open_browser=True
    )
    out = capsys.readouterr().out
    assert "UwUChat is ready:" in out
    assert calls == [f"http://127.0.0.1:{health_port}/"]


def test_log_tee_mirrors_and_restores(tmp_path: Path) -> None:
    """Printed lines land in logs/node.log; streams restore."""
    before = sys.stdout
    tee = install_log_tee(tmp_path)
    try:
        print("hello from the window")
    finally:
        tee.close()
    assert sys.stdout is before
    log = tmp_path / "logs" / "node.log"
    assert "hello from the window" in log.read_text("utf-8")


def test_no_browser_flag_parses() -> None:
    """--no-browser is off by default and on when given."""
    from projects.uwuchat.local_node.__main__ import build_parser

    parser = build_parser()
    assert parser.parse_args([]).no_browser is False
    assert parser.parse_args(["--no-browser"]).no_browser is True


def test_main_already_running_exits_zero(
    tmp_path: Path,
    health_port: int,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A second start against a live node exits 0, no boot."""
    from projects.uwuchat.local_node.__main__ import main

    code = main(
        [
            "--data-dir",
            str(tmp_path),
            "--port",
            str(health_port),
            "--no-browser",
        ]
    )
    assert code == 0
    assert "already running" in capsys.readouterr().out
    assert not (tmp_path / "airunner.db").exists()


def test_start_here_page_says_what_matters() -> None:
    """The start page covers run, address, data, stop, 3.13."""
    page = start_here_html()
    assert "uwuchat-node" in page
    assert "http://127.0.0.1:8188/" in page
    assert ".local/share/uwuchat/data" in page
    assert "Ctrl" in page
    assert "Python 3.13" in page or "3.13" in page


def test_user_words_avoid_banned_jargon(tmp_path: Path) -> None:
    """No banned jargon word appears in any user-facing text."""
    config = _config(tmp_path, 8188)
    texts = [
        *ready_lines(config),
        stopped_line(tmp_path),
        already_running_line(config),
        busy_line(config),
        start_here_html(),
        WRONG_PYTHON_SENTENCE,
    ]
    for text in texts:
        for word in _BANNED_WORDS:
            assert word not in text.lower(), (word, text)


def _fake_bundle(tmp_path: Path) -> Path:
    """Build a bundle whose Python claims to be 3.12."""
    bundle = tmp_path / "bundle"
    python = bundle / "venv" / "bin" / "python"
    python.parent.mkdir(parents=True)
    python.write_text("#!/bin/sh\necho 3.12\n", encoding="utf-8")
    python.chmod(0o755)
    launcher = bundle / "uwuchat-node"
    launcher.write_text(LAUNCHER_TEXT, encoding="utf-8")
    return launcher


def test_launcher_wrong_python_one_sentence(
    tmp_path: Path,
) -> None:
    """A wrong Python prints one plain sentence, no traceback."""
    if shutil.which("sh") is None:
        pytest.skip("no sh on this machine")
    launcher = _fake_bundle(tmp_path)
    result = subprocess.run(
        ["sh", str(launcher)],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 1
    assert result.stderr.strip() == WRONG_PYTHON_SENTENCE
    assert "Traceback" not in result.stderr
