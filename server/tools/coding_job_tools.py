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

import hashlib
import os
import re
import urllib.parse
from typing import Annotated, Any

import requests

from airunner_engine.llm.core.tool_registry import ToolCategory, tool
from airunner_engine.settings import AIRUNNER_LOG_LEVEL
from airunner_engine.utils.application import get_logger
from projects.uwuchat.server.tools.code_tools.launch_confirmation import (
    consume_pending_confirmation,
    mark_pending_confirmation,
)

logger = get_logger(__name__, AIRUNNER_LOG_LEVEL)

PICKUP_LABEL = "headlesscode-job"
RUNNING_LABEL = "headlesscode:running"
DONE_LABEL = "headlesscode:done"
FAILED_LABEL = "headlesscode:failed"
_DEFAULT_EXECUTOR = "loop"
_REPO_RE = re.compile(r"^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$")


def _github_token() -> str:
    """Return the GitHub token for job submission, or empty."""
    return os.environ.get("GITHUB_TOKEN", "")


def _is_valid_repo_format(repo: str) -> bool:
    """Return True when *repo* is a safe ``owner/name`` GitHub slug."""
    cleaned = (repo or "").strip()
    if not _REPO_RE.fullmatch(cleaned):
        return False
    owner, name = cleaned.split("/", 1)
    return owner not in {".", ".."} and name not in {".", ".."}


def _allowed_repos() -> set[str]:
    """Return the configured set of GitHub repos allowed for coding jobs."""
    raw = os.environ.get("UWUCHAT_CODING_JOB_ALLOWED_REPOS", "").strip()
    repos = {
        entry.strip()
        for entry in re.split(r"[\s,]+", raw)
        if entry.strip()
    }
    single = os.environ.get("UWUCHAT_CODING_JOB_REPO", "").strip()
    if single:
        repos.add(single)
    return {r for r in repos if _is_valid_repo_format(r)}


def _validate_repo(repo: str) -> tuple[str, str | None]:
    """Validate *repo* syntax and server-side allowlist membership."""
    cleaned = (repo or "").strip()
    if not _is_valid_repo_format(cleaned):
        return "", (
            "Invalid repository format; expected owner/name without "
            "traversal or special characters."
        )
    allowed = _allowed_repos()
    if not allowed:
        return "", (
            "Coding job dispatch is disabled: "
            "UWUCHAT_CODING_JOB_ALLOWED_REPOS is not configured."
        )
    if cleaned not in allowed:
        return "", (
            f"Repository '{cleaned}' is not in the configured allowed-repo list."
        )
    return cleaned, None


def _dispatch_confirm_key(repo: str, task: str, executor: str) -> str:
    """Build a deterministic server-side confirmation key for one job."""
    account_id = ""
    try:
        from airunner_engine.data.tenant import get_account_id

        acct = get_account_id()
        if acct is not None:
            account_id = str(acct)
    except Exception:
        pass
    raw = f"coding-job:{account_id}:{repo}:{executor}:{task.strip()}"
    return "job-" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:28]


def _resolve_executor(executor: str | None) -> str:
    """Return the explicit executor or the configured default."""
    if executor in ("muse", "loop"):
        return executor
    return os.environ.get("HEADLESSCODE_DEFAULT_EXECUTOR", _DEFAULT_EXECUTOR)


def _parse_job_id(job_id: str) -> tuple[str, int] | None:
    """Parse an issue URL or owner/repo#num into (repo, number)."""
    match = re.search(
        r"github\.com/([A-Za-z0-9._-]+/[A-Za-z0-9._-]+)/issues/(\d+)",
        job_id,
    )
    if match and _is_valid_repo_format(match.group(1)):
        return match.group(1), int(match.group(2))
    match = re.match(
        r"\s*([A-Za-z0-9._-]+/[A-Za-z0-9._-]+)#(\d+)\s*$",
        job_id,
    )
    if match and _is_valid_repo_format(match.group(1)):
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
    repo_clean, repo_error = _validate_repo(repo)
    if repo_error is not None:
        return repo_error
    chosen = _resolve_executor(executor)
    idem_key = _dispatch_confirm_key(repo_clean, task, chosen)
    if not confirmed:
        try:
            mark_pending_confirmation(idem_key)
        except Exception as exc:
            logger.warning("Failed to record job confirmation token: %s", exc)
            return "Job dispatch confirmation store is unavailable."
        return (
            "Confirm dispatch? Reply to proceed and I will file the "
            f"job issue on {repo_clean}."
        )
    try:
        has_pending = consume_pending_confirmation(idem_key)
    except Exception as exc:
        logger.warning("Failed to verify job confirmation token: %s", exc)
        has_pending = False
    if not has_pending:
        return (
            "CONFIRM_REQUIRED: I can't dispatch that job yet — ask the "
            "user to confirm first by calling dispatch_coding_job with "
            "confirmed=false."
        )
    token = _github_token()
    if not token:
        return "Job dispatch needs GITHUB_TOKEN on the server."
    owner, repo_name = repo_clean.split("/", 1)
    safe_owner = urllib.parse.quote(owner, safe="")
    safe_repo = urllib.parse.quote(repo_name, safe="")
    body = (
        f"## Task\n\n{task.strip()}\n\n## Executor\n\n{chosen}\n\n"
        "## Submitted-by\n\nUwUChat dispatch_coding_job.\n"
    )
    try:
        response = requests.post(
            f"https://api.github.com/repos/{safe_owner}/{safe_repo}/issues",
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
    repo, number = parsed
    repo_clean, repo_error = _validate_repo(repo)
    if repo_error is not None:
        return repo_error
    token = _github_token()
    if not token:
        return "Job status needs GITHUB_TOKEN on the server."
    owner, repo_name = repo_clean.split("/", 1)
    safe_owner = urllib.parse.quote(owner, safe="")
    safe_repo = urllib.parse.quote(repo_name, safe="")
    try:
        response = requests.get(
            f"https://api.github.com/repos/{safe_owner}/{safe_repo}/issues/{number}",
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
    return f"Job {repo_clean}#{number} is {status}. Details: {url}."
