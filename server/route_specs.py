"""UwUchat's API route specs.

Contributed to the engine through ``UwuchatExtension.route_specs``.
Each spec is ``(name, module, include_kwargs, deps)`` with an optional
fifth element naming the router attribute when it is not ``router``.

Hosted-only specs (``uwuchat_capsize_identity``, ``uwuchat_usage``,
``uwuchat_code_credits``) live in the hosted-profile extension
(``projects.uwuchat_hosted.config``) and are intentionally absent
here so the Local Node ships without them.
"""

from __future__ import annotations

ROUTE_SPECS: list[tuple] = [
    (
        "uwuchat_portable",
        "projects.uwuchat.server.portable_routes",
        {"prefix": "/api/v1/uwuchat/portable", "tags": ["portable"]},
        [],
    ),
    (
        "spotify_state",
        "projects.uwuchat.server.spotify.routes",
        {"prefix": "/api/v1/spotify", "tags": ["spotify"]},
        [],
    ),
    (
        "spotify_callback",
        "projects.uwuchat.server.spotify.rpc",
        {"prefix": "/api/v1/spotify", "tags": ["spotify"]},
        [],
        "callback_router",
    ),
    (
        "steam",
        "projects.uwuchat.server.steam.routes",
        {"prefix": "/api/v1/steam", "tags": ["steam"]},
        [],
    ),
    (
        "itch",
        "projects.uwuchat.server.itch.routes",
        {"prefix": "/api/v1/itch", "tags": ["itch"]},
        [],
    ),
    (
        "bluesky",
        "projects.uwuchat.server.bluesky.routes",
        {"prefix": "/api/v1/bluesky", "tags": ["bluesky"]},
        [],
    ),
    (
        "twitch",
        "projects.uwuchat.server.twitch.routes",
        {"prefix": "/api/v1/twitch", "tags": ["twitch"]},
        [],
    ),
    (
        "email",
        "projects.uwuchat.server.email.routes",
        {"prefix": "/api/v1/email", "tags": ["email"]},
        [],
    ),
    (
        "email_stats",
        "projects.uwuchat.server.email.stats_routes",
        {"prefix": "/api/v1/email", "tags": ["email"]},
        [],
    ),
    # Generated chat images (per-account PNG bytes for inline display)
    (
        "uwuchat_generated_images",
        "projects.uwuchat.server.generated_image_routes",
        {"prefix": "/api/v1/uwuchat/images", "tags": ["uwuchat-images"]},
        [],
    ),
    # Productivity routes (journal, calendar, tasks, goals)
    (
        "uwuchat_journal",
        "projects.uwuchat.server.routes.journal_routes",
        {"prefix": "/api/v1/uwuchat/journal", "tags": ["journal"]},
        [],
    ),
    (
        "uwuchat_calendar",
        "projects.uwuchat.server.routes.calendar_routes",
        {"prefix": "/api/v1/uwuchat/calendar", "tags": ["calendar"]},
        [],
    ),
    (
        "uwuchat_productivity",
        "projects.uwuchat.server.routes.task_goal_routes",
        {"prefix": "/api/v1/uwuchat/productivity", "tags": ["productivity"]},
        [],
    ),
    (
        "admin_calendar",
        "projects.uwuchat.server.routes.admin_calendar_routes",
        {"prefix": "/api/v1/admin", "tags": ["admin"]},
        [],
    ),
    (
        "admin_jobs",
        "projects.uwuchat.server.routes.admin_jobs_routes",
        {"prefix": "/api/v1/admin", "tags": ["admin"]},
        [],
    ),
    (
        "uwuchat_headlesscode",
        "projects.uwuchat.server.routes.headlesscode_routes",
        {"prefix": "/api/v1/uwuchat/headlesscode", "tags": ["headlesscode"]},
        [],
    ),
    (
        "uwuchat_code_mode",
        "projects.uwuchat.server.routes.code_mode_routes",
        {"prefix": "/api/v1/uwuchat", "tags": ["code-mode"]},
        [],
    ),
    # Dev mode (superuser + Local Node only; refused when hosted)
    (
        "uwuchat_dev",
        "projects.uwuchat.server.routes.dev_routes",
        {"prefix": "/api/v1/uwuchat/dev", "tags": ["dev-mode"]},
        [],
    ),
    # Your-data routes; each handler 404s unless this process
    # is a Local Node (see local_data_routes.py).
    (
        "uwuchat_local_data",
        "projects.uwuchat.server.routes.local_data_routes",
        {
            "prefix": "/api/v1/uwuchat/local-data",
            "tags": ["local-data"],
        },
        [],
    ),
] + [
    (
        "uwuchat_random_chatbot",
        "projects.uwuchat.server.routes.random_chatbot_routes",
        {
            "prefix": "/api/v1/uwuchat/random-chatbot",
            "tags": ["random-chatbot"],
        },
        [],
    ),
    (
        "embed_text",
        "airunner_engine.api.routes.embed_text",
        {"prefix": "/api/v1", "tags": ["embeddings"]},
        [],
    ),
    # WS-RPC only; import registers the host-exec policy handlers.
    (
        "uwuchat_host_exec",
        "projects.uwuchat.server.routes.host_exec_routes",
        {
            "prefix": "/api/v1/uwuchat/host-exec",
            "tags": ["host-exec"],
        },
        [],
    ),
    # WS-RPC only; import registers the product greeting spelling.
    (
        "uwuchat_greeting_alias",
        "projects.uwuchat.server.routes.greeting_routes",
        {
            "prefix": "/api/v1/uwuchat/greeting",
            "tags": ["greeting"],
        },
        [],
    ),
    # A3 zero-knowledge client-keys wrapped-DEK blob endpoints + public OIDC config.
    (
        "uwuchat_client_keys",
        "projects.uwuchat.server.routes.client_keys_routes",
        {
            "prefix": "/api/v1/auth/capsize",
            "tags": ["client-keys"],
        },
        [],
    ),
]
