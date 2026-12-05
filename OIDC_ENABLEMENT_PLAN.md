# UwUChat OIDC enablement plan

Status: code-derived plan only. No live service, DNS, proxy, account, or
secret was changed for this plan. The live observations cited below were
recorded on 2026-11-01 and must be rechecked before any operational change.

## Owner decisions and scope

- The owner confirmed that “SAM” means the registered government grant
  agency. It is not an identity provider and has no software integration
  requirement here.
- The owner asked to use the GitHub OIDC configuration they remember. The
  inspected AIRunner workflows do not configure `id-token: write` or use a
  GitHub OIDC token. GitHub Actions OIDC is a CI workload identity; it does
  not authenticate UwUChat users to Capsize Identity. This repository check
  says nothing about OIDC settings in other repositories or GitHub
  organization settings.
- Owner decision, 2026-11-01: enable both the web app and desktop companion.
  Their redirects are separate registrations; the web callback must match its
  deployed HTTPS origin, while the desktop companion uses its loopback callback.

## What the code currently expects

### UwUChat web client and API

`server/capsize_identity/routes.py` returns the public client config from
`GET /api/v1/auth/capsize/config`. It reports `enabled` only when both
`CAPSIZE_OIDC_ISSUER` and `CAPSIZE_OIDC_JWKS_URL` are set, returns the
configured issuer and audience, and fixes the web client ID to
`uwuchat-web`. The audience defaults to `capsize-service`.

`client/auth/capsizeOidc.ts` performs OIDC discovery from the configured
issuer, requires the discovery issuer to match exactly, and requires the
authorization, token, and JWKS endpoints to share the issuer's origin. It
uses Authorization Code with PKCE S256, `state`, and `nonce`; it has no
client secret. The callback is the current web origin plus
`/auth/capsize/callback`. Login requests `openid profile uwuchat:chat`; link
requests `openid profile uwuchat:link`.

`server/capsize_identity/token_verifier.py` verifies the returned access
token using the statically configured `CAPSIZE_OIDC_JWKS_URL`. It requires
`CAPSIZE_OIDC_ISSUER` and the JWKS URL, defaults the audience to
`capsize-service`, and returns 503 when issuer/JWKS configuration is
missing. It accepts only RS256 `at+jwt` tokens with the configured issuer,
audience, required claims, and endpoint scope.

`deploy/oidc-clients.json` currently registers these loopback redirects:

| Client | Registered redirect in the file | Use |
| --- | --- | --- |
| `uwuchat-web` | `http://127.0.0.1:18080/auth/capsize/callback` | Local compose UI only. The packaged Local Node default is `http://127.0.0.1:8188`; production registration must allow its callback too if Local Node OIDC is enabled. |
| `uwuchat-desktop` | `http://127.0.0.1:18763/callback` | Desktop companion callback used by its code. |

`local_node/config.py` and `local_node/README.md` set the packaged Local Node
default origin to `http://127.0.0.1:8188`. Since the web client derives its
redirect URI from `window.location.origin`, the production web client must
also register
`http://127.0.0.1:8188/auth/capsize/callback` for the default Local Node UI.
The Local Node port can be overridden, while the current identity provider
matches redirect URIs exactly; OIDC on a non-default port is not covered by
the current registration design.

`desktop_companion/src/uwuchat_companion/oidc_flow.py` fixes the desktop
client ID, callback, and audience to `uwuchat-desktop`,
`http://127.0.0.1:18763/callback`, and `capsize-service`. The app accepts
`--oidc-issuer`; absent an override, `desktop_companion/src/uwuchat_companion/app.py`
uses the API origin. The web and desktop flows are distinct registrations
and should not be conflated.

### Capsize Identity issuer

The inspected issuer source is
`/home/joe/Projects/capsize-platform/services/capsize-identity/src/capsize_identity/`.
Its production settings require an HTTPS `CAPSIZE_OIDC_ISSUER` that matches
`CAPSIZE_PUBLIC_BASE_URL`, a valid `CAPSIZE_OIDC_CLIENTS_FILE`, and an
existing `CAPSIZE_OIDC_PRIVATE_KEY_PATH`. The production gate also requires
explicit SMTP/public-origin settings and a valid existing JWT secret. The
issuer supports public clients with PKCE S256 and no client secret.

The UwUChat deploy compose sets the API's issuer, JWKS URL, and audience
and builds the identity service with its local Dockerfile. These are
development/local-compose values; they are not proof that the live API or
issuer has the same values.

