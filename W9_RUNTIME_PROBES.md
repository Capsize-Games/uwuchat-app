# W9 runtime probes — U1/U5/U6/U8/U9/U12 + pricing re-verify

READ-ONLY. No repo file modified (`git status --porcelain --
projects/uwuchat/client client` empty after all probes). Only this
file written. Sources: `W8_PACKAGING_READINESS.md` §2,
`D1_CONTRACT_DIFF.md` §7. Repo: `/home/joe/Projects/airunner`.
Rig: live compose stack (`airunner-server-1`, `127.0.0.1:8080`, boot
`airunner-server --host 0.0.0.0 --port 8080` + daemon subprocess);
in-process execution inside the server container via
`docker compose exec -T -e PYTHONPATH=/app/server/src:/app:/opt/ext-deps
server python - < /tmp/w9_rpc_probe.py` (same factory, same container
env as the live process). No account credentials were available, so
no authenticated live-socket probe was run; where that matters it is
named per-U. Every body cited was opened, not search-inferred.

## Pricing-health RPC 404 — CONFIRMED by execution (was inference)

Bodies opened: dispatcher `server/src/airunner_engine/api/routes/
events_rpc.py:124-175` (`_rpc_register` appends `(method, ^…$ regex,
params, func)`; `_dispatch_rpc` urlsplit → exact anchored match →
`{"status":404,"body":{"error":"Not found: …"}}` on miss); sole RPC
registration `…/token_usage_routes/_health_routes.py:19`
`@_rpc_register("GET", "/api/admin/token-usage/pricing-health")`
(note: no `/v1`); client `projects/uwuchat/client/components/admin/
PricingHealthTable.tsx:37-38` sends `request("GET",
"/api/v1/admin/pricing-health")` / `request("POST",
"/api/v1/admin/pricing-health/fix")`; `request()` is WS-RPC only
(`client/src/api/client-base.ts:1,50-63` → `rpcRequest`).
Executed (`_dispatch_rpc` against the real 150-entry registry):

```
DISPATCH GET /api/v1/admin/pricing-health -> {'status': 404, 'body': {'error': 'Not found: GET /api/v1/admin/pricing-health'}}
DISPATCH POST /api/v1/admin/pricing-health/fix -> {'status': 404, 'body': {'error': 'Not found: POST /api/v1/admin/pricing-health/fix'}}
DISPATCH GET /api/admin/token-usage/pricing-health -> {'status': 403, 'body': {'error': 'Superuser required'}}
DISPATCH GET /api/v1/health -> {'status': 200, 'body': {'status': 'healthy', 'service': 'airunner'}}
RPC-TOTAL: 150 ; only pricing pattern: GET ^/api/admin/token-usage/pricing-health$ _pricing_health
```

403 on the registry spelling proves the handler was reached (dummy
socket has no superuser). HTTP twin at client spelling exists in
source (`admin_health_routes.py:57,125`); live unauthenticated
`curl -si http://127.0.0.1:8080/api/v1/admin/pricing-health` →
`401 {"error":"Missing or invalid Authorization header"}` (auth
middleware precedes routing, so live unauth HTTP cannot separate
401-vs-404; the RPC verdict does not depend on it). Verdict: W8/D1
claim stands, now runtime-proved. Fix shape unchanged (P1 aliases).

## U1 — rooms catch-up + proactive-trigger — ANSWERED (dead on mainline, both sides; revived client-side only in worker worktrees)

Server side: no handler anywhere in the repo. Whole-tree search
(`server projects extensions packages client`, `*.py`) for
`proactive-trigger` / `/rooms/` → one hit, a past-tense comment:
`server/tests/test_tenant_isolation_matrix.py:6` "The
economy/rooms/UwU-DM subsystems this file used to cover". Executed
against the real dispatcher:

