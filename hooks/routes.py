"""Route/RPC hooks for ``UwuchatExtension``."""

from __future__ import annotations


class RouteHooksMixin:
    """UwUchat's route specs, RPC modules and request guards."""

    def route_specs(self) -> list[tuple]:
        """Return UwUchat's API route specs."""
        from projects.uwuchat.server.route_specs import ROUTE_SPECS

        return list(ROUTE_SPECS)

    def register_route_guards(self) -> None:
        """Register UwUchat's request guards once routes are mounted."""
        from projects.uwuchat.server import security

        security.register_guards()

    def rpc_modules(self) -> list[str]:
        """Return UwUchat's RPC-decorated handler modules."""
        return [
            "projects.uwuchat.server.routes.character_identity_rpc",
            "projects.uwuchat.server.routes.code_mode_rpc",
            "projects.uwuchat.server.routes.dev_rpc",
            "projects.uwuchat.server.routes.productivity_rpc",
            "projects.uwuchat.server.spotify.rpc",
        ]
