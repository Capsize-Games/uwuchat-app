"""Tool module and tool-name constants for ``UwuchatExtension``.

Split out of ``config.py`` to keep it under the repo's 250-line file
cap. See ``plans/repo-separation.md`` phase 1 (issue #248).
"""

from __future__ import annotations

# Tool modules registered via the @tool decorator's import side
# effect. UwuchatExtension.ready() imports the tools package eagerly
# (so the running server actually registers them); this list feeds
# the registry's lazy-reload path, which re-imports built-in modules
# on a missing-name/category lookup and needs an explicit list of
# every non-framework module to include in that reload.
TOOL_MODULES = (
    "projects.uwuchat.server.tools.journal_tools",
    "projects.uwuchat.server.tools.calendar_tools",
    "projects.uwuchat.server.tools.code_tools",
    "projects.uwuchat.server.tools.task_tools",
    "projects.uwuchat.server.tools.weather_tools",
    "projects.uwuchat.server.tools.image_tools",
    "projects.uwuchat.server.tools.email_tools",
    "projects.uwuchat.server.tools.consciousness_tools",
    "projects.uwuchat.server.tools.world_knowledge_tools",
    "projects.uwuchat.server.tools.life_observatory_tools",
    "projects.uwuchat.server.tools.persona_memory_tools",
    "projects.uwuchat.server.tools.joeos_queen_tools",
)

# UwUchat's code-mode inline agent tools: a thin proxy to the
# headlesscode executor (projects/uwuchat/server/tools/code_tools/
# proxy_tools.py). Feeds both the tool-classification "code" category
# (so a recent code-tool call re-enables it on a retry/continuation)
# and the post-tool-instruction helper's "this result IS the answer,
# don't force-stop" set.
CODE_MODE_TOOLS = frozenset({
    "apply_diff",
    "codebase_search",
    "edit_file",
    "execute_command",
    "list_files",
    "list_registered_projects",
    "read_file",
    "run_tests",
    "search_replace",
    "write_to_file",
})

__all__ = ["CODE_MODE_TOOLS", "TOOL_MODULES"]