```
DISPATCH GET /api/v1/rooms/1/catch-up?since=2020-01-01T00:00:00Z -> {'status': 404, 'body': {'error': 'Not found: GET /api/v1/rooms/1/catch-up?since=2020-01-01T00:00:00Z'}}
DISPATCH POST /api/v1/llm/proactive-trigger -> {'status': 404, 'body': {'error': 'Not found: POST /api/v1/llm/proactive-trigger'}}
```

Client side (mainline tree): definitions opened —
`projects/uwuchat/client/hooks/useRoomCatchup.ts:26-32` (RPC GET
catch-up, `.catch(()=>{})`) and `…/client/api/proactive.ts:8-26`
(HTTP POST proactive-trigger). Caller search over the **whole repo**
(`grep -rn "useRoomCatchup\|forceProactiveMessage" .`): mainline has
zero callers; there is not even a `components/rooms/` directory.
**But** worker worktrees `.worktrees/w1|w2|w3|w4` (checked out from
`.git/worktrees/w1` etc.) contain live callers, opened:
`components/rooms/RoomView.tsx:5,20` `useRoomCatchup(room.id)` and
`components/chat/ChatView.tsx:804-810` `handleForceProactive` →
dynamic-import `forceProactiveMessage(chatbotId, accessToken)`.
Those worktrees have **no server handler either** (searched
`.worktrees/w1/{projects/uwuchat/server,server/src/…/api}` for
`rooms|proactive-trigger` → nothing). So: dead-code verdict holds
for mainline on both sides; in-flight worktree branches are
reviving the client calls against a still-nonexistent backend —
whoever lands them inherits the D-04 decision. STILL-OPEN residue:
whether **hosted prod** serves these from outside this repo cannot
be probed from this container (no prod access/credentials); for
this codebase the answer is definitive 404.

## U5 — `useBlueskyPosts` broken import — ANSWERED: CONFIRMED BROKEN by the client's own tsc

Tooling path: host has no Node (AGENTS.md); server container has
**no Node either** (`docker compose exec -T server sh -c 'which
node'` → `node: not found`; the task premise was wrong there).
Compose client profile is blocked by a missing override env file
(`local-auth.env not found`). Ran the stock image directly against
the in-tree `node_modules` (no install, no writes):
`docker run --rm -v "$PWD:/app" -w /app/projects/uwuchat/client
node:22-bookworm-slim sh -c "./node_modules/.bin/tsc --noEmit
--incremental false -p tsconfig.app.json"` → exit 2, incl.:

```
hooks/useBlueskyPosts.ts(2,10): error TS2724: '"../api/bluesky"' has no exported member named 'fetchBlueskyPosts'. Did you mean 'getBlueskyPosts'?
hooks/useBlueskyPosts.ts(21,37): error TS7006: Parameter 'result' implicitly has an 'any' type.
```

(102 `error TS` lines total in that tsconfig — pre-existing noise;
only these two are U5.) Code proof agrees: target opened in full
(85 lines, EOF) — exports only `connectBluesky:46`,
`getBlueskyStatus:60`, `getBlueskyPosts:69`, `disconnectBluesky:78`;
no alias below any window. The hook is also shape-wrong (passes a
`handle: string`, expects `BlueskyPost[]`; `getBlueskyPosts` takes
`userId: number`, returns `BlueskyPostsResponse`) and has **zero
callers** (grep `useBlueskyPosts` → definition only). F29 posts
coverage must not be claimed; delete or rewrite the hook.

## U6 — generated-image embedding, browser-side — ANSWERED: browser never fetches or embeds them at all

