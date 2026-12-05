"""Headless bundle self-test: render the local transcript and exit."""

from __future__ import annotations

import os
import sys

_MARKER = "selftest-render-marker-7f3a"
_LOAD_TIMEOUT_MS = 45000
_RENDER_TIMEOUT_MS = 30000


class SelfTestError(Exception):
    """A self-test stage did not produce its expected result."""


def run_self_test() -> int:
    """Render the packaged transcript headlessly; return a process exit."""
    _prepare_headless_env()
    from PySide6.QtWidgets import QApplication

    from .clipboard_bridge import ClipboardBridge
    from .composer_bridge import ComposerBridge
    from .transcript_view import TranscriptView

    app = QApplication.instance() or QApplication([])
    # Bridges stay referenced here: the channel does not own them, and
    # garbage-collecting them while JS is attached segfaults.
    clipboard = ClipboardBridge()
    composer = ComposerBridge()
    # Never shown: showing pulls in the GPU/compositor path and
    # crashes headless WebEngine runs. Rendering still completes.
    view = TranscriptView(clipboard, composer)
    try:
        _run_stages(view, app)
    except SelfTestError as error:
        print(f"selftest: FAIL: {error}")
        return 1
    finally:
        _destroy(view, app)
    print("SELFTEST PASS")
    return 0


def _run_stages(view, app) -> None:
    """Load, render the fixture, and prove remote loads stay blocked."""
    _wait_for_load(view)
    print("selftest: transcript document loaded: PASS")
    _render_fixture(view)
    print("selftest: fixture marker rendered: PASS")
    _check_remote_blocked(view, app)
    print("selftest: remote navigation blocked: PASS")


def _destroy(view, app) -> None:
    """Delete the page before the profile so exit stays clean."""
    view.page().deleteLater()
    app.processEvents()
    app.processEvents()
    view.deleteLater()
    app.processEvents()
    app.processEvents()


def _prepare_headless_env() -> None:
    """Select software rendering before Qt reads its environment.

    Prefers a real or Xvfb display; offscreen is a last resort because
    QtWebEngine software GL is unreliable without an X connection.
    """
    if (
        sys.platform != "win32"
        and "DISPLAY" not in os.environ
        and "WAYLAND_DISPLAY" not in os.environ
    ):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")
    flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "")
    wanted = ("--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage")
    missing = [flag for flag in wanted if flag not in flags]
    if missing:
        os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = (
            f"{flags} {' '.join(missing)}".strip()
        )


def _wait_for_load(view) -> None:
    """Wait until the local transcript document reports a load result."""
    from PySide6.QtCore import QEventLoop, QTimer

    loop = QEventLoop()
    outcome: list[bool] = []

    def _done(ok: bool) -> None:
        outcome.append(bool(ok))
        if ok:
            loop.quit()

    view.loadFinished.connect(_done)
    QTimer.singleShot(_LOAD_TIMEOUT_MS, loop.quit)
    view.reload()
    loop.exec()
    if not outcome:
        raise SelfTestError("transcript did not finish loading")
    if not any(outcome):
        raise SelfTestError("transcript reported a failed load")


def _render_fixture(view) -> None:
    """Push one fixture thread and wait for its marker to render."""
    import time

    from PySide6.QtWidgets import QApplication

    view.set_messages(
        [
            {"role": "user", "content": f"say {_MARKER}", "created_at": ""},
            {"role": "assistant", "content": f"**{_MARKER}** ok",
             "created_at": ""},
        ],
        "UwU",
    )
    deadline = time.monotonic() + _RENDER_TIMEOUT_MS / 1000
    while time.monotonic() < deadline:
        if _MARKER in _page_text(view.page()):
            return
        QApplication.processEvents()
        time.sleep(0.25)
    raise SelfTestError("fixture marker never rendered")


def _page_text(page) -> str:
    """Return the rendered body text through one synchronous evaluation."""
    from PySide6.QtCore import QEventLoop, QTimer

    loop = QEventLoop()
    outcome: list[object] = []
    page.runJavaScript(
        "document.body ? document.body.innerText : ''",
        lambda value: (outcome.append(value), loop.quit()),
    )
    QTimer.singleShot(5000, loop.quit)
    loop.exec()
    return str(outcome[0]) if outcome else ""


def _check_remote_blocked(view, app) -> None:
    """Prove a remote navigation attempt leaves the file URL in place."""
    import time

    from PySide6.QtCore import QUrl

    before = view.url().toString()
    view.page().setUrl(QUrl("https://example.invalid/"))
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.1)
    if view.url().scheme() != "file":
        raise SelfTestError("remote navigation was not blocked")
    if view.url().toString() != before:
        raise SelfTestError("transcript URL changed after blocked load")


__all__ = ["SelfTestError", "run_self_test"]