## Recorded live evidence and its limits

Fresh public probe on 2026-11-01 at 17:40 UTC: a request to
`https://wxrq.org/.well-known/openid-configuration` returned HTTP 308 to
`https://www.wxrq.org/.well-known/openid-configuration`; the final response
was HTTP 200 with `Content-Type: text/html; charset=utf-8`, not OIDC discovery
JSON. This confirms the public discovery endpoint is still not available at
that address. It does not identify which proxy source or service should change.

A later read-only probe on 2026-11-01 at 18:36 UTC from this workstation
received HTTP 403 for both `wxrq.org` and `www.wxrq.org`. This response does
not establish that either origin itself returned the denial; the current
network path may be responsible. Current public issuer state therefore could
not be confirmed during this pass.

Follow-up read-only probes on 2026-11-01 at about 18:51 UTC returned HTTP 200
HTML for both `https://uwuchat.com/` and `https://www.uwuchat.com/`, with no
redirect from either hostname. The site metadata in `client/meta.json` names
`https://uwuchat.com`, but the live hosts do not establish it as the only
canonical hostname. Both hostnames' `/.well-known/openid-configuration`
paths returned HTML, not discovery JSON. Both
`/api/v1/auth/capsize/config` paths returned HTTP 401, which differs from the
public config route in this checkout. These observations support registering
both exact web callback URIs if the deployed app continues to serve both
hostnames:

- `https://uwuchat.com/auth/capsize/callback`
- `https://www.uwuchat.com/auth/capsize/callback`

They do not confirm the deployed client configuration, the actual issuer, or
which hostname the owner intends to promote as canonical.

The related Capsize Identity runbook recommends `https://wxrq.org` as the
issuer to preserve the existing federated account domain. A follow-up probe at
18:58 UTC redirected its discovery path to `www.wxrq.org`, which returned HTTP
200 with HTML. This is the documented target, not a verified live issuer.

The read-only W19 inspection in `/tmp/w19_identity_execution.md` recorded
that the live `capsize-identity` container was healthy but ran an image
without OIDC modules; its environment had no `CAPSIZE_OIDC_*` names, no
OIDC signing key or clients file existed at the inspected deploy paths, and
the live Caddyfile had no OIDC/identity proxy routes. At that time, public
discovery redirected from `wxrq.org` to the `www.wxrq.org` SPA, where it
returned HTML rather than discovery JSON. The W19 runbook was explicitly
marked unsafe to execute verbatim because its compose path, environment
names, database file, volume/network assumptions, proxy paths, and disk
staging assumptions did not match the live box.

`/tmp/w21_identity_smoke.md` later records a successful local build of the
current issuer code using `Dockerfile.local`, followed by a boot against a
copy of the dated identity database. The copy passed an additive schema
check, and local probes exercised discovery, JWKS, WebFinger, and rejection
of unknown clients and attacker redirect URIs. It did **not** perform a
real account sign-in or change production. Its backup copy and old image
were not the current live database/image, so this is a local compatibility
proof, not deployment proof.

The repository's `W21_FROZEN_BUNDLE.md` concerns the Local Node bundle and
does not demonstrate end-user OIDC sign-in. Its reported bundle tests must
not be described as OIDC tests.

## Safe execution sequence after the plan is approved

1. **Register both client surfaces.** The web client constructs its callback
   from `window.location.origin`. Current probes show both production
   hostnames serve the app without redirecting to one another, so register
   both exact HTTPS web callbacks above if both remain supported. Register
   `http://127.0.0.1:8188/auth/capsize/callback` for the packaged Local Node's
   default web UI. The checked-in `127.0.0.1:18080` redirect is for local
   compose. For desktop, confirm that the shipped companion still binds the
   callback shown in `oidc_flow.py`; register only
   `http://127.0.0.1:18763/callback`. The owner selected both `uwuchat-web`
   and `uwuchat-desktop`.
2. **Recheck current state read-only.** Confirm the live issuer image,
   `CAPSIZE_*` variable names/presence (never values), database path and
   volume, edge proxy source, and free space. The W19 observations are
   dated evidence, not a current guarantee.
3. **Prepare the issuer release on the workstation.** Confirm the exact
   capsize-platform revision and private dependency inputs. Build from the
   current reviewed source, then verify the image contains OIDC modules and
   the production configuration gate. Repeat the W21 database-copy smoke
   check against a fresh, protected copy of the live database before
   shipping the image.