Server producer opened: `projects/uwuchat/server/tools/image_tools/
_store.py:88-100` builds the thread entry with `content` = caption
text only (`**Generated image** (WxH): {prompt}`) plus
`generated_image_id`/`generated_image_prompt` metadata. Route
opened: `generated_image_routes.py:48-56` `GET /{date}/{filename}`
`Depends(require_auth)` → FileResponse PNG, mounted
`/api/v1/uwuchat/images` (`route_specs.py:87-89`); live unauth
`curl …/api/v1/uwuchat/images/20240102/chat_probe.png` → 401 as
above. Browser consumers: search of `projects/uwuchat/client` +
`client/src` + `extensions` (`*.ts/tsx`) for `generated_image`,
`image_data_url`, `uwuchat/images` → **zero hits**. The thread
mapper opened (`hooks/useUwuThread.ts:40-70`) picks explicit fields
(`content`, mood, tool_events, headlesscode…) — `generated_image_id`
is dropped. So in the browser the user sees only the markdown
caption text; no `<img>`, no blob fetch, no 401 — the JWT-gated
route is simply never called by the web client. The **only**
embedder is the desktop companion (opened:
`desktop_companion/src/uwuchat_companion/generated_images.py:93-109`:
server-side Python `GET /api/v1/uwuchat/images/{id}` with
`Authorization: Bearer …`, PNG-magic + 15 MB bound → `data:` URL →
transcript `MessageRow.tsx:29-32`). Consequence: node statics/auth
is unaffected for the web client; web image *display* is a missing
feature, not an auth bug. Sub-residual: authenticated live 200 for
the route not captured (no JWT); handler + companion transport are
opened code, and W8 recorded the direct-call tests.

## U8 — email UI driver (F31) — ANSWERED: none, anywhere

F31 surface (D1): `POST/GET /api/v1/email/{connect,status,
disconnect,sync-progress,stats}/{uid}`. Caller search across
`client/src`, `projects/` (incl. `airunner-art`, `desktop_companion`,
`matrix-poc`), `extensions/*/client`, `packages` for
`/api/v1/email|email/connect|sync-progress` → only server code and
server tests (`test_bluesky_email_rpc_idor.py`,
`test_connection_routes_auth.py`). The in-process registry dump
confirms the RPC twins exist server-side (`_rpc_email_connect`
etc., 5 entries) with no client. Settings census: product sections
(Account, Integrations, Immersion, SocialLinks, … — full listing
read) contain no email-ingestion surface; `IntegrationsSection.tsx`
drives Bluesky only (opened grep: `getBlueskyStatus`/
`disconnectBluesky`, no email); `AccountSection.tsx:22-25` merely
displays `user.email`. Framework/extension "email" hits are account
auth forms (Login/Register/Verify), not F31 ingestion. Verdict:
**no client surface drives email routes**; node-absent email is
safe for every in-tree client, not just the product one.

## U9 — TTS-off first-frame — ANSWERED (executed): no greeting frame; one typed error frame, socket stays open

Route opened (`server/src/airunner_engine/api/routes/tts.py`,
mounted `/api/v1/tts` per `server_routes_specs.py:50-52`): on
connect (authenticated) it `accept()`s then blocks in
`receive_json` — **no server first frame at all** (`:143-154`).
Both browser clients match that: `onopen` just sets ready
(framework `client/src/features/tts/useTTSWebSocket.ts` opened;
product singleton `projects/uwuchat/client/api/chat.ts:136-160`).
There is **no `AIRUNNER_TTS_ON` check in the WS path** (flag default
`False`, `conf/settings.py:61` product / `default_settings.py:237`;
its only runtime read is the edge worker's
`_api_resolution.py:20`). TTS-off therefore surfaces through the
runtime registry. Executed the real handler in-process (registry
built by `create_app`, TTS runtime yields no audio in this
deployment):

```
await _handle_synthesize(ws, {"type":"synthesize","text":"probe"})
TTS-FIRST-FRAMES: [{'type': 'error', 'message': 'TTS runtime returned no audio'}]
```

