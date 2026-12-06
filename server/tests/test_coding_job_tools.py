"""dispatch_coding_job / coding_job_status submission and mapping."""

import requests

from projects.uwuchat.server.tools import coding_job_tools as tools


def _github_env(monkeypatch) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", "token")
    monkeypatch.setenv("UWUCHAT_CODING_JOB_ALLOWED_REPOS", "o/r")
    pending: set[str] = set()
    monkeypatch.setattr(tools, "mark_pending_confirmation", lambda k: pending.add(k))
    monkeypatch.setattr(
        tools,
        "consume_pending_confirmation",
        lambda k: (k in pending and not pending.discard(k)),
    )


def test_dispatch_asks_confirmation_first(monkeypatch) -> None:
    """An unconfirmed call files nothing and asks to confirm."""
    _github_env(monkeypatch)
    monkeypatch.setattr(
        requests,
        "post",
        lambda *a, **k: (_ for _ in ()).throw(
            AssertionError("must not post unconfirmed")
        ),
    )
    result = tools.dispatch_coding_job("o/r", "Do things.")
    assert "Confirm dispatch" in result


def test_dispatch_files_labeled_issue(monkeypatch) -> None:
    """A confirmed call after prior ask posts the pickup label and returns the URL."""
    _github_env(monkeypatch)
    seen: dict = {}

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"html_url": "https://github.com/o/r/issues/7"}

    def post(url, **kwargs):
        seen.update(url=url, payload=kwargs["json"])
        return Response()

    monkeypatch.setattr(requests, "post", post)
    assert "Confirm dispatch" in tools.dispatch_coding_job("o/r", "Do things.")
    result = tools.dispatch_coding_job(
        "o/r", "Do things.", confirmed=True
    )
    assert "o/r/issues/7" in result
    assert seen["url"].endswith("/repos/o/r/issues")
    assert tools.PICKUP_LABEL in seen["payload"]["labels"]
    assert "## Executor\n\nloop" in seen["payload"]["body"]


def test_dispatch_honors_executor_override(monkeypatch) -> None:
    """An explicit executor reaches the issue body."""
    _github_env(monkeypatch)
    seen: dict = {}

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"html_url": "https://github.com/o/r/issues/8"}

    def post(url, **kwargs):
        seen.update(payload=kwargs["json"])
        return Response()

    monkeypatch.setattr(requests, "post", post)
    assert "Confirm dispatch" in tools.dispatch_coding_job(
        "o/r", "Do things.", executor="muse"
    )
    tools.dispatch_coding_job(
        "o/r", "Do things.", executor="muse", confirmed=True
    )
    assert "## Executor\n\nmuse" in seen["payload"]["body"]


def test_dispatch_needs_token(monkeypatch) -> None:
    """Without GITHUB_TOKEN the tool fails soft, not loud."""
    _github_env(monkeypatch)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    assert "Confirm dispatch" in tools.dispatch_coding_job("o/r", "Do.")
    result = tools.dispatch_coding_job("o/r", "Do.", confirmed=True)
    assert "GITHUB_TOKEN" in result


def test_status_maps_labels_to_states(monkeypatch) -> None:
    """Queued/running/done/failed derive from labels and state."""
    _github_env(monkeypatch)
    current: dict = {}

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return current

    monkeypatch.setattr(
        requests, "get", lambda *a, **k: Response()
    )

    def check(payload, expected) -> None:
        current.clear()
        current.update(payload)
        result = tools.coding_job_status("o/r#1")
        assert f"is {expected}." in result

    base = {"html_url": "u", "state": "open", "labels": []}
    check(base, "queued")
    check(
        {**base, "labels": [{"name": tools.RUNNING_LABEL}]},
        "running",
    )
    check({**base, "state": "closed"}, "done")
    check(
        {**base, "labels": [{"name": tools.FAILED_LABEL}]},
        "failed",
    )


def test_status_rejects_bad_job_id(monkeypatch) -> None:
    """Unparseable job ids get usage, not an API call."""
    _github_env(monkeypatch)
    result = tools.coding_job_status("not a job id")
    assert "owner/repo#num" in result
