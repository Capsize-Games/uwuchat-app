"""Host-execution classification and policy for UwUchat code mode.

Decides whether a code-mode command should run in the sandboxed
headlesscode container (default, safe) or be delegated to the
host-executor agent (consent-gated, runs with the user's real git/gh
identity).  Also owns the per-user policy (groups, whitelist, blacklist,
enable_all) that the consent gate enforces.

See plans/uwuchat-host-executor-with-consent.md.
"""

from __future__ import annotations

import json
import logging
import os
import re
import shlex
from dataclasses import dataclass, field
from typing import Any

from airunner_engine.database.models.user import User

logger = logging.getLogger(__name__)

# Hard-coded dangerous patterns — ALWAYS denied, even with enable_all.
# Kept in sync with scripts/host-executor.py's DEFAULT_BLACKLIST.
HARD_BLACKLIST: tuple[str, ...] = (
    r"rm\s+-rf\s+/",
    r"sudo\b",
    r"git\s+push\s+.*--force",
    r"shutdown|reboot|poweroff|halt\b",
    r"mkfs\.|fdisk|parted\b",
    r"chmod\s+777\s+/",
    r"curl\s+.*\|\s*(ba)?sh\b",
    r"dd\s+if=.*of=/dev/",
)

DEFAULT_GROUPS: dict[str, bool] = {
    "git": True,
    "gh": True,
    "shell": False,
    "file": True,
    "network": False,
    "other": False,
}

# Commands that MUST run on the host (need real identity / are mutating).
# Everything else runs in the container.
HOST_GROUP_PREFIXES: dict[str, tuple[str, ...]] = {
    "git": ("git push", "git commit", "git merge", "git rebase", "git tag"),
    "gh": ("gh issue create", "gh issue close", "gh issue edit",
           "gh pr create", "gh pr merge", "gh pr close", "gh release"),
    "shell": (),   # shell group defaults to container; host only via policy
    "network": (),  # network defaults to container; host only via policy
}

_GIT_CMDS = ("git",)
_GH_CMDS = ("gh",)
_NET_CMDS = ("curl", "wget", "scp", "rsync", "ssh", "ftp", "nc", "ncat")
_SHELL_CMDS = (
    "bash", "sh", "zsh", "python", "python3", "node", "npm", "npx",
    "yarn", "pnpm", "ruby", "perl", "make", "cmake", "cargo", "go",
    "docker", "podman", "systemctl", "service",
)
_WRAPPER_BINARIES = frozenset({
    "bash", "sh", "zsh", "dash", "ksh", "fish", "csh", "tcsh",
    "env", "sudo", "su", "doas", "nohup", "timeout", "nice", "strace",
    "xargs", "eval", "exec", "command",
})
_SHELL_OPERATOR_TOKENS = frozenset({
    ";", "&&", "||", "|", "&", ">", ">>", "<", "<<", "<>", ">&", "<&",
    "(", ")", "|&", "&>", "&>>",
})


