"""Tool hooks for ``UwuchatExtension``."""

from __future__ import annotations

from projects.uwuchat.tool_config import (
    CODE_MODE_TOOLS as _CODE_MODE_TOOLS,
    TOOL_MODULES as _TOOL_MODULES,
)


class ToolHooksMixin:
    """UwUchat's tool modules, categories and code-mode defaulting."""

    def tool_modules(self) -> list[str]:
        """Return UwUchat's tool modules for the registry's reload
        path."""
        return list(_TOOL_MODULES)

    def tool_category_overrides(self) -> dict[str, str]:
        """Return UwUchat's tool-name -> category overrides."""
        return {name: "code" for name in _CODE_MODE_TOOLS} | {
            "launch_headlesscode_session": "code",
        }

    def code_mode_tool_names(self) -> frozenset[str]:
        """Return UwUchat's code-mode proxy tool names."""
        return _CODE_MODE_TOOLS

    def tool_mutation_class(self, name: str) -> str | None:
        """Classify UwUchat's code-mode proxy tools by mutation shape.

        Read-only file/search tools -> "read_only"; file-writing
        proxy tools -> "mutating"; the shell-execution proxy ->
        "command" (neither).
        """
        if name in {
            "list_files", "codebase_search", "list_registered_projects",
        }:
            return "read_only"
        if name in {"write_to_file", "apply_diff", "search_replace"}:
            return "mutating"
        if name == "execute_command":
            return "command"
        return None

    def inject_missing_tool_kwarg(
        self,
        kwargs: dict,
        accepted_kwargs: frozenset,
        accepts_var_kwargs: bool,
        sig,
        agent,
    ) -> None:
        """Inject the caller's single registered project, if any.

        The local Qwen code-mode model frequently calls the code
        proxy tools without ``project_name`` — the required first
        parameter — which the ToolManager then rejects with a
        generic "Error invoking tool". When the caller's user has
        exactly ONE registered project, inject its name so the call
        succeeds instead of burning a cycle on a rejection.
        """
        if "project_name" in kwargs:
            return
        try:
            from projects.uwuchat.server.models.headlesscode_project import (
                HeadlesscodeProject,
            )

            user_id = getattr(
                getattr(agent, "user", None), "id", None
            )
            if not user_id:
                return
            projects = HeadlesscodeProject.objects.filter_by(
                user_id=user_id,
            )
            if len(projects) == 1:
                kwargs["project_name"] = projects[0].name
        except Exception:
            return