4. **Prepare a protected OIDC configuration.** Create an operator signing
   key and clients file outside source control; set restrictive ownership
   and modes; mount them read-only. Configure direct container names,
   including `CAPSIZE_OIDC_ISSUER`, `CAPSIZE_OIDC_CLIENTS_FILE`,
   `CAPSIZE_OIDC_PRIVATE_KEY_PATH`, `CAPSIZE_OIDC_AUDIENCE`, and
   `CAPSIZE_OIDC_KEY_ID`. Preserve the existing database URL, project/volume
   identity, JWT secret, and SMTP values. Do not apply the unrelated repo
   `docker-compose.hetzner.yml` to the live host.
5. **Update the durable proxy source.** Make the OIDC routes reach the
   issuer on the intended host only. The W19 observation found that
   `wxrq.org` shares a Caddy site block with `radio.capsize.online`, and
   that the Caddy section is generated. Confirm whether federation and
   account routes are retired or must also be restored before adding them;
   do not expose the whole issuer API or `/health` by assumption. Edit the
   source that regenerates the managed block, not only the generated file.
6. **Stage and verify before switching traffic.** Validate the identity
   production gate, discovery issuer/endpoints, JWKS key and `kid`, exact
   redirect matching, PKCE S256, requested scopes, and host separation.
   Confirm WebFinger behavior separately if federation routes are in scope.
   Do not use a real owner's password in an agent-driven smoke test.
7. **Deploy only after the live preflight passes.** Back up the actual live
   compose file, env file, database, and proxy config; stage large image
   transfers on the data volume, not the root filesystem; deploy the pinned
   image and validated proxy config; keep the rollback image and backups.
   Record actual image digest and check results. No step here authorizes
   publishing a release or changing unrelated hosts.
8. **Complete end-to-end verification with the owner.** On the actual web
   or desktop client, complete one sign-in and verify the resulting account
   link and scopes. W21 did not perform this check. Keep this row open until
   the intended real client has been exercised.

## Blockers before live enablement

- The owner selected both the web app and desktop companion. Current probes
  support the two web callbacks listed above; the live issuer's client
  registration is not available to inspect. Recheck the shipped desktop
  companion's loopback callback before registration.
- The recorded W19/W21 operational observations need a fresh read-only
  preflight before any change.
- The W19 inspection found a shared/generated Caddy block and unresolved
  scope for federation/account routes. The route owner must confirm whether
  those paths are intentionally retired or required for sign-in/registration.
- The checked-in `deploy/oidc-clients.json` is loopback-only. No production
  client registration file was found in this checkout. The latest probes
  returned HTML at the candidate discovery endpoints and HTTP 401 from the
  UwUChat OIDC config API, so live issuer settings remain unconfirmed.
- Local Node permits a custom port, but the issuer matches redirect URIs
  exactly. The checked-in default is 8188; OIDC on an overridden port needs
  a separately registered URI or a future fixed-callback design.
- W21 tested only a dated database copy and did not test a real UwUChat
  sign-in. End-to-end verification remains outstanding.
- The previously requested “seven-item dry-run list” was not present in
  the reviewed UwUChat implementation, OIDC config, W19 checklist, or W21
  evidence. The W19 checklist instead records 18 mismatches and eight
  unresolved decisions; these are different records.

## Evidence reviewed

- `server/capsize_identity/routes.py`
- `server/capsize_identity/token_verifier.py`
- `client/auth/capsizeOidc.ts`
- `client/App.tsx` (callback route)
- `deploy/oidc-clients.json`
- `deploy/capsize-service.compose.yml`
- `desktop_companion/src/uwuchat_companion/app.py`
- `desktop_companion/src/uwuchat_companion/oidc_flow.py`
- `desktop_companion/RELEASE_ACCEPTANCE.md`
- `/home/joe/Projects/capsize-platform/services/capsize-identity/src/capsize_identity/settings.py`
- `/tmp/w19_identity_execution.md` (local operational evidence)
- `/tmp/w21_identity_smoke.md` (local smoke evidence)
- `/home/joe/Projects/capsize-platform/services/capsize-identity/docs/uwuchat-oidc-runbook.md` (intended issuer and client setup recommendation)
- `.github/workflows/` search for GitHub OIDC permissions/configuration