def has_shell_metacharacters(command: str) -> bool:
    """Return True when *command* contains shell chaining, subshells, or redirections."""
    cmd = (command or "").strip()
    if not cmd:
        return False
    if any(marker in cmd for marker in ("`", "$(", "${", "\n", "\r")):
        return True
    try:
        lexer = shlex.shlex(cmd, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        return True
    return any(tok in _SHELL_OPERATOR_TOKENS for tok in tokens)


def parse_simple_argv(command: str) -> list[str] | None:
    """Parse *command* into argv when free of shell metacharacters, else None."""
    cmd = (command or "").strip()
    if not cmd or has_shell_metacharacters(cmd):
        return None
    try:
        argv = shlex.split(cmd)
    except ValueError:
        return None
    return argv or None


def _is_wrapper_or_path_executable(exe: str) -> bool:
    """Return True for shell/wrapper binaries or explicit path executables."""
    if not exe:
        return True
    if os.path.isabs(exe) or "/" in exe or "\\" in exe:
        return True
    return os.path.basename(exe).lower() in _WRAPPER_BINARIES


def _first_executable_name(command: str) -> str:
    """Extract normalized lowercase basename of the first command token."""
    cmd = (command or "").strip()
    if not cmd:
        return ""
    try:
        tokens = shlex.split(cmd)
    except ValueError:
        tokens = cmd.split(None, 1)
    if not tokens:
        return ""
    return os.path.basename(tokens[0]).lower()


def classify_group(command: str) -> str:
    """Return the policy group a command belongs to."""
    first = _first_executable_name(command)
    if first in _GIT_CMDS:
        return "git"
    if first in _GH_CMDS:
        return "gh"
    if first in _NET_CMDS:
        return "network"
    if first in _SHELL_CMDS:
        return "shell"
    return "other"


def needs_host(command: str) -> bool:
    """Return True when a command must run on the host or needs explicit review.

    Container-safe simple commands (reads, tests, gh issue list) run in the
    sandbox. Mutating git/gh operations, shell metacharacters, wrapper
    binaries (bash/sh/env/sudo), and path-qualified executables route
    through the consent-gated host gate.
    """
    cmd = (command or "").strip()
    if not cmd:
        return False
    if any(re.search(p, cmd, re.IGNORECASE) for p in HARD_BLACKLIST):
        return True  # dangerous — route to host so the gate can deny
    if has_shell_metacharacters(cmd):
        return True
    argv = parse_simple_argv(cmd)
    if not argv:
        return True
    if _is_wrapper_or_path_executable(argv[0]):
        return True
    exe = argv[0].lower()
    group = classify_group(cmd)
    prefixes = HOST_GROUP_PREFIXES.get(group, ())
    if not prefixes:
        return False
    lowered_argv = [exe] + [arg.lower() for arg in argv[1:]]
    for prefix in prefixes:
        ptoks = prefix.lower().split()
        if len(lowered_argv) >= len(ptoks) and lowered_argv[:len(ptoks)] == ptoks:
            return True
        # Also flag mutating git/gh subcommands preceded by options (e.g. git -C dir push)
        if (
            len(lowered_argv) > len(ptoks)
            and lowered_argv[0] == ptoks[0]
            and any(tok.startswith("-") for tok in lowered_argv[1:])
        ):
            non_flag = [t for t in lowered_argv[1:] if not t.startswith("-")]
            if any(non_flag[i:i + len(ptoks) - 1] == ptoks[1:] for i in range(len(non_flag))):
                return True
    return False


def matches_policy(command: str, policy: "HostExecPolicy") -> bool:
    """Return True when *command* matches whitelist/allow_always via strict argv."""
    argv = parse_simple_argv(command)
    if not argv or _is_wrapper_or_path_executable(argv[0]):
        return False
    cmd_norm = [argv[0].lower()] + argv[1:]
    for pattern in policy.whitelist + policy.allow_always:
        pat_argv = parse_simple_argv(pattern)
        if not pat_argv or _is_wrapper_or_path_executable(pat_argv[0]):
            continue
        pat_norm = [pat_argv[0].lower()] + pat_argv[1:]
        if len(cmd_norm) >= len(pat_norm) and cmd_norm[:len(pat_norm)] == pat_norm:
            return True
    return False


@dataclass
class HostExecPolicy:
    """Per-user host-executor policy (mirrors scripts/host-executor.py)."""

    enabled: bool = True
    enable_all: bool = False
    groups: dict[str, bool] = field(default_factory=lambda: dict(DEFAULT_GROUPS))
    whitelist: list[str] = field(default_factory=list)
    blacklist: list[str] = field(default_factory=list)
    allow_always: list[str] = field(default_factory=list)

    def to_json(self) -> str:
        """Serialize to the JSON shape the host agent consumes."""
        return json.dumps({
            "enabled": self.enabled,
            "enable_all": self.enable_all,
            "groups": self.groups,
            "whitelist": self.whitelist,
            "blacklist": self.blacklist,
            "allow_always": self.allow_always,
        })

    @classmethod
    def from_user_data(cls, user: Any | None) -> "HostExecPolicy":
        """Build a policy from a User row's ``data.host_exec`` JSON."""
        policy = cls()
        if user is None:
            return policy
        raw = (user.data or {}).get("host_exec", {})
        if not isinstance(raw, dict):
            return policy
        if isinstance(raw.get("enabled"), bool):
            policy.enabled = raw["enabled"]
        if isinstance(raw.get("enable_all"), bool):
            policy.enable_all = raw["enable_all"]
        if isinstance(raw.get("groups"), dict):
            for key, value in raw["groups"].items():
                if key in policy.groups and isinstance(value, bool):
                    policy.groups[key] = value
        for key in ("whitelist", "blacklist", "allow_always"):
            if isinstance(raw.get(key), list):
                setattr(policy, key, [str(x) for x in raw[key] if str(x).strip()])
        return policy

    @classmethod
    def save_to_user(
        cls, user: Any, policy: "HostExecPolicy",
    ) -> None:
        """Persist a policy into a User row's ``data.host_exec``."""
        data = dict(user.data or {})
        data["host_exec"] = json.loads(policy.to_json())
        User.objects.update(user.id, data=data)


__all__ = [
    "DEFAULT_GROUPS",
    "HARD_BLACKLIST",
    "HostExecPolicy",
    "classify_group",
    "has_shell_metacharacters",
    "matches_policy",
    "needs_host",
    "parse_simple_argv",
]
