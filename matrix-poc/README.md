# UwUChat Matrix proof of concept

This local-only prototype runs Synapse and Element Web so two test users can
create a direct room and exchange end-to-end encrypted messages. It uses
Matrix's existing client and encryption implementation; this directory
contains no custom cryptography. The local OIDC registration and Synapse
provider configuration are included; the sign-in and encrypted-room flow
still needs a live run.

## Run locally

Requires Docker Compose. From this directory, generate Synapse's initial
configuration and signing key:

```sh
docker compose run --rm synapse generate
```

Apply the local proof settings to the generated configuration:

```sh
docker compose run --rm --entrypoint python synapse /configure_homeserver.py
```

`invite` enables encryption by default for private rooms and direct messages
created on this homeserver. This is Synapse's
[room-encryption default](https://element-hq.github.io/synapse/latest/usage/configuration/config_documentation.html#encryption_enabled_by_default_for_room_type)
setting.

Synapse uses the host network in this local proof so it can reach the
loopback-only Capsize development issuer at `127.0.0.1:18080`. The script sets
`bind_addresses` to `127.0.0.1`, keeping the homeserver on the local machine.
Do not use this host-network setup for a deployed homeserver.

Keep the generated signing key and secret values private to this local
instance. Start Synapse and Element:

```sh
docker compose up
```

Each Capsize account gets a Matrix account the first time it signs in through
Element. Use two Capsize accounts in separate browser profiles to test a
Capsize-to-Capsize direct message. For a one-account smoke test, create a local
test account for the second profile in another terminal:

```sh
docker compose exec synapse register_new_matrix_user \
  -c /data/homeserver.yaml http://localhost:8008
```

Then open [Element](http://localhost:8088). Sign in to the Capsize account
through SSO in one browser profile and the local account in another. Create a
direct message and send a message. Confirm the room shows the lock icon without
manually enabling encryption, and verify both users can read it. Save recovery
keys from Element if you want to preserve access to encrypted history across
browser storage resets.

Stop the prototype with `docker compose down`. Remove its local state with
`rm -rf data` only when you want to discard this test homeserver and its
accounts.

## Capsize sign-in

Synapse can use an OpenID Connect provider for sign-in. The `capsize-auth`
package is a library; the OIDC provider is part of `capsize-platform`. Its
client registry supports public clients using
`token_endpoint_auth_method: "none"`, which Synapse also supports through
`client_auth_method: "none"`. No adapter or custom authentication protocol is
needed at this boundary.

The Airunner development identity service uses the loopback HTTP issuer at
`http://127.0.0.1:18080`. Running `scripts/capsize-service.sh` selects this
prototype's local OIDC client registry; the deployment registry is unchanged.
The local registry includes
`uwuchat-matrix-local`, restricted to `openid` and `profile`, with the exact
local Synapse callback. The configurator applies the Synapse OIDC provider,
PKCE, stable subject mapping, and userinfo profile lookup. It sets
`skip_verification: true` only for this loopback-only experiment. Synapse
recommends HTTPS for an identity provider; use a trusted HTTPS issuer and normal
verification for a deployed setup. See Synapse's [OIDC guide](https://element-hq.github.io/synapse/latest/openid.html).

The running development issuer's discovery response advertises authorization
code, S256 PKCE, and the userinfo endpoint. Its source returns `sub`,
`preferred_username`, and `name`; the userinfo selection above is needed
because its ID token only carries the subject. The Matrix client entry is
loaded when the development identity service restarts. Run the local sign-in,
stable subject mapping, logout, and encrypted direct-message flow before
considering the connection complete.
