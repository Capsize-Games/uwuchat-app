"""Focused tests for own-worker supervision primitives."""

from __future__ import annotations

import os
import unittest
from pathlib import Path
from unittest import mock

from projects.uwuchat.server.plane_worker_commands import (
    kill_worker,
    pause_workers,
    resume_workers,
    workers_paused,
)


class FakeControl:
    """Stand-in for celery_app.control, recording calls."""

    def __init__(self) -> None:
        self.calls: list = []

    def cancel_consumer(self, queue: str) -> None:
        self.calls.append(("cancel_consumer", queue))

    def add_consumer(self, queue: str) -> None:
        self.calls.append(("add_consumer", queue))

    def revoke(self, job_id: str, *, terminate: bool) -> None:
        self.calls.append(("revoke", job_id, terminate))


class FailingControl(FakeControl):
    def revoke(self, job_id: str, *, terminate: bool) -> None:
        raise RuntimeError("broker down at 10.0.0.9")


class WorkerCommandTests(unittest.TestCase):
    def test_pause_resume_roundtrip(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            control = FakeControl()
            self.assertFalse(workers_paused(state))
            result = pause_workers(control, state)
            self.assertTrue(result["ok"])
            self.assertTrue(workers_paused(state))
            self.assertIn(
                ("cancel_consumer", "celery"), control.calls
            )
            sentinel = state / "workers-paused"
            self.assertEqual(
                oct(sentinel.stat().st_mode & 0o777), "0o600"
            )
            again = resume_workers(control, state)
            self.assertTrue(again["ok"])
            self.assertFalse(workers_paused(state))
            self.assertIn(
                ("add_consumer", "celery"), control.calls
            )
            self.assertTrue(resume_workers(
                control, state)["ok"])

    def test_kill_revokes_with_terminate(self) -> None:
        control = FakeControl()
        result = kill_worker(control, "job-123")
        self.assertTrue(result["ok"])
        self.assertIn(("revoke", "job-123", True), control.calls)
        self.assertFalse(kill_worker(control, "")["ok"])

    def test_failures_are_bounded_and_redacted(self) -> None:
        result = kill_worker(FailingControl(), "job-9")
        self.assertFalse(result["ok"])
        self.assertNotIn("10.0.0.9", result["detail"])
        self.assertLessEqual(len(result["detail"]), 240)

    def test_kill_uses_injected_revoke_seam(self) -> None:
        control = FakeControl()
        seen: list = []

        def revoke(job_id: str) -> bool:
            seen.append(job_id)
            return True

        result = kill_worker(control, "job-7", revoke=revoke)
        self.assertTrue(result["ok"])
        self.assertEqual(seen, ["job-7"])
        self.assertEqual(control.calls, [])

    def test_kill_injected_unknown_job_fails(self) -> None:
        result = kill_worker(
            FakeControl(), "gone", revoke=lambda job_id: False,
        )
        self.assertFalse(result["ok"])
        self.assertIn("unknown job", result["detail"])

    def test_kill_injected_failure_is_redacted(self) -> None:
        def revoke(job_id: str) -> bool:
            raise RuntimeError("db down at 10.0.0.9")

        result = kill_worker(FakeControl(), "job-8", revoke=revoke)
        self.assertFalse(result["ok"])
        self.assertNotIn("10.0.0.9", result["detail"])

    def test_kill_inprocess_default_skips_control(self) -> None:
        control = FakeControl()
        env = {"AIRUNNER_TASK_RUNNER": "inprocess"}
        target = "airunner_engine.tasks.dispatch.revoke_task"
        with mock.patch.dict(os.environ, env), mock.patch(
            target, return_value=True,
        ) as revoke_task:
            result = kill_worker(control, "job-11")
        self.assertTrue(result["ok"])
        revoke_task.assert_called_once_with("job-11")
        self.assertEqual(control.calls, [])

    def test_pause_failure_is_visible(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            blocker = Path(tmp) / "file"
            blocker.write_text("x")
            result = pause_workers(
                FakeControl(), blocker / "sub")
            self.assertFalse(result["ok"])


if __name__ == "__main__":
    unittest.main()
