"""Apply loopback-only Capsize OIDC and private-room settings to Synapse."""

from pathlib import Path


CONFIG = Path("/data/homeserver.yaml")


def replace_once(source: str, before: str, after: str) -> str:
    if source.count(before) != 1:
        raise SystemExit(f"Expected exactly one Synapse config marker: {before!r}")
    return source.replace(before, after, 1)


def main() -> None:
    source = CONFIG.read_text(encoding="utf-8")
    if "\noidc_providers:\n" in source:
        raise SystemExit("OIDC configuration is already present; review it manually.")
    source = replace_once(
        source,
        'server_name: "matrix.test"\n',
        'server_name: "matrix.test"\npublic_baseurl: "http://localhost:8008/"\n',
    )
    source = replace_once(
        source,
        "  - port: 8008\n",
        '  - port: 8008\n    bind_addresses:\n      - "127.0.0.1"\n',
    )
    source = replace_once(
        source,
        "database:\n",
        "enable_registration: false\n"
        "encryption_enabled_by_default_for_room_type: invite\n"
        "database:\n",
    )
    source = source.rstrip() + """


oidc_providers:
  - idp_id: capsize
    idp_name: Capsize
    issuer: "http://127.0.0.1:18080"
    client_id: "uwuchat-matrix-local"
    client_auth_method: "none"
    pkce_method: "always"
    skip_verification: true
    scopes: ["openid", "profile"]
    user_profile_method: "userinfo_endpoint"
    enable_registration: true
    user_mapping_provider:
      config:
        subject_template: "{{ user.sub }}"
        localpart_template: "{{ user.preferred_username }}"
        display_name_template: "{{ user.name }}"
"""
    CONFIG.write_text(source, encoding="utf-8")
    print("Configured Synapse for the loopback-only Capsize Matrix proof.")


if __name__ == "__main__":
    main()
