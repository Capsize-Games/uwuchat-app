"""System-tray wiring for the native companion window."""

import unittest

from PySide6.QtWidgets import QApplication, QWidget

from uwuchat_companion.window_chrome import make_tray


class _WindowStub(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.shown = False
        self.quit_called = False

    def show_chat(self) -> None:
        self.shown = True

    def _tray_activated(self, reason) -> None:
        return None

    def _quit(self) -> None:
        self.quit_called = True


class TrayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_tray_offers_show_and_quit(self):
        window = _WindowStub()
        tray = make_tray(window)
        try:
            labels = [action.text() for action in tray.contextMenu().actions()
                      if action.text()]
            self.assertIn("Show UwUchat", labels)
            self.assertIn("Quit", labels)
        finally:
            tray.hide()
            tray.deleteLater()
            window.deleteLater()

    def test_show_action_returns_to_chat(self):
        window = _WindowStub()
        tray = make_tray(window)
        try:
            show = next(action for action in tray.contextMenu().actions()
                        if action.text() == "Show UwUchat")
            show.trigger()
            self.assertTrue(window.shown)
        finally:
            tray.hide()
            tray.deleteLater()
            window.deleteLater()


if __name__ == "__main__":
    unittest.main()
