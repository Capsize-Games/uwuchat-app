"""Integration tests for the agentic guard's project-fallback hook
against the loaded UwUchat extension.

Split out of the engine's test_agentic_guard_keeps_tool_results.py
(plans/repo-separation.md phase 1, issue #253): these two tests need
the real loaded UwUchat extension and assert on its actual text, so
they belong here rather than in the engine's own suite, which keeps a
genericized copy of the surrounding force_final_response coverage.
"""

from __future__ import annotations

from langchain_core.messages import (
    AIMessage,
    HumanMessage,
    ToolMessage,
)

from airunner_engine.llm.managers.mixins.node_agentic_guard import (
    NodeAgenticGuard,
)

_GH_TURN = [
    HumanMessage(
        content="use gh and list the open issues on github for the "
        "airunner repo"
    ),
    AIMessage(
        content="",
        tool_calls=[{
            "name": "execute_command",
            "args": {"command": "gh issue list"},
            "id": "call_2",
        }],
    ),
    ToolMessage(
        content="issue #1: framework agentic guard strips tool results",
        tool_call_id="call_2",
    ),
]


class _FakeOwner:
    """Minimal owner stand-in — only what _project_fallback touches."""

    user = None


def test_project_fallback_returns_uwuchat_line(
    uwuchat_extension_loaded: None,
) -> None:
    """The loaded extension returns the code-mode line for
    execute_command."""
    guard = NodeAgenticGuard(_FakeOwner())
    line = guard._project_fallback(_GH_TURN)
    assert "I tried to run that" in line
    assert "execute_command" not in line


def test_project_fallback_empty_without_extension() -> None:
    """With no extension loaded, the fallback is the empty line."""
    guard = NodeAgenticGuard(_FakeOwner())
    assert guard._project_fallback(_GH_TURN) == ""