Path: `_synthesize_speech:55` → envelope without `audio_b64` →
`tts_helpers.tts_response_audio:57-60` raises 502 with that detail
→ `_handle_synthesize:105-107` sends `{"type":"error",…}` and
returns to the receive loop (socket stays open; client rejects the
pending promise, product caller swallows as "TTS unavailable").
Variant if no TTS provider resolves at all: `tts_helpers.py:69-88`
→ `{"type":"error","message":"TTS runtime unavailable"}` (503
detail, same framing). ⇒ D-11 is satisfied as-is; never 404.
Two live-stack observations (no credentials):
`ws://127.0.0.1:8080/api/v1/tts/ws` tokenless →
`InvalidStatus: server rejected WebSocket connection: HTTP 403`
(rejected before the handler's own `close(4001)` at `tts.py:139`);
`/api/v1/events` tokenless → open then
`4401 Authentication required`. Notable: the **product** TTS
singleton builds its URL with no `?token=` (`api/chat.ts:136`,
unlike the framework hook's `wsTokenSuffix()`), so the product
client as shipped takes the 403 path — in-browser TTS cannot
authenticate today. STILL-OPEN residue: the exact first error frame
on the *live daemon-backed* process with a real JWT (may be the
"returned no audio" or "unavailable" variant depending on what the
daemon registers); needs one authenticated synthesize probe.

## U12 — future social client surface — ANSWERED for the present; future browser builds STILL-OPEN by definition

Present surface census (`/api/social` across both repos):
- Browser clients: **none**. Product + framework + extensions
  (`*.ts/tsx`) → only `SocialLinksDisplay` (profile link rendering,
  no API call) and `CapsizeIdentityPanel.tsx` (imports identity
  status types from `api/capsize`; no `/api/social` call).
- Desktop companion: **live client already**. Opened:
  `api_service.py:91-95` registers `social_list/social_create/
  social_delete`; `:154-178` calls `{UWUCHAT_BASE_URL}/api/social/
  connections[/{bluesky|discord}[/{id}]]` with Capsize OAuth scopes
  `social:read`/`social:write`; driven by
  `social_connections_view.py` (Qt "Native owner controls for
  social connection metadata and credentials", opened head).
- Server: sibling repo `capsize-social` (read-only peek) serves it:
  `capsize_social/routers/account_connections.py:16` +
  `account_actions.py:13` prefix `/api/social/connections`,
  `nostr_link.py:22` `/api/social/nostr-link`, with its own test
  suite hitting those paths. It is a standalone FastAPI service
  (its `AGENTS.md`), not mounted by the airunner server.
So D1 §7.12's "no `/api/social/*` in current client" is true only
for the *browser* client; the companion already depends on the
sidecar contract. Packaging implication: the node does not need to
serve `/api/social/*` for the web UI, but the companion's social
view will fail against a node origin unless the sidecar is
reachable at `UWUCHAT_BASE_URL`. Future *browser* adoption remains
unknowable — P13 drift gate stays the standing answer (STILL-OPEN,
missing condition: a future client build naming the paths).

## Verdict summary

| Item | Verdict | Decisive evidence |
|---|---|---|
| Pricing-health RPC 404 | CONFIRMED | executed `_dispatch_rpc`: client spellings 404, registry spelling 403 |
| U1 rooms/proactive | ANSWERED (mainline dead both sides; worktrees revive client only) | executed 404s; zero mainline callers; w1 RoomView/ChatView opened |
| U5 useBlueskyPosts | ANSWERED broken | tsc `TS2724` verbatim; full target opened; zero callers |
| U6 image embedding | ANSWERED (browser: none; caption only) | zero browser consumers; companion Bearer-fetch opened |
| U8 email UI driver | ANSWERED none | repo-wide caller search: server tests only |
| U9 TTS-off first frame | ANSWERED | executed handler: `{"type":"error","message":"TTS runtime returned no audio"}`, socket open; live tokenless = HTTP 403 |
| U12 social surface | ANSWERED present / future-browser STILL-OPEN | companion live client + capsize-social routers opened |

Residual runtime conditions still missing: (a) hosted-prod U1
outside-tree check (needs prod access); (b) one authenticated live
TTS synthesize + one authenticated live image GET (need any valid
account JWT on the compose stack). Nothing else above depends on
inference.

