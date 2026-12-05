"""Exercise command delivery and exclusivity over a real local socket."""

import tempfile
import unittest
from pathlib import Path

from PySide6.QtWidgets import QApplication

from uwuchat_companion.instance import CompanionInstance


class InstanceTests(unittest.TestCase):
    def test_secondary_delivers_toggle_to_existing_owner(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as temporary:
            owner = CompanionInstance(Path(temporary))
            received = []
            owner.command_received.connect(received.append)
            self.assertTrue(owner.start_or_send("background"))
            secondary = CompanionInstance(Path(temporary))
            self.assertFalse(secondary.start_or_send("toggle"))
            for _ in range(10):
                app.processEvents()
            self.assertEqual(received, ["toggle"])
            owner._server.close()
            owner._lock.unlock()
