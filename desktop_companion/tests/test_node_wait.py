"""Checks for the window shown while UwUChat is closed."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PySide6.QtWidgets import QApplication
from uwuchat_companion import app, local_node, node_wait
from uwuchat_companion.node_wait import NodeWaitWindow

_ORIGIN = "http://127.0.0.1:1"
_LAUNCHER = Path("/apps/uwuchat-node")


class NodeWaitWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def _window(self, launcher, origin=_ORIGIN):
        with patch.object(node_wait, "node_is_up", return_value=False):
            window = NodeWaitWindow(origin, launcher)
        self.addCleanup(window.deleteLater)
        return window

    def test_with_launcher_offers_open_button(self):
        window = self._window(_LAUNCHER)
        self.assertEqual(
            window.heading.text(), "UwUChat is not open yet")
        self.assertIsNotNone(window.open_button)
        if window.open_button is not None:
            self.assertEqual(
                window.open_button.text(), "Open UwUChat")
        self.assertNotIn("Local Node", window.body.text())

    def test_without_launcher_tells_what_to_open(self):
        window = self._window(None)
        self.assertIsNone(window.open_button)
        self.assertIn("UwUChat Local Node", window.body.text())
        self.assertIn("same folder", window.body.text())

    def test_open_button_opens_uwuchat_and_waits(self):
        window = self._window(_LAUNCHER)
        with patch.object(node_wait, "launch_node") as launch:
            self.assertIsNotNone(window.open_button)
            if window.open_button is not None:
                window.open_button.click()
                self.assertFalse(window.open_button.isEnabled())
        launch.assert_called_once_with(_LAUNCHER)
        self.assertIn("Opening UwUChat", window.status.text())

    def test_ready_fires_once_uwuchat_answers(self):
        window = self._window(_LAUNCHER)
        seen: list[str] = []
        window.ready.connect(seen.append)
        window.cancelled.connect(lambda: seen.append("cancelled"))
        with patch.object(node_wait, "node_is_up", return_value=True):
            window._check()
        self.assertEqual(seen, [_ORIGIN])
        self.assertTrue(window.isHidden())

    def test_port_file_appearing_mid_wait_is_found(self):
        with TemporaryDirectory() as folder:
            data = Path(folder)
            env = {"UWUCHAT_LOCAL_NODE_DATA_DIR": folder}
            first = local_node.default_origin(env)
            self.assertEqual(first, "http://127.0.0.1:8188")
            window = self._window(_LAUNCHER, first)
            seen: list[str] = []
            window.ready.connect(seen.append)
            up_at = "http://127.0.0.1:9999"

            def up(origin, timeout=0.5):
                return origin == up_at

            def fresh():
                return local_node.default_origin(env)
            with patch.object(node_wait, "default_origin", fresh), \
                    patch.object(node_wait, "node_is_up", up):
                window._check()
                self.assertEqual(seen, [])
                (data / "node.json").write_text(
                    json.dumps({"port": 9999}))
                window._check()
            self.assertEqual(seen, [up_at])
            self.assertEqual(window._origin, up_at)

    def test_closing_early_says_cancelled(self):
        window = self._window(None)
        seen: list[str] = []
        window.cancelled.connect(lambda: seen.append("cancelled"))
        window.show()
        window.close()
        self.assertEqual(seen, ["cancelled"])


class WaitGateTests(unittest.TestCase):
    def test_only_a_closed_local_uwuchat_waits(self):
        with patch.object(app, "node_is_up",
                          return_value=False) as probe:
            self.assertTrue(app._needs_wait("http://127.0.0.1:8188"))
            self.assertFalse(app._needs_wait("https://chat.example"))
        probe.assert_called_once_with("http://127.0.0.1:8188")

    def test_open_local_uwuchat_does_not_wait(self):
        with patch.object(app, "node_is_up", return_value=True):
            self.assertFalse(app._needs_wait("http://127.0.0.1:8188"))

    def test_found_port_moves_matching_addresses_only(self):
        old = "http://127.0.0.1:8188"
        new = "http://127.0.0.1:9999"
        self.assertEqual(
            app._follow_found(old, old, old, new),
            (new, new, new))
        front = "http://127.0.0.1:5173"
        issuer = "https://issuer.example"
        self.assertEqual(
            app._follow_found(front, old, issuer, new),
            (front, new, issuer))
        self.assertEqual(
            app._follow_found(old, old, old, ""), (old, old, old))


if __name__ == "__main__":
    unittest.main()
