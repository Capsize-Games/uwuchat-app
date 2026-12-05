# UwUChat character bundles

UwUChat stores a character in the tenant-owned `Chatbot` row. Its cumulative
`AgentMemory` and attributed conversations remain the existing shared memory
and history. Portable bundles add a stable ID mapping for that chatbot and
move those records between installations.

## API

All endpoints require the account's existing bearer-token authentication.
The server resolves that account's tenant before reading or writing rows.

- `GET /api/v1/uwuchat/portable/characters` lists the requesting account's
  chatbots and their stable `portable_id` values.
- `GET /api/v1/uwuchat/portable/characters/{portable_id}/bundle` returns a
  `uwuchat.character` version 1 JSON snapshot.
- `POST /api/v1/uwuchat/portable/import` validates and merges a snapshot into
  the requesting account's tenant.

The file-based `/import` endpoint accepts unsigned bundles for an owner-chosen
manual transfer. It verifies schema and merge revisions, but provides no
source-instance authenticity; treat those files as unverified user input.

The character revision is a SHA-256 digest of the portable character fields.
An import updates an existing character only when its current fields match the
bundle's `base_revision` or the destination's last accepted revision;
divergent edits return HTTP 409. Memory carries its own revision and base
revision. A destination memory update is accepted only when its current digest
matches that base or its last accepted revision. A transcript must share a common
prefix to append. Turns are deduplicated by role, turn index, timestamp and
content; conflicting content at an existing turn index returns HTTP 409.
Replaying an unchanged bundle is idempotent.

## Included data

The bundle carries the shared character name, bot name, personality, backstory,
gender, species and identity core; the existing cumulative `AgentMemory`
summary; and `Conversation` values plus `ConversationTurn` records. Conversation
keys, session IDs, turn roles, timestamps and message speaker names stay with
their source conversations. Message JSON keeps display text and mood fields.

The bundle does not carry model/provider settings, tool enablement, trusted
system-bot flags, service credentials, API tokens, Discord server/channel
configuration or per-room `capsize-persona` records. UwUChat and Discord use
the capsize-memory backend, but their current persona identifiers differ:
UwUChat memory tools derive `uwuchat-{account_id}-{chatbot_id}`, while the
Discord gateway defaults to `jarvis` unless configured otherwise. This bundle
does not map those identities or migrate the separate persona/room/fact data.
Room-specific names, rules, tools and privacy markings remain under their
existing platform configuration.

Import uses an allowlist of character fields. It cannot enable tools or grant
trusted flags. Extra envelope fields are rejected; unsupported fields in
conversation message dictionaries are dropped. An import can only touch rows
in the authenticated account's tenant. The bundle contains decrypted user data
and should be kept private and transferred only through a trusted channel.

## Explicit signed instance sync

The API signs snapshots with an Ed25519 instance key stored under
`AIRUNNER_BASE_PATH/uwuchat-portable-sync/instance-ed25519.key` with mode
`0600`. The public key is available from authenticated
`GET /api/v1/uwuchat/portable/instance-key`. An owner-authenticated
`GET /characters/{portable_id}/signed-bundle` signs a digest over the complete
canonical bundle, including memory and conversation history. The destination's
`POST /import-signed` accepts the signature only when its operator has
installed that public key in `trusted-peers.json`. A key inside an uploaded
file does not create a trust entry.

Pin a key with `python -m projects.uwuchat.server.portable.sync_cli trust
--origin ORIGIN --key-file instance-key.json`. The file is the JSON response
from the authenticated instance-key endpoint. Run this in the destination
instance environment so it uses that installation's `AIRUNNER_BASE_PATH`.
Changing this owner-managed registry changes which instance keys can sign
imports.

An owner can run one client-side pull/apply operation with
`python -m projects.uwuchat.server.portable.sync_cli sync --source-origin
ORIGIN --source-token-file SOURCE_TOKEN --destination-origin ORIGIN
--destination-token-file DESTINATION_TOKEN --portable-id PORTABLE_ID`. Each
token file uses the origin-bound JSON format written by `uwuchat-mcp-login`
(`origin` and `access_token`) and must be owned by the current user with mode
`0600`. The source origin/key pair must also be pinned in the sync client's
registry; the destination server must
independently have the source key pinned. The command verifies the key and
whole-bundle signature before sending the snapshot. It follows no redirects,
uses TLS for non-loopback origins, permits HTTP only on loopback, and limits
response and signed-import request bodies to 20 MiB. No server performs
outbound peer requests or background connections. HTTP 409 remains a conflict
and is not resolved automatically.

The signature attests that the trusted instance key signed the full snapshot;
it does not cryptographically identify the source account. Fetching requires
the source account's bearer token; applying requires a separate destination
account token. The destination owner chooses when to run the import. A
self-hosted installation can remain the authoritative home node for its owner
and several clients.

This is manually initiated paired-instance transfer. It does not provide peer
discovery, continuous federation, automatic multi-master sync, ActivityPub,
room-memory migration or automatic conflict resolution.
