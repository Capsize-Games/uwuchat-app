# W13 — Client rebuild, browser QA, and F03–F37 node census

Repo: `/home/joe/Projects/airunner` at `4aefa3fee` (clean at
start; all W13 changes left uncommitted). Date: 2026-11-01.
Inputs: `AGENTS.md`, `D1_CONTRACT_DIFF.md` (F01–F37),
`W9_RUNTIME_PROBES.md`. Node:
`projects/uwuchat/local_node`, SQLite, single-tenant,
offline gate on.

Classification vocabulary (D1 families):

- **WORKS** — the client's own call spelling (transport, path,
  body shape) answers with the expected status and body shape.
  Status and shape are quoted.
- **HOSTED-DISABLED-CLEAN** — a typed disabled/offline/
  not-connected answer; no hang, no 500.
- **BROKEN** — 500, hang, or a body the client cannot use.
  The answer is quoted.
- **UNPROBED** — not executed; the missing precondition is
  named.

## 1. Client rebuild (`projects/uwuchat/client/dist`)

Stale state: `dist/index.html` dated 2026-10-04
(sha256 `479e56592fd145da…`), main chunk
`index-BUy7syzQ.js` (sha256 `ab7c4aac909b1b4e…`), while
client sources changed through 2026-11-01 (`d5311acf2`,
`a2a67e4ef`, `1b1001a3b`, `4118db50d`).

Build pattern (repo's own; the node:22 container form W9
recorded, `package.json` script `build` = `tsc -b && vite
build`):

```
docker run --rm -v /home/joe/Projects/airunner:/app \
  -w /app/projects/uwuchat/client node:22-bookworm-slim \
  sh -c "npm run build"        # exit 2 (tsc -b)
docker run --rm -v /home/joe/Projects/airunner:/app \
  -w /app/projects/uwuchat/client node:22-bookworm-slim \
  sh -c "npx vite build"       # exit 0, built in 2.76s
```

`tsc -b` blocks the build: exactly **100 `error TS` lines**
(Appendix A). Every one of them fails `tsc -b`; there is no
subset to fix that unblocks it. They are pre-existing: the
count matches Wave 10's 100, and blame on the launch-adjacent
files shows the errors predate the launch work
(`api/chat.ts` unused imports from June; `MessageBubble.tsx`
`position` errors from `583045fbeb`, August). No error is in
a file the launch commits created (`generatedImages.ts`,
`GeneratedImage.tsx` — zero errors). Per instructions they
are listed, not fixed, and nothing was suppressed.
`vite build` alone succeeds (exit 0).

Freshness proof after the rebuild:

- `dist/index.html` sha256 `b7af9affaf38f76e…`, mtime
  2026-11-01 02:06; main chunk `index-eus3RIzX.js` sha256
  `224b0daf1105524f…` (1,716,063 bytes).
- Wave-10/11 TTS token fix present in the bundle: the stale
  chunk had ``api/v1/tts/ws` `` (bare, no token); the new
  chunk has ``api/v1/tts/ws${E()}`` — `ttsWsUrl()` calling
  `wsTokenSuffix()` (`api/chat.ts:132-137`). The generated-
  image work is also present (`generated_image_id` ×2,
  `uwuchat/images` fetch path).

`dist/` is not tracked by git (`git ls-files` empty); the
rebuild changes no tracked file.

## 2. Boot and browser-level QA

Boot (fresh data dir, ephemeral loopback port, container):

```
docker run -d --name w13-node --network host \
  --entrypoint python \
  -e PYTHONPATH=/app/server/src:/app:/opt/ext-deps \
  -v /home/joe/Projects/airunner/projects:/app/projects \
  -v /home/joe/Projects/airunner/server:/app/server \
  -v /home/joe/Projects/airunner/extensions:/app/extensions \
  -v airunner_airunner_ext_deps:/opt/ext-deps \
  uwuchat-server:local -m projects.uwuchat.local_node \
  --data-dir /tmp/w13-data2 --port 18188 \
  --static-dir /app/projects/uwuchat/client/dist
