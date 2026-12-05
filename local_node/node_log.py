"""The Local Node's plain log file.

Everything is appended to ``logs/node.log`` inside the data
folder, so a person (or someone helping them) can look back
at what happened. The start window itself stays plain: only
the friendly lines reach the screen, so the ready line is
never scrolled away by the rest. It is a simple append with
no rotation: one file, oldest first.
"""

from __future__ import annotations

import io
import sys
import threading
from pathlib import Path
from typing import TextIO

LOG_DIR_NAME = "logs"
LOG_FILE_NAME = "node.log"

SCREEN_PREFIXES = (
    "UwUChat",
    "Your chats",
    "That address",
    "Starting UwUChat",
    "If nothing opened, copy this address",
)


def line_for_screen(line: str) -> bool:
    """Return whether *line* belongs in the start window."""
    return line.startswith(SCREEN_PREFIXES)


class _TeeStream(io.TextIOBase):
    """One stream mirrored, as written, into a log file."""

    def __init__(
        self, stream: TextIO, log_path: Path, lock: threading.Lock
    ) -> None:
        """Wrap *stream* so writes also append to *log_path*."""
        self._stream = stream
        self._log_path = log_path
        self._lock = lock
        self._pending = ""

    def write(self, text: str) -> int:
        """File *text* in full; screen its friendly lines."""
        with self._lock:
            with open(
                self._log_path, "a", encoding="utf-8"
            ) as log:
                log.write(text)
            self._show(self._take_lines(text))
        return len(text)

    def _take_lines(self, text: str) -> list[str]:
        """Hold the partial tail; return whole lines seen."""
        parts = (self._pending + text).split("\n")
        self._pending = parts.pop()
        return parts

    def _show(self, lines: list[str]) -> None:
        """Write each friendly line in *lines* to the screen."""
        for line in lines:
            if line_for_screen(line):
                self._stream.write(line + "\n")

    def flush(self) -> None:
        """Show a waiting friendly part-line, then flush."""
        with self._lock:
            if self._pending and line_for_screen(self._pending):
                self._stream.write(self._pending)
            self._pending = ""
        self._stream.flush()

    def isatty(self) -> bool:
        """Report whether the wrapped stream is a terminal."""
        probe = getattr(self._stream, "isatty", None)
        return bool(probe()) if probe is not None else False

    def writable(self) -> bool:
        """Report that this stream accepts writes."""
        return True


class LogTee:
    """Screen output mirrored into ``<data>/logs/node.log``."""

    def __init__(self, data_dir: Path) -> None:
        """Make the log file ready and mirror both streams."""
        log_dir = Path(data_dir) / LOG_DIR_NAME
        log_dir.mkdir(parents=True, exist_ok=True)
        self.path = log_dir / LOG_FILE_NAME
        with open(self.path, "a", encoding="utf-8"):
            pass
        lock = threading.Lock()
        self._old_out = sys.stdout
        self._old_err = sys.stderr
        self._closed = False
        sys.stdout = _TeeStream(self._old_out, self.path, lock)
        sys.stderr = _TeeStream(self._old_err, self.path, lock)

    def close(self) -> None:
        """Stop mirroring and restore the usual streams (once)."""
        if self._closed:
            return
        self._closed = True
        sys.stdout.flush()
        sys.stderr.flush()
        sys.stdout = self._old_out
        sys.stderr = self._old_err


def install_log_tee(data_dir: Path) -> LogTee:
    """Start mirroring screen output into the data folder."""
    return LogTee(Path(data_dir))


__all__ = [
    "LOG_DIR_NAME",
    "LOG_FILE_NAME",
    "SCREEN_PREFIXES",
    "LogTee",
    "install_log_tee",
    "line_for_screen",
]
