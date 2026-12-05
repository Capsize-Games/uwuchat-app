"""Ensure API actions run on a worker thread and clear request secrets."""

import threading
import unittest
from unittest.mock import patch

from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QApplication

from uwuchat_companion.api_worker import ApiWorker


class ApiWorkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_operation_runs_off_gui_thread_and_drops_payload(self):
        caller = threading.get_ident()
        values = {"password": "synthetic-password"}
        worker = ApiWorker("login", values)
        succeeded = QSignalSpy(worker.succeeded)
        with patch("uwuchat_companion.api_worker.execute",
                   side_effect=lambda a, d, p, s, c: (
                       threading.get_ident())):
            worker.start()
            self.assertTrue(worker.wait(5000))
        self.app.processEvents()
        self.assertEqual(succeeded.count(), 1)
        self.assertNotEqual(succeeded.at(0)[1], caller)
        self.assertEqual(values, {})
        self.assertEqual(worker._values, {})

    def test_progress_callback_emits_status_updates(self):
        worker = ApiWorker("send_message", {"chatbot_id": 1})
        progress = QSignalSpy(worker.progress)

        def _run(action, data, on_progress, on_stream, cancel):
            on_progress("Thinking…")
            on_progress("")
            return {"reply": "hi"}

        with patch("uwuchat_companion.api_worker.execute",
                   side_effect=_run):
            worker.start()
            self.assertTrue(worker.wait(5000))
        self.app.processEvents()
        self.assertEqual(progress.count(), 2)
        self.assertEqual(progress.at(0)[0], "Thinking…")
        self.assertEqual(progress.at(1)[0], "")


if __name__ == "__main__":
    unittest.main()
