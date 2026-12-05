"""Single-request loopback callback for native OIDC authorization."""

from __future__ import annotations

import hmac
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit


class OAuthCallbackHandler(BaseHTTPRequestHandler):
    """Capture one callback after checking its path and unguessable state."""

    def do_GET(self) -> None:
        server = self.server
        parsed = urlsplit(self.path)
        fields = parse_qs(parsed.query, keep_blank_values=True)
        values = fields.get("state", [""])
        code = fields.get("code", [""])[0]
        server.error = fields.get("error", [""])[0] or None
        if parsed.path != "/callback" or not values:
            server.error = "invalid_callback"
        elif not hmac.compare_digest(values[0], server.expected_state):
            server.error = "state_mismatch"
        elif not code or server.error:
            server.error = server.error or "missing_code"
        else:
            server.code = code
        if parsed.path == "/callback" and values and hmac.compare_digest(
            values[0], server.expected_state
        ):
            server.callback_received = True
        self._respond()

    def _respond(self) -> None:
        valid = self.server.code is not None
        message = "You can close this tab and return to UwUchat." if valid else "Sign-in was not completed. Return to UwUchat."
        body = message.encode("utf-8")
        self.send_response(200 if valid else 400)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args) -> None:
        return


def start_callback_server(expected_state: str) -> HTTPServer:
    """Bind the callback before opening the system browser."""
    server = HTTPServer(("127.0.0.1", 18763), OAuthCallbackHandler)
    server.expected_state = expected_state
    server.code = None
    server.error = None
    server.callback_received = False
    server.timeout = 1
    return server


def receive_authorization_code(server: HTTPServer) -> tuple[str | None, str | None]:
    """Wait for the one correctly state-checked callback, up to three minutes."""
    deadline = time.monotonic() + 180
    try:
        while not server.callback_received and time.monotonic() < deadline:
            server.handle_request()
        return server.code, server.error
    finally:
        server.server_close()


__all__ = ["OAuthCallbackHandler", "receive_authorization_code", "start_callback_server"]
