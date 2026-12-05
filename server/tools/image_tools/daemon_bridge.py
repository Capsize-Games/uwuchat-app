"""Expose only AIRunner Desktop's loopback art API to the UwUchat stack.

The desktop daemon binds its API to localhost and authenticates local
clients with a per-user token. This bridge listens only on Docker's host
gateway address, requires the separate UwUchat API key, and forwards only
image-generation job routes while adding the daemon's loopback token.
"""

from __future__ import annotations

import hmac
import http.client
import json
import logging
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
LOGGER = logging.getLogger("uwuchat_airunner_bridge")
BRIDGE_HOST = os.environ.get("AIRUNNER_BRIDGE_HOST", "192.168.48.1")
BRIDGE_PORT = int(os.environ.get("AIRUNNER_BRIDGE_PORT", "8081"))
UPSTREAM_HOST = os.environ.get("AIRUNNER_UPSTREAM_HOST", "127.0.0.1")
UPSTREAM_PORT = int(os.environ.get("AIRUNNER_UPSTREAM_PORT", "8188"))
API_KEY = os.environ.get("AIRUNNER_BRIDGE_API_KEY", "").strip()
TOKEN_FILE = Path(os.environ.get(
    "AIRUNNER_LOOPBACK_TOKEN_FILE",
    "/run/secrets/airunner_loopback_token",
))
MAX_REQUEST_BYTES = 1_000_000
_JOB_ID = re.compile(r"^[A-Za-z0-9_.-]{1,160}$")


def _allowed_route(method: str, path: str) -> bool:
    """Allow only generation, status, result, and cancellation requests."""
    parts = [part for part in path.split("/") if part]
    if parts[:3] != ["api", "v1", "art"]:
        return False
    tail = parts[3:]
    if method == "POST":
        return tail == ["generate"]
    if method == "GET":
        if tail == ["models"]:
            return True
        if len(tail) == 2 and tail[0] in {"status", "result"}:
            return bool(_JOB_ID.fullmatch(tail[1]))
        if (
            len(tail) == 3
            and tail[0] == "result"
            and _JOB_ID.fullmatch(tail[1])
            and tail[2].isdigit()
        ):
            return True
        return False
    if method == "DELETE":
        return len(tail) == 2 and tail[0] == "cancel" and bool(
            _JOB_ID.fullmatch(tail[1])
        )
    return False


class BridgeHandler(BaseHTTPRequestHandler):
    """Authenticated and route-limited HTTP forwarder."""

    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: object) -> None:
        # Keep prompts, query strings, and credentials out of bridge logs.
        LOGGER.info("client=%s request=%s", self.client_address[0], args[0])

    def do_GET(self) -> None:
        if self.path == "/health":
            self._send_json(200, {"status": "ready"})
            return
        self._forward()

    def do_POST(self) -> None:
        self._forward()

    def do_DELETE(self) -> None:
        self._forward()

    def _forward(self) -> None:
        if not API_KEY:
            self._send_json(503, {"error": "Image bridge is not configured"})
            return
        provided = (self.headers.get("X-API-Key") or "").strip()
        if not provided or not hmac.compare_digest(provided, API_KEY):
            self._send_json(401, {"error": "Image bridge authentication failed"})
            return

        split = urlsplit(self.path)
        if not _allowed_route(self.command, split.path):
            self._send_json(404, {"error": "Unsupported image route"})
            return

        try:
            token = TOKEN_FILE.read_text(encoding="utf-8").strip()
        except OSError:
            LOGGER.exception("Unable to read AIRunner Desktop loopback token")
            self._send_json(503, {"error": "Desktop daemon credentials unavailable"})
            return
        if not token:
            self._send_json(503, {"error": "Desktop daemon credentials unavailable"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send_json(400, {"error": "Invalid content length"})
            return
        if length < 0 or length > MAX_REQUEST_BYTES:
            self._send_json(413, {"error": "Image request is too large"})
            return
        body = self.rfile.read(length) if length else None

        connection = http.client.HTTPConnection(
            UPSTREAM_HOST, UPSTREAM_PORT, timeout=180
        )
        try:
            headers = {
                "X-Airunner-Token": token,
                "Connection": "close",
            }
            content_type = self.headers.get("Content-Type")
            if content_type:
                headers["Content-Type"] = content_type
            accept = self.headers.get("Accept")
            if accept:
                headers["Accept"] = accept
            connection.request(
                self.command,
                self.path,
                body=body,
                headers=headers,
            )
            response = connection.getresponse()
            response_body = response.read()
            self.send_response(response.status)
            for name in ("Content-Type", "Cache-Control"):
                value = response.getheader(name)
                if value:
                    self.send_header(name, value)
            self.send_header("Content-Length", str(len(response_body)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(response_body)
        except (OSError, http.client.HTTPException) as exc:
            LOGGER.warning("Desktop daemon request failed: %s", type(exc).__name__)
            self._send_json(502, {"error": "Desktop daemon is unavailable"})
        finally:
            connection.close()

    def _send_json(self, status: int, payload: dict[str, str]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)


def main() -> None:
    """Start the bridge on its configured private host interface."""
    if not API_KEY:
        raise SystemExit("AIRUNNER_BRIDGE_API_KEY must be configured")
    if not TOKEN_FILE.is_file():
        raise SystemExit("AIRUNNER_LOOPBACK_TOKEN_FILE is unavailable")
    server = ThreadingHTTPServer((BRIDGE_HOST, BRIDGE_PORT), BridgeHandler)
    LOGGER.info(
        "AIRunner image bridge listening on %s:%s",
        BRIDGE_HOST,
        BRIDGE_PORT,
    )
    server.serve_forever()


if __name__ == "__main__":
    main()
