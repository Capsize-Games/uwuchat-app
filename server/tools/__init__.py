"""LLM tools for UwUChat productivity features.

Importing this package triggers tool registration via the @tool decorators.
"""

from projects.uwuchat.server.tools.calendar_tools import (
    add_calendar_event,
    add_recurring_reminder,
    delete_calendar_event,
    list_calendar_events,
    update_calendar_event,
)
from projects.uwuchat.server.tools.code_tools import (
    apply_diff,
    codebase_search,
    edit_file,
    execute_command,
    launch_headlesscode_session,
    list_files,
    list_registered_projects,
    read_file,
    run_tests,
    search_replace,
    write_to_file,
)
from projects.uwuchat.server.tools.coding_job_tools import (
    coding_job_status,
    dispatch_coding_job,
)
from projects.uwuchat.server.tools.consciousness_tools import (
    search_consciousness_papers,
)
from projects.uwuchat.server.tools.email_tools import (
    search_email_knowledge,
)
from projects.uwuchat.server.tools.image_tools import (
    generate_chat_image,
)
from projects.uwuchat.server.tools.journal_tools import write_journal_entry
from projects.uwuchat.server.tools.joeos_queen_tools import (
    run_joeos_queen_mission,
)
from projects.uwuchat.server.tools.life_observatory_tools import (
    compare_life_periods,
    generate_journal_draft,
    get_daily_activity,
    get_life_timeline,
    list_journal_entries,
    list_private_knowledge_changes,
    search_life_timeline,
    search_personal_knowledge,
    search_private_creation_knowledge,
    search_private_health_knowledge,
    search_source_metadata,
    propose_personal_memory,
)
from projects.uwuchat.server.tools.mattermost_tools import (
    send_mattermost_message,
)
from projects.uwuchat.server.tools.persona_memory_tools import (
    persona_recall_facts,
    persona_remember_fact,
)
from projects.uwuchat.server.tools.social_action_tools import (
    post_to_bluesky,
    send_discord_message,
)
from projects.uwuchat.server.tools.task_tools import (
    add_goal,
    remember_task,
    update_task_status,
)
from projects.uwuchat.server.tools.weather_tools import (
    get_my_weather,
    search_weather,
)
from projects.uwuchat.server.tools.world_knowledge_tools import (
    fetch_my_project_document,
    fetch_world_chunk,
    search_my_projects,
    search_world_knowledge,
)

__all__ = [
    "add_calendar_event",
    "add_goal",
    "add_recurring_reminder",
    "apply_diff",
    "codebase_search",
    "coding_job_status",
    "compare_life_periods",
    "delete_calendar_event",
    "dispatch_coding_job",
    "edit_file",
    "execute_command",
    "fetch_my_project_document",
    "fetch_world_chunk",
    "generate_chat_image",
    "generate_journal_draft",
    "get_daily_activity",
    "get_life_timeline",
    "get_my_weather",
    "launch_headlesscode_session",
    "list_calendar_events",
    "list_files",
    "list_journal_entries",
    "list_private_knowledge_changes",
    "list_registered_projects",
    "persona_recall_facts",
    "persona_remember_fact",
    "post_to_bluesky",
    "read_file",
    "run_joeos_queen_mission",
    "remember_task",
    "run_tests",
    "search_consciousness_papers",
    "search_email_knowledge",
    "search_life_timeline",
    "search_my_projects",
    "search_personal_knowledge",
    "search_private_creation_knowledge",
    "search_private_health_knowledge",
    "propose_personal_memory",
    "search_replace",
    "search_source_metadata",
    "search_weather",
    "search_world_knowledge",
    "send_discord_message",
    "send_mattermost_message",
    "update_calendar_event",
    "update_task_status",
    "write_journal_entry",
    "write_to_file",
]
