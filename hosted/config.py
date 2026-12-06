"""UwUChat hosted-profile extension.

Registers the hosted-only surface (reporting-only usage quota,
real-dollar code credits, Capsize identity issuance) with the
engine's extension system so a deployment opts in by adding
``projects.uwuchat_hosted.config`` to ``AIRUNNER_EXTENSIONS``.
The Local Node never enables it: its default extension list is
``extensions.auth.config,projects.uwuchat.config`` (see
``projects/uwuchat/local_node/environment.py``) and the framework
falls back gracefully wherever it looks up these modules.

Route, model and middleware auto-discovery are deliberately off:
the three routers are contributed explicitly through
``route_specs`` (same convention as ``UwuchatExtension`` in
``projects/uwuchat/config.py``), and the ledger table plus the
``Account.code_credits_usd`` column are created by engine Alembic
revision ``07bdf7773f84``, which already shipped and must not be
re-authored per-chain.
"""

from __future__ import annotations

from airunner_engine.extensions.config import ExtensionConfig


class UwuchatHostedExtension(ExtensionConfig):
    """Hosted-only UwUChat surface, as an engine extension."""

    name = "uwuchat_hosted"
    label = "UwUChat Hosted Profile"
    description = (
        "Hosted-only UwUChat surface: usage quota reporting, "
        "code credits, and Capsize identity. Opt-in; the Local "
        "Node ships without it."
    )

    autodiscover_routes = False
    autodiscover_models = False
    autodiscover_middleware = False

    def ready(self) -> None:
        """Register hosted code-credit hooks with core UwUChat."""
        from projects.uwuchat.server.code_credits_hooks import (
            register_code_credits_hooks,
        )
        from projects.uwuchat_hosted.server.code_credits_service import (
            debit_session_usage,
            has_credits,
        )

        register_code_credits_hooks(has_credits, debit_session_usage)

    def route_specs(self) -> list[tuple]:
        """Return the hosted routers' specs for registration."""
        prefix = "projects.uwuchat_hosted.server"
        return [
            (
                "uwuchat_capsize_identity",
                f"{prefix}.capsize_identity.routes",
                {
                    "prefix": "/api/v1/auth/capsize",
                    "tags": ["capsize-identity"],
                },
                [],
            ),
            (
                "uwuchat_usage",
                f"{prefix}.quota_routes",
                {"prefix": "/api/v1/usage", "tags": ["usage"]},
                [],
            ),
            (
                "uwuchat_code_credits",
                f"{prefix}.code_credits_routes",
                {
                    "prefix": "/api/v1/uwuchat/code-credits",
                    "tags": ["code-credits"],
                },
                [],
            ),
        ]
