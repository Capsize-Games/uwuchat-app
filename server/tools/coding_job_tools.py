"""dispatch_coding_job / coding_job_status — submit headlesscode jobs.

Thin submission transport only: dispatch files a GitHub issue on the
target repo with the ``headlesscode-job`` pickup label; a headlesscode
label watcher (separate repo) claims it, runs the job on a node or
workstation runner, and maintains ``headlesscode:*`` status labels.
All orchestration lives in headlesscode.

Contract (consumer: Capsize-Games/headlesscode#67):
- Pickup label: ``headlesscode-job`` (filed by this tool).
- Status labels (watcher-maintained): ``headlesscode:running``,
  ``headlesscode:done``, ``headlesscode:failed``.
- Issue body sections: Task / Executor / Submitted-by.
- Executor ``muse`` (``muse exec``) or ``loop`` (built-in Zoo loop):
  the per-request value wins, else HEADLESSCODE_DEFAULT_EXECUTOR,
  else ``loop``.
"""

from __future__ import annotations

import os
import re
from typing import Annotated, Any

import requests

from airunner_engine.llm.core.tool_registry import ToolCategory, tool
from airunner_engine.settings import AIRUNNER_LOG_LEVEL
from airunner_engine.utils.application import get_logger

logger = get_logger(__name__, AIRUNNER_LOG_LEVEL)

PICKUP_LABEL = "headlesscode-job"
RUNNING_LABEL = "headlesscode:running"
DONE_LABEL = "headlesscode:done"
FAILED_LABEL = "headlesscode:failed"
_DEFAULT_EXECUTOR = "loop"


def _github_token() -> str:
    """Return the GitHub token for job submission, or empty."""
    return os.environ.get("GITHUB_TOKEN", "")


def _resolve_executor(executor: str | None) -> str:
    """Return the explicit executor or the configured default."""
    if executor in ("muse", "loop"):
        return executor
    return os.environ.get("HEADLESSCODE_DEFAULT_EXECUTOR", _DEFAULT_EXECUTOR)


def _parse_job_id(job_id: str) -> tuple[str, int] | None:
    """Parse an issue URL or owner/repo#num into (repo, number)."""
    match = re.search(
        r"github\.com/([^/\s]+/[^/\s#]+)/issues/(\d+)", job_id
    )
    if match:
        return match.group(1), int(match.group(2))
    match = re.match(r"\s*([^/\s]+/[^/\s#]+)#(\d+)\s*$", job_id)
    if match:
        return match.group(1), int(match.group(2))
    return None


def _issue_status(issue: dict[str, Any]) -> str:
    """Map issue state/labels to queued/running/done/failed."""
    labels = {
        entry.get("name", "")
        for entry in issue.get("labels", [])
        if isinstance(entry, dict)
    }
    if FAILED_LABEL in labels:
        return "failed"
    if issue.get("state") == "closed" or DONE_LABEL in labels:
        return "done"
    if RUNNING_LABEL in labels:
        return "running"
    return "queued"


@tool(
    name="dispatch_coding_job",
    category=ToolCategory.CODE,
    description=(
        "Kick off headlesscode coding work from chat. Files a job "
        "issue on the given repo and returns immediately with the "
        "job id (the issue URL); use coding_job_status to check it "
        "later. Jobs run async on node/workstation runners. Ask "
        "the user to confirm before submitting: call with "
        "confirmed=false first, then again with confirmed=true."
    ),
    return_direct=False,
    requires_api=False,
    defer_loading=True,
    keywords=[
        "headlesscode", "coding job", "dispatch job", "run job",
        "background coding", "async coding",
    ],
    input_examples=[
        {"repo": "your-org/your-repo", "task": "Add retries"},
    ],
)
def dispatch_coding_job(
    repo: Annotated[str, "Target repo as owner/name."],
    task: Annotated[str, "What the agent should do."],
    executor: Annotated[
        str | None, "'muse' or 'loop'; default when omitted."
    ] = None,
    confirmed: Annotated[
        bool, "False first; true only after the user confirmed."
    ] = False,
) -> str:
    """File a headlesscode job issue and return its URL promptly."""
    if not task.strip():
        return "I need a task description before dispatching a job."
    if not confirmed:
        return (
            "Confirm dispatch? Reply to proceed and I will file the "
            f"job issue on {repo.strip()}."
        )
    token = _github_token()
    if not token:
        return "Job dispatch needs GITHUB_TOKEN on the server."
    chosen = _resolve_executor(executor)
    body = (
        f"## Task\n\n{task.strip()}\n\n## Executor\n\n{chosen}\n\n"
        "## Submitted-by\n\nUwUChat dispatch_coding_job.\n"
    )
    try:
        response = requests.post(
            f"https://api.github.com/repos/{repo.strip()}/issues",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "title": f"[headlesscode-job] {task.strip()[:80]}",
                "body": body,
                "labels": [PICKUP_LABEL],
            },
            timeout=30,
        )
        response.raise_for_status()
    except (requests.RequestException, ValueError) as exc:
        logger.warning("coding job dispatch failed: %s", exc)
        return "Dispatch failed; the job issue was not created."
    url = response.json().get("html_url", "")
    return f"Job filed ({chosen} executor): {url or 'created'}."


@tool(
    name="coding_job_status",
    category=ToolCategory.CODE,
    description=(
        "Check a dispatched headlesscode job. Takes the job id "
        "from dispatch_coding_job (issue URL or owner/repo#num) "
        "and reports queued/running/done/failed plus the issue "
        "link, where the runner posts result details."
    ),
    return_direct=False,
    requires_api=False,
    defer_loading=True,
    keywords=[
        "job status", "coding job", "headlesscode", "job result",
        "is my job done",
    ],
    input_examples=[
        {"job_id": "your-org/your-repo#375"},
    ],
)
def coding_job_status(
    job_id: Annotated[str, "Issue URL or owner/repo#num."],
) -> str:
    """Report one dispatched job's status from its issue."""
    parsed = _parse_job_id(job_id)
    if parsed is None:
        return "Give the job id as an issue URL or owner/repo#num."
    token = _github_token()
    if not token:
        return "Job status needs GITHUB_TOKEN on the server."
    repo, number = parsed
    try:
        response = requests.get(
            f"https://api.github.com/repos/{repo}/issues/{number}",
            headers={"Authorization": f"Bearer {token}"},
            timeout=30,
        )
        response.raise_for_status()
    except (requests.RequestException, ValueError) as exc:
        logger.warning("coding job status failed: %s", exc)
        return "Status check failed; try again in a moment."
    issue = response.json()
    status = _issue_status(issue)
    url = issue.get("html_url", "")
    return f"Job {repo}#{number} is {status}. Details: {url}."
