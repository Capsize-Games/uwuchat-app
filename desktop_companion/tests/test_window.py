"""Native widget and OS window lifecycle checks."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtWidgets import QApplication, QLineEdit, QPlainTextEdit
from PySide6.QtWebEngineWidgets import QWebEngineView

from uwuchat_companion.window import CompanionWindow
from uwuchat_companion.window_lifecycle import should_hide_to_tray

# Software rendering for headless runs: the Vulkan GPU path SIGTRAPs
# shown WebEngine views where GBM is unavailable (exit 133 after OK).
# (Applied after imports; QtWebEngine reads flags at first use.)
_CHROMIUM_FLAGS = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "")
if "--disable-gpu" not in _CHROMIUM_FLAGS:
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = (
        _CHROMIUM_FLAGS + " --disable-gpu").strip()


class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)

    def test_window_uses_native_login_chat_and_avatar(self):
        with tempfile.TemporaryDirectory() as temporary:
            with patch("uwuchat_companion.window.configure"), \
                 patch.object(CompanionWindow, "_start"):
                window = CompanionWindow(
                    "http://127.0.0.1:5173", "http://127.0.0.1:8080",
                    Path(temporary),
                )
            self.assertIsInstance(window.login_view.password, QLineEdit)
            self.assertIsInstance(window.chat_view.transcript, QWebEngineView)
            self.assertFalse(window.windowIcon().isNull())
            self._close_without_tray(window)

    def test_close_hides_to_bubble_until_quit(self):
        self.assertTrue(should_hide_to_tray(True, False))
        self.assertFalse(should_hide_to_tray(False, False))
        self.assertFalse(should_hide_to_tray(True, True))

    def _close_without_tray(self, window):
        window.show()
        window._tray.hide()
        window._quit()
        self.assertFalse(window._bubble.isVisible())
        # Page before profile: plain window teardown deletes the
        # transcript profile first and a later Chromium task SIGTRAPs.
        window.chat_view.transcript.page().deleteLater()
        self.app.processEvents()
        self.app.processEvents()
        window.deleteLater()
        self.app.processEvents()


if __name__ == "__main__":
    unittest.main()