```

Minimal-extension boot is how this ran: the image sets no
`AIRUNNER_EXTENSIONS` (equivalent to `env -u
AIRUNNER_EXTENSIONS`), so the node default applies
(`extensions.auth.config,projects.uwuchat.config`,
`local_node/environment.py`). Evidence: auth + product
routes answer throughout §3, and
`GET /api/v1/fastsearch/status` returns JSON
`404 {"detail":"Not Found"}` — the FastSearch extension is
not in the default list. `GET /api/v1/health` →
`200 {"status":"healthy","version":"5.0.0",…}`.

Browser: real Chromium is present (Playwright 1.60 in
`airunner/node_modules`, Chrome for Testing 153.0.8010.12 in
`~/.cache/ms-playwright/chromium-1243`), so the node was
driven in a real browser (`/tmp/w13_browser.mjs`):

- `GET /` loads the landing page (title
  `uwuchat.com — The AI that actually remembers you`);
  screenshot `/tmp/w13_shot_landing.png`.
- Deep link `GET /register` initially returned JSON
  `404 {"detail":"Not Found"}` (screenshot
  `/tmp/w13_shot_register.png`, first run). Static assets
  all returned 200 (`/assets/*.js|css`,
  `/manifest.webmanifest`, `/service-worker.js`, icons);
  only client routes 404'd. Fixed in §4 (SPA fallback);
  after the fix `/register`, `/login`, `/settings` return
  `200 text/html` and unknown `/api/…` stays JSON
  (401 unauthenticated / 404 authenticated, never HTML).
- Registration through the actual UI: four agreement
  checkboxes → Next → email form → submit. Landed
  authenticated at `/` (localStorage keys include
  `airunner_access_token`, `airunner_refresh_token`), chat
  shell plus first-run setup step rendered (screenshots
  `/tmp/w13_shot_form.png`, `/tmp/w13_shot_after.png`).
  Console errors: none. Failed requests: none.

## 3. F03–F37 census on the booted node

Executed with `/tmp/w13_census.py` (49 probes) plus
fresh-socket re-probes (`/tmp/w13_reprobe.py`,
`/tmp/w13_verify_fixes.py`, `/tmp/w13_recovery.py`) against
`http://127.0.0.1:18188`, account registered through
`POST /api/v1/auth/register` (201). RPC = WS-RPC frame on
`/api/v1/events?token=` after the `bootstrap` push (F02
fields present: `application_settings`, `chatbots`,
`language_settings`, `project_setting`). Slow calls were
re-probed on fresh sockets: the events socket serializes
RPCs, so first-pass timeouts behind F05 were cascade
artifacts (F10/F11 then answered in ≤0.1s).

| Family | Call (client spelling) | Observed status + shape | Class |
|---|---|---|---|
| F03 | WS `/api/v1/llm/stream?token=`, send `{type:"chat",messages:[…],conversation_id,chatbot_id}` | 0 frames in 40s; server log `LLM API: Signal emitted` then on client close `RuntimeError: Unexpected ASGI message 'websocket.send'…`. No error frame. | **BROKEN** (hang; no LLM runtime answers the local-generation signal on the node) |
| F04 | RPC `POST /api/v1/llm/conversations`; `GET …/conversations?limit=50`; `GET /api/v1/llm/thread?chatbot_id=1`; `GET /api/v1/llm/chatbot-session?chatbot_id=1` | 200 `{conversation:{id:1,…},conversation_id:1,messages:[]}`; 200 `{conversations:[…]}`; 200 `{messages:[],total:0,…}`; 200 `{conversation_id:1,session_id:1}` | **WORKS** |
| F05a | RPC `POST /api/v1/llm/uwu-greeting` `{chatbot_id,greeting}` | 200 `{"ok":true}` (D-02 alias live) | **WORKS** |
| F05b | RPC `POST /api/v1/llm/generate-character` (client attrs); `POST /api/v1/llm/generate-uwu-identity` | 500 `{"error":"Internal server error"}` after 120.01s (fresh socket). Server raises `HTTPException 504 "Response is taking longer than expected…"` (`llm_runtime.py:177`), which the RPC layer maps to 500. | **BROKEN** (120s, wrong status; root cause is the same missing LLM runtime as F03) |
| F05c | RPC `POST /api/v1/llm/create-random-chatbot` | Ack: 200 `{"chatbot_id":3,"creation_status":"generating"}` in 0.02s. Completion: job log `generate_random_chatbot_task failed: OPENROUTER_API_KEY is not configured` and `Error -2 connecting to airunner-redis:6379`. A placeholder row (`New Friend …`) is created; generation never completes. | Ack **WORKS**; completion **BROKEN** |
| F06 | RPC `GET /api/v1/llm/models`; `GET /api/v1/llm/settings-presets`; `GET /api/v1/art/bootstrap` | 200 `{"models":[],"selected":null,"default":"meta/muse-spark-1.3-contributor"}`; 200 `{"presets":[]}`; 200 `{"models":[{"name":"Qwen3.5-9B","category":"llm",…},…]}` | **WORKS** (empty model list is the node's real state) |
| F07 | RPC `GET /api/v1/daemon/hardware` | 200 `{total_vram_gb:0.0,total_ram_gb:31.27,…,cpu_count:16,platform:"Linux",num_gpus:0}` | **WORKS** |
| F08 | RPC `GET …/resources/User/singleton?create_if_missing=true`; `POST …/resources/Chatbot`; `POST …/resources/Chatbot/query` | 200 `{record:{id:1,…}}`; 200 `{record:{id:1,name:"w13-…",botname:"W13 Probe",creation_status:"ready",…}}`; 200 `{records:[…]}` | **WORKS** |
| F09 | RPC `GET/PUT /api/v1/settings/privacy` | Before fix: GET 200 `{"services":{}}` (exception swallowed), PUT 500 — `ImportError: cannot import name 'PrivacySetting'`; no such model exists. After fix (§4): GET 200 with all 8 services (`huggingface…muse`), all `false` under the offline gate; PUT 200 and persists (`config/settings.ini: allow_openmeteo = true` in the data dir; reads stay `false` while the gate is on, because `is_service_allowed` is gate-first). | **WORKS** (fixed) |
| F10 | RPC `POST /api/v1/user/profile-image` `{type:"avatar",image:<1×1 PNG b64>}` | 200 `{"avatar_image":"<same base64>"}` in 0.02s (fresh socket) | **WORKS** |
| F11 | RPC `POST /api/v1/geocode/city` `{city:"Denver",country:"US"}`; RPC `GET /api/v1/weather` | Before fix: geocode 200 `{lat:39.7392364,lon:-104.984862,…}` in 0.1s — live Nominatim egress from an offline-gated node (`rpc_location.py` uses bare `requests`). After fix (§4): geocode 503 `{"error":"Geocoding unavailable offline"}` in 0.0s. Weather: 400 `{"error":"Location not set"}` with no user location; after setting lat/lon via F08, 503 `{"error":"Weather unavailable offline"}` (cache still served when present). | **HOSTED-DISABLED-CLEAN** (fixed; was egressing) |
| F12 | RPC `GET /api/v1/push/vapid-public-key`; `POST /api/v1/push/subscribe` (client body) | Key: 503 `{"error":"Push not configured"}`. Subscribe before fix: 500 — `sqlite3.OperationalError: no such table: push_subscriptions`. After fix (§4): 200 `{"subscribed":true}` (storage works; delivery still needs hosted VAPID keys, and the client never subscribes without a key). | Key **HOSTED-DISABLED-CLEAN**; subscribe **WORKS** (fixed) |
| F14 | HTTP `GET /api/v1/auth/capsize/config`; `GET …/capsize/identity/status`; `POST …/capsize/login` | 200 `{"enabled":false,"issuer":"","client_id":"uwuchat-web","audience":"capsize-service"}`; 200 `{"account_id":1,"linked":false,"encryption_available":true,"dek_unlocked":true}`; 503 `{"detail":"Capsize sign-in is unavailable"}` | **HOSTED-DISABLED-CLEAN** (exact D1 disabled shape) |
| F15 | HTTP recovery-key flow: `GET …/recovery-key/status` → `POST …/recovery-key` → `POST …/password-reset/recovery` → login | 200 `{enabled:false,created_at:null}` → 201 `{recovery_key,created_at}` → 200 token pair + fresh recovery key → login with new password 200; old password 401 `{"detail":"Invalid email or password"}` | **WORKS** (offline recovery story, end to end) |
| F17 | HTTP `GET /api/v1/auth/oauth/capabilities` | 200 `{"google":false,"twitch":false}` | **HOSTED-DISABLED-CLEAN** |
| F18 | RPC `GET /api/v1/chatbots/1/status`; `GET …/posts?limit=20`; `GET …/items`; `GET …/cards` | Status 200 `{is_online:true,offline_until:null,has_blocked_user:false,blocked_by_user:false}`. Posts/items/cards: RPC 404 `{"error":"Not found: GET /api/v1/chatbots/1/posts?limit=20"}` (same for items/cards). No handler exists in `ES/`/`US/` (whole-tree search); `Post` model exists with no route; items/cards have no model or handler. Identical on the hosted registry (W9 executed-dispatch method). | Status **WORKS**; posts/items/cards **BROKEN** (client calls with no server handler, both backends) |
| F19 | HTTP `GET /api/v1/uwuchat/portable/characters`; `GET …/{portable_id}/bundle` | 200 `{schema_version:1,characters:[{portable_id,chatbot_id:1,name,botname,updated_at}]}`; 200 `{format:"uwuchat.character",schema_version:1,revision:"40000ef0…",character:{…},memory:null,conversations:[…]}` | **WORKS** |
| F20 | RPC `GET /api/v1/uwuchat/calendar?…`, `…/journal?…`, `…/productivity` (client uses `request()` = RPC) | Before fix: RPC 404 each (`Not found: GET …`), while the HTTP twins answer 200 (`{"events":[]}`, `{"entries":[],"total":0}`, `{"goals":[],"tasks":[]}`) — the client only speaks RPC, so all three panels were dead on both backends. After fix (§4): RPC 200 with bodies identical to HTTP. | **WORKS** (fixed) |
| F21 | RPC `GET /api/v1/uwuchat/code-mode/1` | 403 `{"error":"Admin access required"}` for the registered owner (`is_superuser:false`). Clean, typed refusal. Positive path needs the D-07 owner-as-superuser seed, which the node does not yet do. | **UNPROBED** (precondition: superuser seed; negative path clean) |
| F22 | RPC `GET /api/v1/uwuchat/headlesscode/projects` | 200 `{"projects":[]}`. Session detail/message and live events need a running headlesscode dashboard (`127.0.0.1:4390`), which the node container does not have. | Projects **WORKS**; live sessions **UNPROBED** (precondition: local dashboard process) |
| F25 | HTTP `GET /api/v1/uwuchat/images/20261101/chat_00000000-….png` (valid name shape, missing file); invalid name `w13-missing.png` | 404 `{"detail":"Image not found"}`; 422 `{"detail":"Invalid generated image name"}`. Positive path needs a generated image on disk (art pipeline disabled/not run). Browser display goes through `generatedImages.ts` authed fetch (present in bundle, §1). | Negative paths **WORKS**; positive **UNPROBED** (precondition: a generated image) |
| F31 | RPC + HTTP `GET /api/v1/email/status/1` | 200 `{"connected":false,"status":"not_connected","email_address":null,"provider":null,…}` on both transports. No in-tree client drives F31 (W9 U8). | **HOSTED-DISABLED-CLEAN** |
| F34 | RPC `GET /api/v1/knowledge-base/documents`; `POST …/documents/index-all` `{force:false}` | 200 `{"documents":[]}`; 200 `{"status":"started"}` (empty corpus, SQLite). Search has no client call — it runs inside LLM RAG tools and needs an indexed corpus plus the local embedding model (e5 weights not staged in the node container). | List/index **WORKS** on SQLite; search **UNPROBED** (precondition: indexed documents + embedding model) |
| F37 | WS `/api/v1/tts/ws?token=` (new token suffix), send `{type:"synthesize",text,speed:1.0}` | First frame `{"type":"error","message":"TTS runtime returned no audio"}`, socket stays open — byte-identical to W9 U9's executed result, now reachable because the product client sends the token. | **HOSTED-DISABLED-CLEAN** |

Already-proven families were re-confirmed in passing, not
re-censused: F01 health (200, §2), F02 bootstrap (above),
F13 auth register/login/me (201/200, used by every probe),
F16 quota (`test_local_node_boot`).

## 4. Fixes made (small, gated, hosted-safe)

All changes are uncommitted. Hosted defaults are unchanged:
each fix is additive (new registrations, one corrected
store), node-only (schema creation), behind the existing
offline master gate, or behind `AIRUNNER_STATIC_DIR`
(unset on hosted, where the edge proxy serves the client).

1. **Missing SQLite tables (F12 500; also F18 posts
   storage).** `push_subscriptions`, `posts` and 9 more
   tables were absent on a fresh node (99 tables): their
   models are imported lazily inside handlers, after
   `ensure_full_schema` ran. `local_node/database.py` now
   walks the engine and product model packages before
   `create_all`. Fresh boot: 110 tables, both tables
   present. Node-only file; hosted (Alembic) untouched.
2. **F20 productivity over RPC.** New
   `projects/uwuchat/server/routes/productivity_rpc.py`
   registers `GET` calendar/journal/productivity on the
   WS-RPC transport the client actually uses, delegating
   to the existing HTTP route functions (identical
   bodies), registered via `UwuchatExtension.rpc_modules`
   (`projects/uwuchat/hooks/routes.py`). Same pattern as
   `code_mode_rpc`. Fixes hosted too.
3. **F09 privacy on the real store.**
   `rpc_privacy.py` imported a `PrivacySetting` model
   that does not exist (GET swallowed it into `{}`,
   PUT 500'd). Handlers now read/write the persisted
   consent store (`airunner_engine/downloads/policy.py`,
   `SERVICE_POLICY_KEYS`, `is_service_allowed`,
   `set_service_settings`), mapping client service names
   to `privacy/allow_<name>` keys. Hosted GET now reports
   real consent instead of `{}`; no default changes.
4. **F11 offline egress.** `rpc_location.py` (city +
   reverse) and `rpc_weather.py` (after the cache check)
   answer `503` typed offline bodies when
   `AIRUNNER_OFFLINE_MODE` is on, instead of calling
   Nominatim/Open-Meteo. Gate unset ⇒ byte-identical
   hosted behaviour (EGRESS F-5).
5. **SPA deep links.** `server_helpers.py` mounts
   `_SpaStaticFiles`: unmatched non-API paths fall back
   to `index.html`; unmatched `api/` paths keep their
   JSON 404 (an early D1-2 requirement). Only active
   when `AIRUNNER_STATIC_DIR` is set.

Durable coverage:
`projects/uwuchat/server/tests/test_local_node_census.py`
(8 tests, boot-style) covers the schema regression, SPA
fallback vs JSON 404, the WORKS RPC families (F04/F06/F07/
F08/F18-status/F22/F31/F34), F20 + greeting + F10, F09
round-trip with on-disk persistence, F12 subscribe, F11
offline refusals, F21's clean 403, F14/F17/F19/F25 over
HTTP, the full F15 flow, and F37's typed error frame.

## 5. Not fixed (recorded, with the blocking precondition)

- **F03 / F05 generation** — need a local LLM runtime
  (chat daemon) configured for the node; no model is
  staged and no provider key is set. Two secondary
  defects ride along: the stream never sends an error
  frame while waiting (F03), and the character
  generators' internal 504 surfaces as RPC 500 after
  120s (F05b). Both need the runtime/routing work
  (D1 F-3/F03 note), not a handler tweak.
- **F05c completion** — the random-chatbot job still
  hard-depends on Redis (event store) and OpenRouter;
  that is D1-6 scope.
- **F18 posts/items/cards** — no server handler exists
  on either backend; posts imply the lazy-generation
  feature behind the `Post` model, and items/cards have
  no server model at all. Product decision needed
  (implement vs retire the client calls, D-04 pattern).
- **F21 positive path** — needs the D-07 node seed
  decision (owner as superuser).
- **F22 live sessions, F25 positive, F34 search** —
  preconditions named in §3 (dashboard process,
  generated image, indexed corpus + embedding model).

## 6. Verification (verbatim)

```
docker compose exec -T -e PYTHONPATH=/app/server/src:/app:/opt/ext-deps \
  server python -m pytest \
  projects/uwuchat/server/tests/test_local_node_census.py \
  projects/uwuchat/server/tests/test_local_node_boot.py \
  projects/uwuchat/server/tests/test_local_node_config.py -q
# 37 passed

docker compose exec -T -e PYTHONPATH=/app/server/src:/app:/opt/ext-deps \
  server python -m pytest \
  server/tests/test_rpc_aliases.py \
  server/tests/test_client_rpc_contract.py \
  projects/uwuchat/server/tests/test_offline_gate_product.py \
  projects/uwuchat/server/tests/test_code_mode_rpc.py \
  server/src/airunner_engine/tests/unit/test_offline_master_gate.py \
  server/src/airunner_engine/tests/unit/test_extension_route_contributions.py \
  server/src/airunner_engine/tests/unit/test_rpc_handler_auth.py \
  server/src/airunner_engine/tests/unit/test_weather_service.py -q
# 80 passed

docker run --rm -v …:/app -w /app/projects/uwuchat/client \
  node:22-bookworm-slim sh -c "npx vitest run api/chat.test.ts \
  api/generatedImages.test.ts \
  components/chat/messages/GeneratedImage.test.tsx \
  hooks/useUwuThread.test.ts"
# 4 files, 18 passed (launch-touched client tests; W13
# changed no client source)
```

Live re-verification after the fixes ran on a second
fresh data dir (`/tmp/w13-data2`): F20 RPC 200s, F09
GET/PUT 200 with INI persistence, F12 subscribe 200,
F11 geocode/weather 503 offline, then the browser
registration in §2 against the same node.

Ruff (`ruff check`, repo container ruff 0.17.3) on all
touched Python files: 13 findings remain, every one
present identically on HEAD (verified by checking the
HEAD copies) except one `BLE001` in the new
`productivity_rpc._delegate` — the same broad-catch
envelope pattern every sibling RPC module uses
(`code_mode_rpc.py` carries 3 on HEAD). No new
suppressions were added anywhere.

## Appendix A — the 100 `tsc -b` errors blocking `npm run build`

Command: `docker run --rm -v …:/app -w
/app/projects/uwuchat/client node:22-bookworm-slim sh -c
"npm run build"` → exit 2, `grep -c "error TS"` = 100.
Any single error fails `tsc -b`, so the blocking set is
all 100 (sorted; paths relative to
`projects/uwuchat/client` unless `../../../`):

```
api/chat.ts(125,5): error TS6133: '_ttsReady' is declared but its value is never read.
api/chat.ts(2,10): error TS6133: 'BASE_URL' is declared but its value is never read.
api/chat.ts(220,10): error TS6133: '_ttsDisconnect' is declared but its value is never read.
api/chat.ts(2,42): error TS6133: 'Message' is declared but its value is never read.
api/headlesscode.ts(62,67): error TS2345: Argument of type 'HeadlesscodeProjectInput' is not assignable to parameter of type 'JsonObject'.
api/headlesscode.ts(72,5): error TS2345: Argument of type 'HeadlesscodeProjectInput' is not assignable to parameter of type 'JsonObject'.
../../../client/src/api/chat.ts(175,10): error TS6133: '_ttsDisconnect' is declared but its value is never read.
../../../client/src/api/chat.ts(2,10): error TS6133: 'BASE_URL' is declared but its value is never read.
../../../client/src/api/chat.ts(2,42): error TS6133: 'Message' is declared but its value is never read.
../../../client/src/api/chat.ts(80,5): error TS6133: '_ttsReady' is declared but its value is never read.
../../../client/src/api/client-base.ts(3,27): error TS6196: 'StreamChunk' is declared but never used.
../../../client/src/features/llm/useLLMWebSocket.ts(169,11): error TS2345: Argument of type '{ onChunk: ((chunk: StreamChunk) => void) | null; onDone: (() => void) | null; onError: ((msg: string) => void) | null; setError: React.Dispatch<React.SetStateAction<string | null>>; ... 7 more ...; onStreamReset: () => void; }' is not assignable to parameter of type 'WsMessageCallbacks'.
../../../client/src/features/llm/wsMessageHandler.ts(95,22): error TS2339: Property 'message' does not exist on type '{ type?: string | undefined; content?: string | undefined; done?: boolean | undefined; error?: string | undefined; mood?: string | undefined; emoji?: string | undefined; kaomoji?: string | undefined; call_chain_id?: string | undefined; status?: string | undefined; }'.
components/admin/ConversationFlow.tsx(33,41): error TS6133: 'last' is declared but its value is never read.
components/admin/DisputesPanel.tsx(67,33): error TS7006: Parameter 'd' implicitly has an 'any' type.
components/admin/DisputesPanel.tsx(8,3): error TS2305: Module '"../../../../../extensions/auth/client/admin-api"' has no exported member 'listDisputes'.
components/admin/DisputesPanel.tsx(9,8): error TS2305: Module '"../../../../../extensions/auth/client/admin-api"' has no exported member 'DisputeList'.
components/admin/MessageInspector.tsx(89,116): error TS2352: Conversion of type 'TurnData' to type 'Record<string, unknown>' may be a mistake because neither type sufficiently overlaps with the other. If this was intentional, convert the expression to 'unknown' first.
components/admin/MessageInspector.tsx(89,183): error TS2352: Conversion of type 'TurnData' to type 'Record<string, unknown>' may be a mistake because neither type sufficiently overlaps with the other. If this was intentional, convert the expression to 'unknown' first.
components/admin/MessageInspector.tsx(89,54): error TS2352: Conversion of type 'TurnData' to type 'Record<string, unknown>' may be a mistake because neither type sufficiently overlaps with the other. If this was intentional, convert the expression to 'unknown' first.
components/admin/PipelineCostPanel.tsx(21,54): error TS6133: 'chatbotId' is declared but its value is never read.
components/admin/PipelineStageControls.tsx(91,134): error TS2322: Type '{}' is not assignable to type 'string | number | readonly string[] | undefined'.
components/admin/PipelineStageControls.tsx(92,146): error TS2322: Type '{}' is not assignable to type 'string | number | readonly string[] | undefined'.
components/admin/PipelineStageControls.tsx(93,129): error TS2322: Type '{}' is not assignable to type 'string | number | readonly string[] | undefined'.
components/admin/PipelineStageControls.tsx(94,132): error TS2322: Type '{}' is not assignable to type 'string | number | readonly string[] | undefined'.
components/admin/PipelineStageControls.tsx(95,129): error TS2322: Type '{}' is not assignable to type 'string | number | readonly string[] | undefined'.
components/admin/ReplayViewer.tsx(15,60): error TS2339: Property 'events' does not exist on type '{ before: ConversationEvent[]; after: ConversationEvent[]; projected_state: unknown[]; }'.
components/admin/ReplayViewer.tsx(15,81): error TS2339: Property 'event_path' does not exist on type '{ before: ConversationEvent[]; after: ConversationEvent[]; projected_state: unknown[]; }'.
components/auth/RegisterPage.tsx(31,317): error TS2345: Argument of type '{ tos_agreed: boolean; age_confirmed: boolean; entertainment_confirmed: boolean; sensitive_data_consent_agreed: boolean; }' is not assignable to parameter of type 'string'.
components/chat/FlowDetailPanel.tsx(288,7): error TS2322: Type 'unknown' is not assignable to type 'string | number | bigint | boolean | ReactElement<unknown, string | JSXElementConstructor<any>> | Iterable<ReactNode> | ReactPortal | Promise<...> | null | undefined'.
components/chat/FlowInspector.tsx(137,19): error TS2352: Conversion of type 'TurnData' to type 'Record<string, unknown>' may be a mistake because neither type sufficiently overlaps with the other. If this was intentional, convert the expression to 'unknown' first.
components/chat/InspectionMermaid.ts(365,9): error TS6133: 'tid' is declared but its value is never read.
components/chat/MessageList.tsx(58,38): error TS6133: 'costLoading' is declared but its value is never read.
components/chat/MessageList.tsx(58,3): error TS6133: 'flowLoading' is declared but its value is never read.
components/chat/messages/InlineFlowNodes.tsx(324,9): error TS6133: 'totalTokens' is declared but its value is never read.
components/chat/messages/InlineFlowNodes.tsx(66,3): error TS6133: 'step' is declared but its value is never read.
components/chat/messages/MessageBubble.tsx(66,56): error TS2339: Property 'position' does not exist on type 'ToolCallRecord'.
components/chat/messages/MessageBubble.tsx(69,22): error TS2339: Property 'position' does not exist on type 'ToolCallRecord'.
components/chat/messages/MessageBubble.tsx(69,42): error TS2339: Property 'position' does not exist on type 'ToolCallRecord'.
components/chat/messages/MessageBubble.tsx(73,45): error TS2339: Property 'position' does not exist on type 'ToolCallRecord'.
components/chat/messages/StreamingMessageBubble.test.tsx(18,22): error TS2322: Type '{ tool_id: string; tool_name: string; status: string; details: string; }' is not assignable to type 'ToolCallRecord'.
components/chat/messages/StreamingMessageBubble.test.tsx(28,22): error TS2322: Type '{ tool_id: string; tool_name: string; status: string; details: string; }' is not assignable to type 'ToolCallRecord'.
components/chat/messages/StreamingMessageBubble.test.tsx(39,22): error TS2322: Type '{ tool_id: string; tool_name: string; status: string; details: string; }' is not assignable to type 'ToolCallRecord'.
components/chat/messages/StreamingMessageBubble.test.tsx(56,70): error TS2322: Type '{ tool_id: string; tool_name: string; status: string; details: string; }' is not assignable to type 'ToolCallRecord'.
components/chat/messages/StreamingMessageBubble.tsx(44,21): error TS2339: Property 'position' does not exist on type 'ToolCallRecord'.
components/chat/messages/StreamingMessageBubble.tsx(44,48): error TS2339: Property 'position' does not exist on type 'ToolCallRecord'.
components/chat/messages/StreamingMessageBubble.tsx(47,21): error TS2339: Property 'position' does not exist on type 'ToolCallRecord'.
components/chat/messages/StreamingMessageBubble.tsx(56,50): error TS2339: Property 'position' does not exist on type 'ToolCallRecord'.
components/chat/messages/StreamingMessageBubble.tsx(56,70): error TS2339: Property 'position' does not exist on type 'ToolCallRecord'.
components/chat/messages/StreamingMessageBubble.tsx(59,40): error TS2339: Property 'position' does not exist on type 'ToolCallRecord'.
components/chat/panels/TaskGoalPanel.tsx(40,3): error TS6133: 'tasks' is declared but its value is never read.
components/chat/UsageBar.tsx(9,35): error TS6133: 'compact' is declared but its value is never read.
components/layout/AuthedLanguageSwitcher.tsx(1,1): error TS6133: 'useTranslation' is declared but its value is never read.
components/layout/AuthedLanguageSwitcher.tsx(26,38): error TS2345: Argument of type 'string' is not assignable to parameter of type 'JsonObject'.
components/layout/FastSearchIndicator.tsx(2,1): error TS6133: 'LucideIcon' is declared but its value is never read.
components/layout/IconBar.tsx(38,3): error TS6133: 'onOpenSettings' is declared but its value is never read.
components/layout/InspectionIndicator.tsx(2,1): error TS6133: 'LucideIcon' is declared but its value is never read.
components/layout/WelcomeScreen.tsx(1,1): error TS6133: 'useState' is declared but its value is never read.
components/layout/WelcomeScreen.tsx(3,1): error TS6133: 'LucideIcon' is declared but its value is never read.
components/settings/sections/SocialLinksSection.tsx(13,3): error TS6133: 'SERVICES_BY_CATEGORY' is declared but its value is never read.
components/settings/SettingsModal.tsx(79,52): error TS2322: Type '(next: ImmersionLevel) => void' is not assignable to type '(v: string) => void'.
components/user/GenderBadge.tsx(1,1): error TS6133: 'React' is declared but its value is never read.
components/user/KaomojiPicker.tsx(1,8): error TS6133: 'React' is declared but its value is never read.
components/user/page/ProfileAvatar.tsx(16,3): error TS6133: 'displayName' is declared but its value is never read.
components/user/page/ProfileAvatar.tsx(1,8): error TS6133: 'React' is declared but its value is never read.
components/user/page/ProfileBanner.tsx(1,1): error TS6133: 'React' is declared but its value is never read.
components/user/page/ProfileNotFound.tsx(1,1): error TS6133: 'React' is declared but its value is never read.
components/user/page/SpotifyNotConnected.tsx(1,1): error TS6133: 'React' is declared but its value is never read.
components/user/panel/PanelBlueskyTab.tsx(1,8): error TS6133: 'React' is declared but its value is never read.
components/user/panel/PanelWeatherTab.tsx(348,57): error TS2554: Expected 1 arguments, but got 2.
components/user/panel/SpotifyConnectSection.tsx(1,1): error TS6133: 'React' is declared but its value is never read.
components/user/ProfileInfoBar.tsx(1,1): error TS6133: 'React' is declared but its value is never read.
components/user/shared/StatBadge.tsx(1,1): error TS6133: 'React' is declared but its value is never read.
components/user/social/SocialLinksDisplay.tsx(1,1): error TS6133: 'React' is declared but its value is never read.
components/user/spotify/ArtistCard.tsx(1,1): error TS6133: 'React' is declared but its value is never read.
components/user/spotify/PlaylistCard.tsx(1,1): error TS6133: 'React' is declared but its value is never read.
components/user/spotify/RecentlyPlayedItem.tsx(1,1): error TS6133: 'React' is declared but its value is never read.
components/user/spotify/TrackRow.tsx(1,1): error TS6133: 'React' is declared but its value is never read.
components/user/steam/SteamDataSection.tsx(76,11): error TS2322: Type 'number | null' is not assignable to type 'number'.
components/user/steam/SteamGameCard.tsx(1,1): error TS6133: 'React' is declared but its value is never read.
components/user/steam/SteamGameLibrary.tsx(101,30): error TS2345: Argument of type 'number | null' is not assignable to parameter of type 'number'.
components/user/steam/SteamGameLibrary.tsx(1,8): error TS6133: 'React' is declared but its value is never read.
components/user/steam/SteamNotConnected.tsx(1,1): error TS6133: 'React' is declared but its value is never read.
components/user/steam/SteamStatsRow.tsx(1,1): error TS6133: 'React' is declared but its value is never read.
components/user/WeatherCard.tsx(96,57): error TS2554: Expected 1 arguments, but got 2.
data/socialLinks.ts(68,3): error TS6133: 'service' is declared but its value is never read.
../../../extensions/auth/client/api.ts(8,7): error TS6133: 'API_BASE' is declared but its value is never read.
../../../extensions/auth/client/BottomBar.tsx(102,39): error TS7006: Parameter 'o' implicitly has an 'any' type.
../../../extensions/auth/client/BottomBar.tsx(10,32): error TS2307: Cannot find module 'react-i18next' or its corresponding type declarations.
../../../extensions/auth/client/BottomBar.tsx(15,5): error TS2875: This JSX tag requires the module path 'react/jsx-runtime' to exist, but none could be found. Make sure you have types for the appropriate package installed.
../../../extensions/auth/client/BottomBar.tsx(71,11): error TS6133: 'user' is declared but its value is never read.
../../../extensions/auth/client/BottomBar.tsx(9,58): error TS2307: Cannot find module 'react' or its corresponding type declarations.
../../../extensions/auth/client/Provider.tsx(151,3): error TS2875: This JSX tag requires the module path 'react/jsx-runtime' to exist, but none could be found. Make sure you have types for the appropriate package installed.
../../../extensions/auth/client/Provider.tsx(165,57): error TS7031: Binding element 'children' implicitly has an 'any' type.
../../../extensions/auth/client/Provider.tsx(21,8): error TS2307: Cannot find module 'react' or its corresponding type declarations.
../../../extensions/auth/client/Provider.tsx(22,36): error TS2307: Cannot find module 'react' or its corresponding type declarations.
hooks/useChatbotInventory.ts(2,44): error TS1484: 'Item' is a type and must be imported using a type-only import when 'verbatimModuleSyntax' is enabled.
hooks/useChatbotInventory.ts(2,50): error TS1484: 'Card' is a type and must be imported using a type-only import when 'verbatimModuleSyntax' is enabled.
hooks/useItchioProfile.ts(3,1): error TS6192: All imports in import declaration are unused.
hooks/useWebPush.ts(39,9): error TS2322: Type 'Uint8Array<ArrayBufferLike>' is not assignable to type 'string | BufferSource | null | undefined'.
```

## Wave 14 addendum — UNPROBED positives executed (F21/F25/F34)

Appended 2026-11-01. Wave 13 verdicts above are unchanged;
this section reclassifies only the three families executed
here, on the same booted-node substrate (SQLite, offline gate
on, in-process runner) via durable tests
`projects/uwuchat/server/tests/test_local_node_kb.py` (F34)
and `test_local_node_access.py` (F25, F21), census/boot style
(one module-scoped `LocalNode` per file). Seeds are
test-harness only; no product behavior changed and hosted
defaults are untouched.

Harness notes common to all three:

- `AIRUNNER_BASE_PATH` freezes in `airunner_engine.settings`
  at first import (the hosted `/data` in the shared test
  process; probe-verified). Tests assert boot put the node
  data dir in the environment, then point the cached
  derivations (`knowledge_base_watch.AIRUNNER_BASE_PATH`,
  `settings.AIRUNNER_BASE_PATH`,
  `generated_image_routes._IMAGES_BASE`) at that same data
  dir. Writer/reader logic runs unmodified.
- The auth `Limiter` (`extensions/auth/server/limiter.py`,
  register `5/minute` per remote address) is process-global
  across node boots; back-to-back node modules exhausted it
  (`{"error":"Rate limit exceeded: 5 per 1 minute"}`). Tests
  call `limiter.reset()` before registering, the existing
  `server/tests/test_tier_switching.py` pattern.

| Family | Seed (harness only) | Executed spelling + observed shape | New class |
|---|---|---|---|
| F34 search | 3 tiny `.txt` files in `<data_dir>/knowledge_base`; registered by the real RPC folder sync (`sync_documents`: rows `active:false, indexed:false`); indexed via `load_documents_from_file` + `RecursiveCharacterTextSplitter(512/50)` (the indexer's own defaults) + `PgVectorStore.add_document_chunks` with `doc_id` = MD5 of normalized absolute path (`_generate_doc_id`), then `indexed/hash/indexed_at/file_size` set as `_mark_document_indexed` does. Embedder: deterministic bag-of-words double in the `_FakeEmbedding` shape of `test_sqlite_vector_store.py`. | RPC `GET /api/v1/knowledge-base/documents` → 200, 3 docs `indexed:false` → after indexing 200, all `indexed:true`. Search (no client spelling exists — D1 F34 client surface is list/toggle/index only): `PgVectorStore.similarity_search("harbor anchor tide", double, 3, doc_ids)`, the call `rag_search_mixin.get_document_context` makes → ranked `[harbor-notes, orchard-notes, workshop-notes]`, scores strictly/non-increasing `s0 > s1 >= s2`, top hit content + `document_id` verified. `embedding_backend()=="local"` on the booted node; e5 `config.json` absent under the fresh data dir (asserted). | **WORKS** — double-backed embedder, real store+ranking |
| F25 positive | Real writer `image_tools/_store.store_png(account_id, 7, png)` → `(date, "chat_7_<uuid8>.png")` under `<data_dir>/art/other/images/<account>/<date>/`. | HTTP `GET /api/v1/uwuchat/images/{date}/{name}`: owner Bearer → 200 `image/png`, bytes byte-equal to the stored PNG; no token → 401 (auth middleware); second account's token → 404. | **WORKS** |
| F21 positive | `Account.objects.update(id, is_superuser=True)` — the exact field `code_mode_rpc._require_superuser` checks (`Account.objects.get(...).is_superuser`); conversation created via RPC `POST /api/v1/llm/conversations` (200). | Same test, before seed: RPC `GET /api/v1/uwuchat/code-mode/{id}` → 403 (Wave 13 negative re-asserted). After seed: `GET` → 200 `{"enabled":false,"mode":"code"}`; `PUT {"enabled":true,"mode":"architect"}` → 200 `{"enabled":true,"mode":"architect"}`; `GET` again → same body (persisted in `conversation.user_data`). | **WORKS** with harness superuser seed; see limits |

Limits kept explicit:

- F34 does not prove the signal-driven worker indexer
  (`RAG_INDEX_ALL_DOCUMENTS` → agent `index_all_documents`):
  the node boots `create_app` without a worker, so the store
  write was driven through the same `add_document_chunks`
  the indexer calls. Real e5 weights were not executed:
  absent under a fresh node data dir. (The dev compose
  container does carry a hosted copy at
  `/data/text/models/llm/embedding/intfloat/e5-large` —
  probe: `_model_files_present` true — but that is not node
  substrate and was not loaded.)
- F21 proves the gate, the GET/PUT handlers, and persistence.
  The product gap from §5 stands unchanged: node boot still
  does not seed the owner as superuser (D-07 decision open),
  so an unseeded node still answers the clean 403. The
  fire-and-forget GPU switch enqueued by `set_code_mode`
  (daemon model convergence) was not observed and remains
  unprobed; the PUT itself needs no GPU/worker machinery.
- F25 browser display (`generatedImages.ts` authed fetch)
  was already bundle-proven in §1; this addendum proves the
  node HTTP bytes path end to end.

Verification (verbatim):

```
docker compose exec -T -e PYTHONPATH=/app/server/src:/app:/opt/ext-deps \
  server python -m pytest \
  projects/uwuchat/server/tests/test_local_node_kb.py \
  projects/uwuchat/server/tests/test_local_node_access.py -q
# 3 passed

docker compose exec -T -e PYTHONPATH=/app/server/src:/app:/opt/ext-deps \
  server python -m pytest \
  projects/uwuchat/server/tests/test_local_node_census.py \
  projects/uwuchat/server/tests/test_local_node_boot.py \
  projects/uwuchat/server/tests/test_local_node_kb.py \
  projects/uwuchat/server/tests/test_local_node_access.py \
  projects/uwuchat/server/tests/test_local_node_llm.py \
  projects/uwuchat/server/tests/test_code_mode_rpc.py \
  projects/uwuchat/server/tests/test_code_mode_service.py \
  projects/uwuchat/server/tests/test_generated_image_routes.py \
  server/tests/test_sqlite_vector_store.py -q
# 50 passed

docker compose exec -T server ruff check --output-format=concise \
  projects/uwuchat/server/tests/test_local_node_kb.py \
  projects/uwuchat/server/tests/test_local_node_access.py
# All checks passed!

docker run --rm --entrypoint python -v …:/app -w /app \
  uwuchat-server:local scripts/check_code_size.py \
  projects/uwuchat/server/tests/test_local_node_kb.py \
  projects/uwuchat/server/tests/test_local_node_access.py
# exit 0 (222 + 155 lines; no line over 79 chars)
```


