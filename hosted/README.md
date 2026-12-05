# UwUChat hosted profile (`projects/uwuchat_hosted/`)

Hosted-only UwUChat surface, kept out of the Local Node build.
One Apache-2.0 codebase; this directory is the hosted-profile
extension of it, not a separate product or a separate license.

## What's here

Server (`server/`), enabled per-deployment through the engine's
existing extension loader — no new plugin API:

- `quota_service.py` / `quota_routes.py` / `quota_messages.py` —
  reporting-only usage quota (`GET /api/v1/usage/quota`).
- `code_credits_service.py` / `code_credits_routes.py` /
  `code_credits_reconciler.py` / `models/code_credit_transaction.py` —
  real-dollar prepaid balance (`/api/v1/uwuchat/code-credits`).
- `capsize_identity/` — optional hosted identity issuance
  (`/api/v1/auth/capsize`).

Client (`client/`) — hosted-profile panels the local client never
imports: `useQuota`, `UsageMeter`/`UsageBar`, `AccountSection`,
and the admin cost/pricing panels. They read shared local
components through relative `../../../uwuchat/client/...`
imports; the dependency runs hosted → local, never the reverse.

## Enabling

Add `projects.uwuchat_hosted.config` to `AIRUNNER_EXTENSIONS`
(after `projects.uwuchat.config`) on a hosted deployment. The
Local Node default (`extensions.auth.config`,
`projects.uwuchat.config` in
`projects/uwuchat/local_node/environment.py`) is unchanged, so
the node ships without these routers. Framework lookups for
`quota_service` / `quota_messages` fall back to any loaded
extension providing `server.<suffix>` when the active project
has no such module.

## Deliberately not moved

- `Account.code_credits_usd` stays on the shared `accounts`
  table (`extensions/auth/server/models.py`); engine Alembic
  revision `07bdf7773f84` already creates the column and the
  ledger table idempotently (probe-before-DDL). Re-authoring
  either would break existing prod data, so no new migration
  was written for this split.
- Identity models (`capsize_account_identity`,
  `client_key_envelope`, `companion_persona_link`) stay in
  `projects/uwuchat/server/models/` — shared product tables,
  not hosted-only.
- `projects/uwuchat/server/routes/code_credits_rpc.py` stays in
  place (loaded as a side effect of the hosted router import)
  with its two imports repointed here.
