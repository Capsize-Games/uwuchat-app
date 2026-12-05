# D1 — Browser-vs-Node API Contract Diff (UwUChat client ↔ Local Node server)

Card: D1 `6a6a43b4`. Status: READ-ONLY inventory. No repo edited.
Date of evidence: 2026-10-31 (opened bodies in the current tree).

Question D1 answers: *if the unmodified browser client is pointed at a
single-tenant SQLite Local Node (no Docker, no Postgres, no Redis, no
Celery, no hosted Capsize services), which calls it makes still work,
which break, and what must change **server-side** — no client fork — to
make the same build work against both backends?*

## 0. Scope, roots, method

| Root | Path | Role |
|---|---|---|
| `UC/` | `/home/joe/Projects/airunner/projects/uwuchat/client` | Product client (the deliverable under audit) |
| `FW/` | `UC/node_modules/@airunner/client/src` (= `/home/joe/Projects/airunner/client/src`, consumed via `file:`) | Framework client aliased as `@/` (`UC/vite.config.ts:24-26`) |
| `AC/` | `/home/joe/Projects/airunner/extensions/auth/client` | Auth extension client (`Provider`, `api`, `admin-api`), wired via `virtual:extensions` |
| `US/` | `/home/joe/Projects/airunner/projects/uwuchat/server` | Product server extension |
| `ES/` | `/home/joe/Projects/airunner/server/src/airunner_engine` | Engine server (framework routes, RPC registry, DB, tasks) |
| `AS/` | `/home/joe/Projects/airunner/extensions/auth/server` | Auth extension server |
| `FSX/` | `/home/joe/Projects/airunner/extensions/fastsearch/server` | FastSearch extension server |

Method: every `UC/api/*.ts` body and every `UC/hooks/*.ts*` body was
opened; component-level `fetch`/direct-path calls were swept with
`rg`-equivalent scans and then opened at the hit. Server counterparts
were opened at the `_rpc_register` / `@router.*` registration site,
plus the service module behind it where the dependency class was not
obvious from the handler. Cross-check docs:
`projects/uwuchat/S0_SUBSTRATE_SPIKE.md` (cited as **S0**) and
`projects/uwuchat/LOCAL_NODE_PACKAGING.md` (cited as **PKG**).
Anything not traceable to an opened body is flagged `unknown` and
listed again in §7. Tests, `dist/`, and `__pycache__` excluded.

**Flag vocabulary** (one primary flag per family; secondary deps in
prose): `works-on-sqlite` · `depends-on-postgres` ·
`depends-on-redis-celery` · `depends-on-hosted-service` (identity
issuer, relays, cloud) · `unknown`.

A dagger (†) means "works on SQLite *conditional on* S0 slices
S1a/S1d (dialect-variant types + squashed baseline) and
`AIRUNNER_DB_TENANCY=single`" — i.e. ordinary ORM CRUD with no
family-specific PG/Redis/hosted dependency. Almost every DB-backed
family carries †; it is stated once here instead of repeated per row.

## 1. Transports and bases — the browser-vs-node shape

The client does **not** have one API base. It has four transports,
and a Local Node must serve all four on one loopback origin or the
unmodified build breaks in different places per feature.

| # | Transport | Client evidence | Server evidence | Local-Node implication |
|---|---|---|---|---|
| T1 | **WS-RPC** over one persistent socket: `request(method, path, body)` → `{"type":"rpc", id, method, path, body}` on `ws(s)://<host>/api/v1/events?token=<jwt>` | `FW/api/client-base.ts:43-63` (`request` = `Promise.race([rpcRequest…])`); `FW/features/api/WsApiClient.ts:25-30` (URL), `:140-142` (eager connect on module load), `:568-587` (`rpcRequest`), `:594-612` (`rpcRequestBlob`) | `ES/api/routes/events.py:266` (`@router.websocket("/events")`, mounted prefix `/api/v1` per `ES/api/server_routes_specs.py:19-24`); dispatcher `ES/api/routes/events_rpc.py:124-142` (`_rpc_register`), `:145-175` (`_dispatch_rpc` — exact regex match on `(method, path)`, query merged into body, **404 on miss, no HTTP fallback**) | This is the load-bearing transport: ~70% of families ride it. Node must keep the `/api/v1/events` socket, the `?token=` tenant binding (`FW/api/client-base.ts:5-23`), token-rotation reconnect (`WsApiClient.ts:53-57`), and the `bootstrap` push (§2 F02). Any path the client sends that has only an HTTP handler is a live 404 today (see D-02/D-03). |
| T2 | **Plain HTTP `fetch`** (auth, Capsize, portable, recovery, quota, FastSearch status, OAuth callbacks, admin call-chain detail) | e.g. `UC/api/capsize.ts:47-117`, `UC/api/portable.ts:34-61`, `UC/api/recoveryKey.ts:30-96`, `UC/hooks/useQuota.ts:42-45`, `AC/api.ts:8-9,29,96,128,146` (`AUTH_PREFIX="/api/v1/auth"`, `API_BASE=""` = same-origin/proxy) | FastAPI routers via `route_specs` (`US/route_specs.py`, `ES/api/server_routes_specs.py`) applied in `ES/api/server_routes.py:68` (`app.include_router`) | Node must serve HTTP and WS on the **same origin**. Hosted prod splits them through Caddy (`UC/../deploy/Caddyfile`: `/api/*→server:8080`, else `→client:5173`, plus identity/social sidecars) — that split must collapse to one process/origin on the node (PKG §1.4). Engine already can: `ES/api/server_helpers.py:117-135` (`_mount_static_files`, `AIRUNNER_STATIC_DIR`, mounted last at `/`) — see D-01. |
| T3 | **Dedicated streaming sockets**: LLM stream `ws://<host>/api/v1/llm/stream`, TTS `ws://<host>/api/v1/tts/ws` | `FW/features/llm/useLLMWebSocket.ts:13-14,156,320,340` (`{type:"chat"}`, `{type:"cancel"}`); `FW/features/tts/useTTSWebSocket.ts:20-26,65`; product copy `UC/api/chat.ts:132-149,245+` | `ES/api/routes/llm_stream_routes.py:197` (`@router.websocket("/stream")`, prefix `/api/v1/llm`); `ES/api/routes/tts.py:118` (`/ws`, prefix `/api/v1/tts`) | Both must exist on the node even though UwUChat ships `AIRUNNER_TTS_ON=False` (`US/conf/settings.py:65-67`): the client still opens TTS lazily on voice actions. Disabled must degrade as a clean close/empty synth, not a missing route (D-11). |
| T4 | **Direct-to-third-party from the browser** (bypasses the node entirely): Capsize OIDC discovery + authorization redirect + token exchange; JWKS fetch for ID-token verification | `UC/auth/capsizeOidc.ts:78-93` (`discover` → `fetch(/.well-known/…)`), `:119-126` (`window.location.assign(authorization_url)`), `:180-197` (`fetch(discovery.token_endpoint)`); `UC/auth/capsizeIdToken.ts:19,47` (JWKS `fetch`) | No node server module — the *issuer* is the server. Node side only verifies/exchanges (`US/capsize_identity/token_verifier.py:12-52`) | Cannot be "fixed" server-side on the node. On an offline node this family must present as *disabled* (`enabled:false` from F14 config) so the UI never starts the flow. That is already the contract (`US/capsize_identity/routes.py:36-43`) — the node just never sets `CAPSIZE_OIDC_*` (PKG §2 F-9 agrees). |

### 1.1 Base-URL resolution — three different answers in one build

| Mechanism | Evidence | Dev (browser) | Prod build today | What the node build must set (packaging, not a fork) |
|---|---|---|---|---|
| `BASE_URL` (HTTP fetch families that use it: portable, recovery, proactive) | `UC/types/api.ts:1-5` and identical `FW/types/api.ts:3-4`: `PROD ? (VITE_API_BASE_URL ?? "http://localhost:8188") : ""` | `""` → same origin (Vite proxy) | `http://localhost:8188` unless env set | `VITE_API_BASE_URL` **unset-and-same-origin is impossible in prod** (falls back to `localhost:8188`). Node must either (a) bind `:8188`, or (b) build with `VITE_API_BASE_URL=http://127.0.0.1:<node-port>` (full origin, no path). (b) is correct; (a) collides with PKG's `:8080` plan. See D-01. |
| `wsHost()` (all WS: events, llm/stream, tts) | `FW/api/client-base.ts:32-39`: `VITE_API_BASE_URL` (scheme stripped) else `location.host` | `location.host` (Vite proxy, `ws:true`) | `VITE_API_BASE_URL` host | Same single value as above. If `VITE_API_BASE_URL` is set, HTTP-relative `fetch("/api/…")` calls (Capsize, quota, FastSearch, auth) still go to the *page* origin — so page origin and API origin must coincide, or those families break while WS works. One origin solves all three rows. |
| Bare `/api/…` fetch (Capsize, quota, FastSearch, itch hook, auth pages, password reset) | `UC/api/capsize.ts:48`, `UC/hooks/useQuota.ts:42`, `UC/components/chat/FastSearchStatusPanel.tsx:32,44`, `UC/api/passwordReset.ts:1,12` | Vite proxy `/api/v1 → http://127.0.0.1:8188` (`UC/vite.config.ts:51-52`, `VITE_API_PROXY_TARGET` override) | Page origin | Page origin = node origin. Requires statics served by the node (or a same-origin reverse proxy *inside* the node bundle — but PKG forbids shipping Caddy as the product; use `AIRUNNER_STATIC_DIR`). |
| Spotify `FS_BASE` prefix **inside an RPC path** | `UC/api/spotify.ts:109-113` (`FS_BASE = VITE_FASTSEARCH_BASE_URL \|\| ""`), `:121-183` (`request("GET", fsUrl("/api/v1/spotify/…"))`) | `""` → path matches engine RPC | If set to an absolute URL, the RPC `path` becomes `https://…/api/v1/spotify/…` and `_dispatch_rpc` 404s (it matches `urlsplit(path).path` — actually `urlsplit` on a full URL *does* yield `/api/v1/…` as `.path`; see note) | Build with `VITE_FASTSEARCH_BASE_URL` **empty**. The engine RPC already proxies to FastSearch server-side (F26); the client-side prefix is vestigial. *Unverified edge:* whether `urlsplit` rescue makes a set value accidentally work was not runtime-probed — listed in §7. Do not rely on it. |
| Deployment flag (edge/cloud UI gating, **not** a transport) | `UC/vite.config.ts:17-20` (`VITE_DEPLOYMENT` default `"cloud"`); `FW/context/DeploymentContext.tsx:13,25-29` (`"edge"\|"cloud"`, localStorage override `airunner_deployment` `:31`) | `"cloud"` | `"cloud"` unless built otherwise | Node build should set `VITE_DEPLOYMENT=edge` so `EdgeOnly`/`CloudOnly` (`DeploymentContext.tsx:110-126`) render the local surface. Server mirror: `US/conf/settings.py:12` hardcodes `DEPLOYMENT="cloud"` with comment "no local GPU / edge" — this is a *server* divergence (D-10), not a client one. Watchers etc. key off the server value (`ES/api/server_helpers.py:79-92` skips FS watchers when cloud). |

### 1.2 Auth carriage differs per transport (contract, not bug — but the node must honour all)

- WS (T1/T3): JWT in `?token=` query (headers impossible on upgrade) —
  `FW/api/client-base.ts:9-12` comment + `WsApiClient.ts:20-29`;
  server binds tenant+DEK at connect (`ws_tenant_scope`, referenced
  `events.py:186`). Token change requires reconnect
  (`WsApiClient.ts:53-57`). **Single-tenant node still needs this**:
  S0 §2.4 keeps the JWT `tenant` claim as an opaque string.
- HTTP (T2): `Authorization: Bearer …` via `getRequestHeaders()`
  (`AC/headers.ts:3`, re-exported through `virtual:extensions`) or
  explicit `accessToken` params (`UC/hooks/useQuota.ts:44`).
- RPC error contract: handlers return `{"status":…,"body":…}` over
  the socket; `error_code==="encryption_session_expired"` forces
  logout client-side (`WsApiClient.ts:95-99`). The dual-backend test
  (§6) must assert identical `status`/`body` envelopes on both DBs,
  not just "200-ish".

## 2. Endpoint-family inventory (client call → server module → flag)

Reading guide: **Client** = opened call site (product `UC/` unless
marked `FW/`/`AC/`). **Server** = registration site + backing module.
`RPC` = dispatched only via T1 (`_rpc_register`); `HTTP` = FastAPI
router; `RPC+HTTP` = dual-registered (either transport works — the
gold standard the divergences in §4 ask the rest to meet).
Prefixes: UwUChat product mounts are `US/route_specs.py:10-161`;
engine mounts are `ES/api/server_routes_specs.py` (cited per row as
`specs:<line>`).

### 2.1 Core session, chat, models

| ID | Family (paths) | Client evidence | Server evidence | Flag | Notes |
|---|---|---|---|---|---|
| F01 | Health `GET /api/v1/health` (+ bare `GET /health`) | `UC/api/chat.ts:5-6` (`request`) | RPC `ES/api/routes/events_rpc.py:212-213`; HTTP `ES/api/routes/health.py:58,69,79` (specs:12-18) | `works-on-sqlite` | No DB. Node health-wait target (PKG §1.3 step 5). Keep both spellings. |
| F02 | Events socket + **bootstrap push** `WS /api/v1/events`, `{"type":"bootstrap"}` | `FW/features/api/WsApiClient.ts:25-30,681-705` (`getBootstrapPayload`/`waitForBootstrap`); consumed `UC/App.tsx:34,102+` (language), `UC/context/UserSetupContext.tsx:14`, `UC/hooks/useImmersion.ts:15`, `UC/components/panels/ChatHistoryPanel.tsx:6` via `FW/features/api/bootstrapWait.ts:11` | `ES/api/routes/events.py:266,340-358` (push after tenant resolution); payload `ES/api/routes/events_bootstrap.py:23-42,45-64,67-88,91-114,117-140` = `ApplicationSettings` + `LanguageSettings` + `Chatbot` roster (`deleted=False`) + `ProjectSetting(key=immersion)`, under `ws_dek_scope` (`:126-130`) | `works-on-sqlite`† | Bootstrap duplicates F08 reads; both must return byte-compatible records (same guard filters — `events_bootstrap.py:7-10`). Failure-tolerant per field (`:122-124`): on a broken SQLite baseline the app *renders empty* rather than erroring — the contract test must assert field presence, not socket success. |
| F03 | LLM stream `WS /api/v1/llm/stream` (`chat`/`cancel`/`restore_mood`) | `FW/features/llm/useLLMWebSocket.ts:13-14,156,320,340,354`; wrapped by `UC/hooks/useChatInference.ts:5,21,233-234,271-272` (session resolve then stream); mounted `UC/components/chat/ChatView.tsx:4,139` | `ES/api/routes/llm_stream_routes.py:197-198` (`websocket_chat`), quota hooks `:295-320,352-355,413,422` (lazy-loads product `quota_service`); pipeline `US/ai_pipeline.py:19,68-73,191` (`MODEL_PROVIDER`, `AIRUNNER_LLM_PROVIDER` override); dialogue reroute `US/dialogue_routing.py:54-66,122-149` (`UWUCHAT_CHAT_DAEMON_URL` default `http://lan-daemon-daemon-1:11434` — a LAN container name) | `depends-on-hosted-service` **as shipped**; `works-on-sqlite`† for persistence once routed local | The *socket+DB* half is substrate-neutral; the *generation* half defaults to cloud/LAN. Node fix is env+routing only (PKG §4.1: loopback llama-server via `UWUCHAT_CHAT_DAEMON_*`, `AIRUNNER_LLM_PROVIDER=ollama`) plus S0/PKG F-3 gap: only DIALOGUE honours the hook today — every pipeline stage + newspaper summarizer must route through the one router (PKG §2 F-3, GAP S3). Token ceiling/mood restore are DB reads (†). |
| F04 | Conversations & thread: `GET/POST/DELETE /api/v1/llm/conversations*`, `…/session`, `…/select`, `…/truncate`, `…/previews`, `GET /api/v1/llm/chatbot-session`, `GET /api/v1/llm/thread`, `DELETE /api/v1/llm/chatbot/{id}/messages/{i}` | `UC/api/chat.ts:16-104`; hooks `UC/hooks/useUwuThread.ts:29-30`, `UC/hooks/useChatInference.ts:234` | RPC `ES/api/routes/rpc_conversation_handlers.py:57,71,89,109,138,480,553` (+ `:195,347` wrapped registrations); `ES/api/routes/rpc_handlers.py:35,116`; HTTP twins `ES/api/routes/llm_http_routes.py:130,180` (specs:44-48) | `works-on-sqlite`† | Encrypted history: FHE columns are `LargeBinary`, scored in-process (S0 §1.2/§2.2 — ports free). Dead semantic-bridge cosine query (`per_turn_bridge_semantic.py:61-71`, S0 §1.2 #3) already no-ops on Postgres — do not "port" it (D-08). Conversation write-lock is in-process striped locks (S0 §1.4) — fits single-process node. |
| F05 | Character gen: `POST /api/v1/llm/generate-character`, `POST /api/v1/llm/generate-uwu-identity`, `POST /api/v1/llm/create-random-chatbot`, `POST /api/v1/llm/uwu-greeting` ⚠, `POST /api/v1/llm/proactive-trigger` ⚠ | `UC/api/chat.ts:282-287,313-328`; `UC/hooks/useUwuCreation.ts:110,117-120`; `UC/api/proactive.ts:8-12` (HTTP fetch, superuser); proactive *inbound* `UC/components/chat/ChatView.tsx:475` (`EVENT_PROACTIVE_MESSAGE`) | RPC `ES/api/routes/rpc_character_handlers.py:93,122,138`; HTTP `ES/api/routes/llm_http_routes.py:71`; product RPC `US/routes/character_identity_rpc.py:65`; random `US/routes/random_chatbot_rpc.py:69-102,104` (`app.send_task` → Celery); greeting exists **only** as `POST /api/v1/llm/chatbot-greeting` (`ES/api/routes/rpc_handlers.py:78`); **no** `proactive-trigger` handler found in `ES/` or `US/` (only event name `ES/api/routes/events_rpc.py:29`) | generate: `works-on-sqlite`† (+ F03 routing); random: `depends-on-redis-celery`; greeting/proactive-trigger: `unknown` | Two live mismatches — see D-02/D-04. Random-chatbot completion arrives via `EVENT_ASYNC_OBJECT_CREATION` (`FW/features/events/types.ts:69`) written by `US/uwu_creation_event_store.py` (Redis-backed per S0 §4.1) — both the enqueue *and* the event store need the in-DB replacement (S0 S1f/S1g). |
| F06 | Chat models & presets: `GET /api/v1/llm/models`, `POST /api/v1/llm/model`, `GET /api/v1/llm/settings-presets`, `GET /api/v1/art/bootstrap` (misnamed LLM list), `GET /api/v1/art/options` | `UC/api/chatModels.ts:14-22`; `UC/api/chat.ts:105-107,334-339`; `FW/api/art.ts:19-20`; hook `UC/hooks/useChatModels.ts:27,42` | RPC `ES/api/routes/rpc_handlers.py:187,204`; `rpc_character_handlers.py:122`; `rpc_art.py:157,243`; HTTP `llm_http_routes.py:269,288`, `llm_settings_presets.py:87` | `works-on-sqlite`† | Model *catalogue content* may embed OpenRouter pricing (F32) — the list call itself is local. `/art/bootstrap` naming is historical; keep the path (client is frozen). |
| F07 | Hardware `GET /api/v1/daemon/hardware` | `UC/api/chat.ts:9-11` | RPC+WS `ES/api/routes/hardware.py:58,73` (specs:56-59) | `works-on-sqlite` | No DB. On the node this reports the *user's* machine — correct and needed for GGUF size guidance (PKG §4.1). |

### 2.2 Settings resources, user, location, push

| ID | Family | Client evidence | Server evidence | Flag | Notes |
|---|---|---|---|---|---|
| F08 | Generic resources `GET/PUT /api/v1/settings/resources/{name}/singleton`, `POST …/{name}`, `POST …/{name}/query`, `POST …/{name}/first`, `GET …/{name}/quota`, `PUT/DELETE …/{name}/{id}` | `FW/api/settings.ts:5-90`; product uses: `UC/api/user.ts:45-70` (`User` singleton), `UC/hooks/useImmersion.ts:14,92,127-129` (`ProjectSetting` create/update), `UC/hooks/useUwuCreation.ts:3,58,133` (`Chatbot` query/update), `UC/components/panels/ChatHistoryPanel.tsx:5,33,41` (`Chatbot`), `UC/components/settings/sections/UserSection.tsx:15,38,48` (`User` via `FW/api/client.ts` re-export `:8-11`), `LanguageSection`/`AuthedLanguageSwitcher` (`ApplicationSettings`/`LanguageSettings`/`user_language`) | RPC `ES/api/routes/rpc_settings/_handlers.py:61,91,126,159`; `_crud.py:35,71,97,128,165,197`; allowlist `ES/api/routes/rpc_settings/_registry.py:18-34` (15 framework resources: `ApplicationSettings, Chatbot, EspeakSettings, GeneratorSettings, LanguageSettings, LLMGeneratorSettings, MemorySettings, OpenVoiceSettings, PathSettings, PromptTemplate, ShortcutKeys, SoundSettings, STTSettings, User, VoiceSettings`) + product exposures (`ProjectSetting` — exposure site in product hooks, **not** in the framework frozenset) | `works-on-sqlite`† | The single most substrate-sensitive family by *breadth*: it touches 94 engine models' worth of tables generically. JSONB columns behind it (`chat_session.key_topics` etc., S0 §1.3) need S1a variants. `ProjectSetting` exposure must be verified present in node boot (bootstrap F02 depends on it) — contract test §6.2. Quota sub-route here is *resource-count* quota, unrelated to F16. |
| F09 | Privacy settings `GET/PUT /api/v1/settings/privacy` | `FW/api/settings.ts:121-131` (framework Settings UI; product SettingsModal mounts framework sections — `UC/components/settings/SettingsModal.tsx:5-6`) | RPC `ES/api/routes/rpc_privacy.py:30,46`; store = INI `privacy/allow_*` (PKG §2, `downloads/policy.py`) | `works-on-sqlite` | File-backed, no DB. Node seeds deny-all before first boot (PKG §2 F-10). This family *is* the offline consent surface — must work with zero network. |
| F10 | Profile image `POST /api/v1/user/profile-image` (base64) | `UC/api/user.ts:23-37`; setup `UC/components/setup/AvatarStep.tsx:3`, `BannerStep.tsx:3` | RPC `ES/api/routes/rpc_user_profile.py:66` | `works-on-sqlite`† | Base64-in-JSON over WS (no multipart) — node-friendly. Watch RPC message-size limits on large banners (unknown, §7). |
| F11 | Geocode `POST /api/v1/geocode/city`, `POST /api/v1/geocode/reverse`; Weather `GET /api/v1/weather` (+ `weather_data` event) | `UC/api/user.ts:72-106,167-169`; `UC/components/user/panel/PanelWeatherTab.tsx:119` (`useEventBus(["weather_data"])`) | RPC `ES/api/routes/rpc_location.py:16-17,24,71` (Nominatim `nominatim.openstreetmap.org`); `rpc_weather.py:145` (Open-Meteo upstream; 1h cache `:31-54`) | `depends-on-hosted-service` | Pure proxies. Offline node: calls must fail soft (client already `catch→null`, `UC/api/user.ts:83-85,103-105`). Server must gate behind offline/`allow_openmeteo` (PKG F-5) and return a typed "offline" body instead of hanging on DNS. No DB → trivially dual-backend identical when online. |
| F12 | Web Push `GET /api/v1/push/vapid-public-key`, `POST /api/v1/push/subscribe` (+ server-only `unsubscribe`) | `UC/hooks/useWebPush.ts:6-8,44,71-73`; SW registered `UC/App.tsx` (`/service-worker.js`) | RPC `ES/api/routes/rpc_push.py:16-28,59` (`VAPID_PUBLIC_KEY` env; empty → key endpoint errors) | `depends-on-hosted-service` | Delivery goes through browser-vendor push services (Mozilla/Google/Apple) — cannot work offline by definition. Node ships no VAPID keys (PKG §2) → subscribe must no-op. Subscription *storage* is †; the feature is hosted. Also: push on `http://127.0.0.1` is allowed as a secure context, but subscriptions still egress. Default-off is the contract. |

### 2.3 Auth, identity, account

| ID | Family | Client evidence | Server evidence | Flag | Notes |
|---|---|---|---|---|---|
| F13 | Local auth (HTTP): `POST /api/v1/auth/register`, `/login`, `/refresh`, `/logout`, `GET /me`, `POST /change-password`, `/agree-tos`, `/me/delete`, `GET /invite-required`, `GET /verify`, `POST /send-verification`, `POST /password-reset/request`, `POST /password-reset/confirm`, `GET /data-export` | `AC/api.ts:29,56,74,96,113,128,146,159,171,184`; product pages `UC/components/auth/RegisterPage.tsx:28` (invite-required), `ForgotPasswordPage.tsx:16,31`, `UC/api/passwordReset.ts:1,11-12`, `UC/components/setup/VerifyEmailStep.tsx:22`, `UC/components/legal/DataRequest.tsx:33`; hook entry `UC/hooks/useAuth.ts:1-5` (re-export of `AC/Provider`) | HTTP `AS/routes.py:88,197,285,639,1043,1102,1137,1172,1255,1292,1365,1437,1559,1646`; waitlist sub-router `:97-101`; data-export `AS/data_export_routes.py:29,43` (specs:116-120); signup gate `AS/routes.py:104-193` (`SIGNUP_MODE`, project default `"open"` `US/conf/settings.py:16`) | `depends-on-postgres` **today** (tenant provisioning + public schema); target `works-on-sqlite`† via S0 S1e | Sharpest port edge (S0 §2.4): register provisions a PG schema (`AS/routes.py:469-512` per S0), admin delete drops it (`AS/routes_admin.py:403-431`). Single-mode must short-circuit to row ops. GeoIP on public-IP login/register has **no off switch** (PKG F-6) — loopback short-circuits, but S3 must add the local-mode bypass before any LAN bind. Email verification/reset need an SMTP story on the node (D-06): recovery-key flow (F15) is the offline-capable path; email-token flow is hosted-mail-dependent. |
| F14 | Capsize Identity bridge (HTTP): `GET /api/v1/auth/capsize/config`, `GET …/identity/status`, `POST/DELETE …/link`, `POST …/login`, `POST …/unlock` + browser-direct OIDC (T4) | `UC/api/capsize.ts:47-117` (all five, opened above); `UC/auth/capsizeOidc.ts:78-197`; `UC/auth/capsizeIdToken.ts:19,47-61`; hooks `UC/hooks/useCapsizeOAuth.ts:36-38`, `useCapsizeCallback.ts:91-151`, `useCapsizeIdentitySettings.ts:63-88` | HTTP `US/capsize_identity/routes.py:31,35,49,72,89,105,115` (mounted `US/route_specs.py:11-16`, prefix `/api/v1/auth/capsize`); verifier `US/capsize_identity/token_verifier.py:12-52` (env `CAPSIZE_OIDC_ISSUER/JWKS_URL`, RS256 JWKS fetch); `with_for_update` sites `persona_identity.py:90,95`, `unlock_service.py:38`, `identity_service.py:33` (S0 §1.4) | `depends-on-hosted-service` | Optional by design (PKG F-9: node does not run capsize-identity). Contract on node: `config` returns `{"enabled":false,…}` (`routes.py:39-43` — already env-driven), link/login/unlock return clean 4xx, UI hides the flow. `FOR UPDATE` sites still need the S1c serial-writer argument if the bridge is ever enabled locally against a *local* issuer (loopback `http:` issuer is allowed client-side, `capsizeOidc.ts:61`). Caddy hosted shape routes `/oauth/*`, `/.well-known/*` to `capsize-identity:8000` (`deploy/Caddyfile`) — node simply omits those routes. |
| F15 | Recovery keys (HTTP): `GET /api/v1/auth/recovery-key/status`, `POST /recovery-key`, `POST /recovery-key/rotate`, `DELETE /recovery-key`, `POST /password-reset/recovery` | `UC/api/recoveryKey.ts:61-96`; hooks `UC/hooks/useRecoveryKeySettings.ts:2`, `useRecoveryKeyActions.ts:21-32`, `usePasswordRecovery.ts:18` | HTTP `AS/recovery_routes.py:22,25,35,50,65,81` (included `AS/routes.py:89`); service `with_for_update` `recovery_service.py:63,166` (S0 §1.4) | `works-on-sqlite`† (after S1c lock argument) | The **offline** password-recovery story (PKG §1.3 step 2). Must be in the node's must-pass set. Response includes fresh token pair + new recovery key (`UC/api/recoveryKey.ts:14-20`) — assert shape parity in §6. |
| F16 | Usage quota `GET /api/v1/usage/quota` (HTTP only) | `UC/hooks/useQuota.ts:38-79` (fetch + field mapping `turns_used…is_unlimited`) | HTTP `US/quota_routes.py:9-22` (mounted `route_specs.py:73-77`); service `US/quota_service.py:3,21-24,89-133` ("no subscriptions, tiers, or quotas"; `tier=None`, `is_over_quota` always `False`; reads via `public_session_scope`) | `works-on-sqlite`† | Already tierless — the node needs no billing logic, just the endpoint returning the unlimited shape. `public_session_scope` degrades to same-file session in single mode (S0 §2.4). Note: HTTP-only while neighbours are RPC — harmless, but the contract test must exercise it over HTTP, not the socket. |
| F17 | OAuth capability + providers (HTTP redirects): `GET /api/v1/auth/oauth/capabilities`, `GET /oauth/google/login|callback`, `POST /oauth/exchange`, `GET /oauth/twitch/login|callback` | `UC/components/auth/LoginPage.tsx:19-21,40`, `RegisterPage.tsx:10-12,26` (capabilities-gated buttons); `AC/api.ts:113` (exchange) | HTTP `AS/oauth_capabilities_routes.py:17,21` (specs:98-102); `AS/routes.py:1788,1813,1991,2038,2059` | `depends-on-hosted-service` | Node contract: capabilities returns all-false (no client secrets in node env, PKG §2) and the buttons never render. No code change needed beyond *not* configuring providers — but the test must prove all-false, not 404 (D-06). |

### 2.4 Product features (UwUChat-owned)

| ID | Family | Client evidence | Server evidence | Flag | Notes |
|---|---|---|---|---|---|
| F18 | Chatbot status/safety: `GET /api/v1/chatbots/{id}/status`, `POST/DELETE …/block`, `POST …/report`, `POST …/omnipotent-knowledge`; posts `GET …/posts`; economy `GET …/items`, `…/cards`, `GET /api/v1/cards/{id}` | `UC/api/chatbot-status.ts:10-58`; `UC/api/posts.ts:10-16`; `UC/api/economy.ts:32-41`; hooks `useChatbotStatus`, `useChatbotPosts`, `useChatbotInventory` (delegates, §0 sweep) | RPC `ES/api/routes/rpc_chatbot_status.py:45,67,92,127,212` (five wrapped registrations — path strings span lines; matched by family) | `works-on-sqlite`† | `post.context_snapshot` is one of the 7 JSONB columns (S0 §1.3) → S1a. Report/block are local-moderation records on a single-tenant node (no hosted moderation queue) — semantics note for docs, not a code fork. Exact wrapped path strings not re-verified char-by-char → contract test covers by calling, not by grep (§7). |
| F19 | Portable bundles (HTTP): `GET /api/v1/uwuchat/portable/characters`, `GET …/{id}/bundle`, `POST …/import` (+ server-only `…/instance-key`, `…/signed-bundle`, `…/import-signed`) | `UC/api/portable.ts:34-61` (`${BASE_URL}${path}` fetch); hooks `usePortableRoster`, `usePortableTransfer.ts:43,58` | HTTP `US/portable_routes.py:37,65,77,87,101,114,126` (mounted `route_specs.py:18-22`); store `US/portable/store.py:1-7` → `exporter`/`importer`; Ed25519 instance key + `trusted-peers.json` in data dir (PKG §3) | `works-on-sqlite`† | **The** hosted↔node migration path (PKG §3 export story). Bundle contains decrypted data — DEK must be unlocked; test locked vs unlocked on both backends. Signed variant has no product-client caller today (server/CLI only, `US/portable/sync_cli.py`) — keep serving it; do not drop in node profile. |
| F20 | Productivity (HTTP, read-only from client): `GET /api/v1/uwuchat/calendar`, `GET /api/v1/uwuchat/journal`, `GET /api/v1/uwuchat/productivity` | `UC/api/calendar.ts:18-24`; `UC/api/journal.ts:15-21`; `UC/api/taskGoal.ts:26-29`; hooks `useCalendar`, `useJournal`, `useTaskGoal` | HTTP `US/routes/calendar_routes.py:14,55`; `journal_routes.py:12,32`; `task_goal_routes.py:15,50` (mounted `route_specs.py:93-110`); models `US/models/{calendar_event,journal_entry,task,goal}.py` | `works-on-sqlite`† | Writes happen via LLM tools server-side (calendar tools use ILIKE — S0 §1.4, S1c test). Client surface is list-only: lowest-risk family; good first contract-test target. Trailing-slash: routers register `"/"` under the prefix — node must preserve redirect/slash behaviour identically (FastAPI default; assert in test). |
| F21 | Code mode: `GET/PUT /api/v1/uwuchat/code-mode/{conv_id}` | `UC/api/codeMode.ts:3,26-42`; hook `UC/hooks/useCodeMode.ts:84-85` | RPC+HTTP `US/routes/code_mode_rpc.py:56,92` + `code_mode_routes.py:22,49,64` (mounted `route_specs.py:130-134`); GPU switch enqueue `US/code_mode_service.py:120` (`apply_async`, S0 §4.1) | GET `works-on-sqlite`†; PUT `depends-on-redis-celery` | Superuser-gated (`code_mode_rpc.py:28`). On a single-user node the owner *is* the superuser — seed must grant it or the feature 403s forever (D-07). GPU-switch job → in-process runner (S1f). |
| F22 | HeadlessCode: `GET/POST/PATCH/DELETE /api/v1/uwuchat/headlesscode/projects*`, `GET …/sessions/{id}`, `POST …/sessions/{id}/message` + events `headlesscode_session`/`headlesscode_projects` | `UC/api/headlesscode.ts:48-95`; live card `UC/components/chat/messages/HeadlesscodeSessionCard.tsx:111,139` (`useEventBus([EVENT_HEADLESSCODE_SESSION])`) | RPC+HTTP `US/routes/headlesscode_rpc.py:36-140` + `headlesscode_routes.py:28-125` (mounted `route_specs.py:123-128`); service `US/headlesscode_service.py:104-268`; upstream = dashboard HTTP `US/headlesscode_client.py` + `HEADLESSCODE_DASHBOARD_URL` default `http://127.0.0.1:4390` (`US/conf/settings.py:78-84`); poll tasks `US/tasks/headlesscode_poll_tasks.py:38,79` + Beat 2s (`US/tasks/periodic_tasks.py:39-81`); launch `tools/code_tools/launch_session.py:214` (`apply_async`); event store Redis (`US/headlesscode_event_store.py:33-45`, S0 §4.1); code-credits debit `US/code_credits_service.py:93` (`.returning`) | CRUD `works-on-sqlite`†; live sessions `depends-on-redis-celery` (+ external **local** dashboard process) | The dashboard is a *local* service, not cloud — on the node it is either co-supervised or absent; absent must render as "not configured", not 500s. 2s Beat poll → supervisor timer armed only while a session runs (S0 §4.2). Credits: `code_credit_transactions` carries `{"schema":"public"}` (`US/models/code_credit_transaction.py:27`, S0 §1.4) → S1e gating. |
| F23 | Host-exec: `GET/POST /api/v1/uwuchat/host-exec/policy`, `POST …/classify`, `POST …/consent` (RPC-only by design) | `UC/api/hostExec.ts:31-60`; consent card `UC/components/chat/messages/HostExecConsentCard.tsx:40-45` | RPC `US/routes/host_exec_rpc.py:52,70,104,123`; HTTP router is an empty mount that only imports the RPC module (`US/routes/host_exec_routes.py:12,22`; `route_specs.py:151-160` "WS-RPC only"); execution via unix-socket agent `US/host_exec_client.py:3,27-56,111-116` (`AF_UNIX`, token file) | `works-on-sqlite`† (policy store) + external local agent | Inverted topology on the node: hosted server is remote from the user's host, node server *is* on the host. Socket path/token provisioning becomes installer work; `available()` (`:111`) false must be the default until the user enables it. Consent semantics unchanged — do not auto-allow because "it's local now". |
| F24 | Code credits (admin): `GET /api/v1/uwuchat/code-credits/{acct}`, `POST …/topup` | **No product-client caller found** (server/admin surface; debit path is server-internal from F22) | RPC+HTTP `US/routes/code_credits_rpc.py:72,104` + `US/code_credits_routes.py:29,53,82,104` (mounted `route_specs.py:80-84`); `US/code_credits_service.py:52,72,93` (`public_session_scope` + `.returning(Account.code_credits_usd)`) | `depends-on-postgres` (RETURNING + public schema) | Included because F22 debits flow through it. S1c fallback (flush + re-query) applies. On the node, prepaid-USD semantics are questionable product-wise (PKG: no billing) — server should default to unlimited/local-credit mode, client untouched (D-07). |
| F25 | Generated images `GET /api/v1/uwuchat/images/{date}/{filename}`; rooms catch-up `GET /api/v1/rooms/{id}/catch-up` ⚠ | Images: **no direct `UC/` fetch found** (URLs presumably embedded in message content — untraced, §7); rooms: `UC/hooks/useRoomCatchup.ts:27-29` (`request`) + event `EVENT_ROOM_MESSAGE` (`FW/features/events/types.ts:66`) | Images HTTP `US/generated_image_routes.py:13,48` (mounted `route_specs.py:86-91`); rooms: **no handler** in `ES/api`, `US/`, `AS/`, `FSX/` (searched `catch-up`, `/rooms`) | images `works-on-sqlite` (file bytes + account check); rooms `unknown` | Rooms looks like a dead/aspirational client hook. Node must not invent a rooms backend to satisfy it without a product decision — return 404 exactly as hosted does today (parity), and let D-04 track removal vs implementation upstream. |

### 2.5 Integrations (all opt-in, all egress)

| ID | Family | Client evidence | Server evidence | Flag | Notes |
|---|---|---|---|---|---|
| F26 | Spotify: `POST /api/v1/spotify/generate-state`, `GET …/status/{uid}`, `GET …/profile/{uid}`, `POST …/disconnect/{uid}`, `POST …/rescrape/{uid}` + OAuth callback (HTTP redirect) | `UC/api/spotify.ts:109-184` (see §1.1 FS_BASE caveat); hook `useSpotifyProfile.ts:44-51` | RPC `US/spotify/rpc.py:173,223,237,251,265` — status/profile/disconnect/rescrape **proxy to FastSearch** (`:39-42,71-111`, `FASTSEARCH_BASE_URL` env, per-account JWT `:48-63`); callback router `US/spotify/rpc.py:285,303` + token exchange `https://accounts.spotify.com/api/token` (`:418`), `https://api.spotify.com/v1/me` (`:445`); state route `US/spotify/routes.py:17,48` (mounted `route_specs.py:23-35`, two specs same prefix) | `depends-on-hosted-service` (Spotify + FastSearch service) | Double-hosted: even with Spotify credentials, profile data lives in FastSearch. Node without FastSearch (F30) must return disconnected/empty, and `getSpotifyProfile` already `catch→null` (`UC/api/spotify.ts:141-143`). Never point the *client* at FastSearch (that's the FS_BASE trap). |
| F27 | Steam: `GET /api/v1/steam/auth/login` (+`?mode=auth`), `GET …/status|profile/{uid}`, `POST …/disconnect|rescrape/{uid}`, `GET …/achievements/{uid}?appid=`, `POST …/refresh`, `POST …/import-profile` + `GET …/auth/callback` | `UC/api/steam.ts:74-173`; auth-mode `UC/components/auth/LoginPage.tsx:20,221` | RPC+HTTP dual throughout `US/steam/routes.py:585,668,727,812,897-1354` (mounted `route_specs.py:37-41`); upstream Steam Web API `US/steam/_webapi.py`, proxy `_proxy.py` | `depends-on-hosted-service` | Also usable as a *login* provider (F17 sibling). Node: unconfigured (no Steam API key) → status disconnected. The dual RPC+HTTP registration here is the pattern D-02 asks to copy. |
| F28 | itch.io: `GET /api/v1/itch/auth/login`, `POST …/auth/callback` (HTTP fetch), `GET …/status|profile/{uid}`, `POST …/disconnect/{uid}` | `UC/api/itchio.ts:30-60` (RPC `request`); **but** hook bypasses it with raw fetch: `UC/hooks/useItchioProfile.ts:37-47`; callback page `UC/components/auth/ItchioCallbackPage.tsx:20` | RPC+HTTP `US/itch/routes.py:104,127,263,300,331,360,397,423,451` (mounted `route_specs.py:43-47`); upstream `US/itch/_api.py` | `depends-on-hosted-service` | The hook's raw-`fetch` duplication means this family needs **both** transports live — it has them. Good parity-test example: same path, both transports, same body. |
| F29 | Bluesky: `POST /api/v1/bluesky/connect/{uid}`, `GET …/status/{uid}`, `GET …/posts/{uid}`, `POST …/disconnect/{uid}` | `UC/api/bluesky.ts:44-83` (app-password connect; note `:44` bsky.social); hooks `useBlueskyProfile.ts:37-45`, `useBlueskyPosts.ts:2` (imports `fetchBlueskyPosts` — verify export name vs `getBlueskyPosts`, §7) | RPC+HTTP `US/bluesky/routes.py:28,107,158,186,208,227,315,350,380` (mounted `route_specs.py:49-53`); OAuth helper `US/bluesky/_oauth.py` | `depends-on-hosted-service` (AT Protocol PDS) | App passwords are user-supplied secrets → OS keyring on node (PKG §4.2 pattern), never DB plaintext. Offline: status cached/disconnected. (Twitch `US/twitch/routes.py` mirrors this shape with **no product-client caller** — appendix §8.) |
| F30 | FastSearch status (HTTP): `GET /api/v1/fastsearch/status`, `POST …/test` (+ `PUT …/config` server-side) | `UC/components/chat/FastSearchStatusPanel.tsx:32-61` (30s poll `:78-82`); indicators `UC/components/layout/FastSearchIndicator.tsx:12`, `IconBar.tsx:29` | HTTP `FSX/routes.py:22-27,87-93,102,151,180` ("Registered by the extension loader at `/api/v1/fastsearch`"; provider `FASTSEARCH_BASE_URL` default `http://127.0.0.1:8001`, `FASTSEARCH_API_KEY`) | `depends-on-hosted-service` (separate FastSearch deployment; *can* be local) | Polls every 30s from two components — on an offline node without the extension this is a 404 every 30s forever. Node profile must either mount the extension with `configured:false, healthy:false` semantics (the `StatusResponse` shape `FSX/routes.py:41-50` already supports it) or accept console noise. Prefer mounting + unconfigured (D-05). Web-search *tools* (server-side LLM tools, not client calls) share the provider — PKG §2: empty base URL = no-op. |
| F31 | Email (server surface; **no `UC/` caller**): `POST /api/v1/email/connect/{uid}`, `GET …/status/{uid}`, `POST …/disconnect/{uid}`, `GET …/sync-progress/{uid}`, `GET …/stats/{uid}` | None in `UC/` (searched `/api/v1/email` — zero hits). Framework/settings surfaces outside the product client may call it — untraced (§7) | RPC+HTTP `US/email/routes.py:30,246-311` + `US/email/rpc_routes.py:27-97` + `stats_routes.py:73,89` (mounted `route_specs.py:61-71`); sync `US/email/sync_engine.py:88-109,174` (DEK→Redis DB2 relay + `apply_async`); contacts upsert `US/email/contacts.py:98-114` (`pg_insert…on_conflict_do_update…returning`); FHE body chunks `embedding_enc` (S0 §1.2) | `depends-on-redis-celery` + `depends-on-postgres` (contacts) + hosted (user's JMAP/IMAP provider) | Included because PKG/S0 scope it as a node feature (opt-in local ingestion) even though this client doesn't drive it. It's the heaviest family in the codebase (S0 §4.1: 5 of 12 UwUChat tasks). Node v1 can ship it *absent* (no connected account → nothing runs, PKG F-8) without breaking the audited client. |

### 2.6 Admin, cost, pipeline (superuser surface the product client does call)

| ID | Family | Client evidence | Server evidence | Flag | Notes |
|---|---|---|---|---|---|
| F32 | Admin events `GET /api/v1/admin/events`, `GET …/events/{id}/context`; call-chain `GET /api/v1/admin/call-chain/{id}` (HTTP fetch) vs `GET /api/admin/call-chain/{id}` (RPC); cost `GET /api/v1/admin/cost-by-turn` (fetch) + `GET /api/admin/token-usage/*` (RPC); pricing-health `GET/POST /api/v1/admin/pricing-health[/fix]` ⚠ (sent via RPC) | `UC/api/admin.ts:16-50`; `UC/components/chat/ChatView.tsx:384` + `InlineCostBreakdown.tsx:55` (fetch `/api/v1/admin/call-chain/…`); `UC/hooks/usePipelineCostData.ts:61-143` (RPC `/api/admin/pipeline-config`, `/api/admin/pipeline-stages`, `/api/admin/token-usage/per-customer|conversation`, `/api/admin/openrouter-models[/sync]`, `/api/admin/call-chain/{id}`; fetch `/api/v1/admin/cost-by-turn` `:97-98`); `UC/components/admin/PricingHealthTable.tsx:37-38` (RPC to `/api/v1/admin/pricing-health`); framework `CostTrackingPanel` mounted `UC/components/chat/ChatView.tsx:40,1150` | RPC `ES/api/routes/admin_events.py:31,134`; token-usage RPC `ES/api/routes/token_usage_routes/_call_chain_routes.py:19,101,148`, `_summary_routes.py:23,104`, `_conversation_routes.py:19`, `_health_routes.py:19` (**`/api/admin/token-usage/pricing-health`** — different path); pipeline RPC `pipeline_config_routes/_list.py:13,_get.py:13,_update.py:22,_delete.py:19,_stages.py:26,74`; catalog RPC `openrouter_catalog_routes.py:64,89,133`; HTTP `call_chain_routes.py:49,63,97` + `admin_health_routes.py:57,125` under `/api/v1/admin` (specs:80-96); `conversation_event.payload` JSONB + PG UUID (S0 §1.3) | events/cost/pipeline `works-on-sqlite`†; catalog sync `depends-on-hosted-service` (OpenRouter); pricing-health-via-RPC `unknown` (→ probable 404, D-03) | Two path spellings (`/api/admin/…` RPC vs `/api/v1/admin/…` HTTP) for overlapping data — the client uses both, deliberately or not. Node must keep both namespaces. `openrouter-models/sync` egresses (PKG F-1: gate + "unknown (offline)" costs). Whole family is superuser-gated server-side — on the node it becomes the owner's local observability UI (D-07). |
| F33 | Admin jobs `GET /api/v1/admin/jobs`, `GET …/jobs/{id}`, `POST …/jobs/{id}/cancel`; admin calendar `GET /api/v1/admin/chatbots/{id}/calendar`; celery inspect `GET /api/v1/admin/celery/workers|failures` | Jobs/calendar: **no direct `UC/` caller found** (framework `AgentCalendarViewer` imported `ChatView.tsx:40` is the likely calendar consumer — body untraced, §7) | RPC+HTTP `US/routes/admin_jobs_routes.py:52-221` (reads Redis progress hashes `:66-72,173-175`; cancel = `celery_app.control.revoke` `:126-129,215-221`); `US/routes/admin_calendar_routes.py:49,153` (mounted `route_specs.py:112-122`); HTTP `ES/api/routes/admin_celery_routes.py:64,132` (specs:86-90) | jobs/celery `depends-on-redis-celery`; calendar `works-on-sqlite`† | S0 §4.2: progress → job-table columns, admin routes read the table. `celery/workers` on a Celery-less node must return an empty/typed response, not import-error 500 (D-05). Note the jobs HTTP router double-prefix risk: routes are `"/admin/jobs"` under mount prefix `"/api/v1/admin"` (`admin_jobs_routes.py:52` + `route_specs.py:120`) ⇒ HTTP path may be `/api/v1/admin/admin/jobs` while RPC is `/api/v1/admin/jobs` — **unverified**, §7. Contract test must probe both. |

### 2.7 Framework-bundled families (in the JS bundle; dormant or panel-gated in UwUChat)

These ship inside `@airunner/client` (`FW/`) and are re-exported via
`FW/api/client.ts:8-11`. The product mounts only slices of the
framework UI (settings sections, `KnowledgeBasePanel`,
`CostTrackingPanel`). A node that 404s them breaks only if a mounted
panel calls them — but tree-shaking cannot be assumed, and the
*bundle* is identical, so they are inventory, flagged dormant-but-live.

| ID | Family | Client evidence (`FW/`) | Server evidence | Flag | Reachability in UwUChat |
|---|---|---|---|---|---|
| F34 | Knowledge base `GET /api/v1/knowledge-base/documents`, `PATCH …/{id}/toggle-active`, `POST …/index-all`, `POST …/index-cancel` (+ `documents`/`index_progress` events) | `FW/api/settings.ts:95-116`; panel `FW/components/panels/KnowledgeBasePanel.tsx`; **product call**: drag-drop toggle `UC/components/chat/ChatView.tsx:856-857`; panel mounted `UC/components/chat/panels/ChatPopupPanel.tsx:2,47` | RPC `ES/api/routes/rpc_kb.py:28,63,98,116`; indexing → RAG tasks (S0 §4.1 `rag_tasks`) + `PgVectorStore` `ES/llm/managers/agent/pgvector_store.py:105-189` (cosine `:159`) + embeddings F36 | list/toggle `works-on-sqlite`†; index/search `depends-on-postgres` (the **one** live pgvector query, S0 §2.1) + `depends-on-redis-celery` | **Live** (panel + drop handler). This family is the entire pgvector question (S0 verdict: BLOB+numpy). UwUChat sets `AIRUNNER_LLM_PERFORM_CONVERSATION_RAG=False` (`US/conf/settings.py:20`) — conversation RAG off, but KB documents still index/searchable via tools. |
| F35 | Downloads `POST /api/v1/downloads/huggingface`, `GET …/status/{job}`, `DELETE …/cancel/{job}`, `POST …/civitai/models|model|file|info|version-thumbnails`, `DELETE …/civitai/version-thumbnails` (+ `downloads`/`civitai_thumbnail` events) | `FW/api/downloads.ts:43-122`; `FW/api/settings.ts:136-141` (HF) | RPC `ES/api/routes/rpc_downloads.py:42-264` → `DownloadJobService` (`:26-30`); Celery `download_tasks` (S0 §4.1) | `depends-on-redis-celery` + `depends-on-hosted-service` (HF/CivitAI egress) | No product mount found for `DownloadManager/Tray` (`FW/features/edge/downloads/…`) → **dormant** in UwUChat. Node needs it only for the PKG §4.1 "download a recommended GGUF" flow — which should reuse this family server-side rather than inventing a new one. Offline: consent-gated (`allow_huggingface/civitai=false`). |
| F36 | Embeddings (indirect — no direct client call): document/email/query embedding behind F04/F31/F34; HTTP `POST /api/v1/embed/text` | No `UC/`/`FW/` call to `/embed/text` found | HTTP `ES/api/routes/embed_text.py:52,208` (contributed via `US/route_specs.py:146-150`); providers `US/embedding_provider.py:32,49-113` (OpenRouter `POST /v1/embeddings`), `:289-365` (`LocalE5EmbeddingProvider`, default now `"local"` `:346`, explicit `"openrouter"` only `:353-359`); project default `AIRUNNER_EMBEDDING_PROVIDER="local"` (`US/conf/settings.py:57`) | local `works-on-sqlite` (in-process); openrouter `depends-on-hosted-service` | PKG F-2. Packaging unknown carried from S0 §2.2: e5 weights staging + `tenseal` wheel per OS are **unknown** — feature must show "needs local embedding model" instead of falling back to cloud. |
| F37 | TTS `WS /api/v1/tts/ws` (`{type:"synthesize"}` → WAV frames); art/canvas/models: `GET /api/v1/models/active`, `POST …/load|unload`, `WS /api/v1/art/ws`, canvas RPCs | TTS `FW/features/tts/useTTSWebSocket.ts:2,20-26,142-154` + product copy `UC/api/chat.ts:121-245`; models `FW/api/client.ts:30-55` | TTS `ES/api/routes/tts.py:33,118` (specs:50-53); models RPC `ES/api/routes/rpc_models.py:12,66,167` + HTTP `models_status.py:93,141`; art WS `art_websocket.py:424` (specs:26-29) | TTS/models `works-on-sqlite` (process-local; model files on disk) | UwUChat disables SD/TTS/STT (`US/conf/settings.py:63-67`) and mounts no art/canvas UI → art/canvas **dormant**. TTS is *reachable* from chat voice actions (`ChatView.tsx:780` dynamic-imports `synthesizeTTS`) despite `AIRUNNER_TTS_ON=False` — node must accept-and-idle the socket (D-11). `models/load|unload` overlap the node's sidecar lifecycle — keep server as source of truth; supervisor must not fight it. |

### 2.8 Client-only / build-time egress (no node endpoint, still contract)

| Item | Evidence | Node rule |
|---|---|---|
| Sentry (browser) | `UC/main.tsx:10-12` (`VITE_SENTRY_DSN` → `Sentry.init`, no PII scrubber per PKG §2) | Build **without** `VITE_SENTRY_DSN`. A shipped DSN is a defect (PKG §2). |
| Remote avatar `<img>` fetch | `UC/utils/avatar.ts` remote-URL passthrough (PKG §2 A36, `:13-18` as cited there; body not re-opened here) | Seed data must contain no remote avatar URLs; §6 browser-phase DNS ledger asserts zero third-party fetches with default data. Proxy/block remains a GAP (PKG S3 minor) — server-side fix candidate, not done by forking the client. |
| PWA service worker + manifest | `UC/App.tsx` SW register (`/service-worker.js`); `UC/meta.json` PWA block (`/manifest.webmanifest`) | Node statics mount must serve both at same-origin root paths, or registration 404s (handled — `.catch` — but push F12 then silently dies; acceptable offline, must be *known*). |
| HOSTED-ONLY sidecars in Caddy shape | `deploy/Caddyfile`: `capsize-identity:8000` (`/oauth/*`, `/.well-known/*`, `/api/account/*`…), `capsize-social:8880` (`/api/social/*`) | **No `UC/` call to `/api/social/*` or identity `/api/*` paths was found** — the product client talks to identity only via F14+T4. Node omits both sidecars safely. If a future client build adds social calls, this row must be re-audited (§7). |

## 3. Cross-check against S0 and LOCAL_NODE_PACKAGING

### 3.1 Where this inventory agrees (no new work)

- **Substrate verdict holds from the client's side.** S0's core claim
  (1 live pgvector column/query, 7 JSONB, 0 JSON operators, FHE
  already portable) maps to exactly one client-visible family
  (F34). Every other † family is ordinary CRUD the client cannot
  distinguish by dialect — *provided* S1a/S1d land. D1 adds no new
  PG-only surface beyond S0 §1.4 (contacts upsert F31, credits
  RETURNING F24, `FOR UPDATE` F14/F15, ILIKE F20-tools, `public`
  schema F16/F22/F24).
- **Redis/Celery removal is client-invisible if events are preserved.**
  S0 §4.2's replacements (job table, in-process flags, DEK without
  relay) keep every client contract: F05 random-chatbot still
  returns `{chatbot_id, creation_status}` fast and completes via
  `async_object_creation`; F22 still streams `headlesscode_session`;
  F31 progress still readable. The client never names Celery/Redis.
- **PKG's one-origin loopback shape (§1.4) is what the client already
  wants.** Dev mode *is* one-origin-through-a-proxy (T1–T3 all
  resolve to the page host). The node is "prod build + dev topology".

### 3.2 Where PKG/S0 text is now stale (client evidence wins)

| # | Stale claim | Current-tree evidence | Consequence for D1 slices |
|---|---|---|---|
| X1 | PKG §0.1/§1.1: "No production static-UI serving in server today — grep `StaticFiles` = 0 hits"; statics = GAP S2 | `ES/api/server_helpers.py:9,117-135` now implements `_mount_static_files` (`AIRUNNER_STATIC_DIR`, `html=True`, mounted last). | S2 shrinks from "build statics serving" to "wire env + verify SPA fallback vs `/api/*` precedence + SW/manifest paths" (D1-2). Still needs a test: `StaticFiles(html=True)` fallback must not swallow unknown `/api/…` (would mask D-02 404s as 200 HTML). |
| X2 | PKG §1.1: embedded Postgres = "smaller honest slice", SQLite = fallback pending S0 | S0 verdict (SQLite, single-tenant) + this inventory (only F34 cares). | Read PKG §1.1/§1.4/§3 `db/`-cluster language as superseded by S0 §5. D1 slices assume SQLite. PKG §3 backup via `pg_dump` → SQLite `VACUUM INTO` (S0 §2.5). |
| X3 | PKG §2 F-2: embedding default `openrouter` | `US/embedding_provider.py:346` default is now `"local"`; `US/conf/settings.py:49-57` ships catalog/pricing/GeoIP **off** + local embeddings as project defaults. | F-1/F-2/F-6 mitigations partially landed *in the product overlay*. Node slices must not re-introduce hosted defaults via installer env; contract test asserts the overlay values survive node boot. (Engine-wide defaults may still differ — the *product* boot is what D1 tests.) |
| X4 | PKG §2 F-3: static default `MODEL_PROVIDER=OPENROUTER`, dialogue hook covers DIALOGUE only | Still true in substance (`US/ai_pipeline.py:19` "provider is always openrouter"; `US/dialogue_routing.py:61-66` hook + LAN default `:54-55`), but `CHAT_PROVIDER` now defaults `"local"` (`dialogue_routing.py:66`). | Unchanged slice (route *all* stages local), but acceptance wording must test non-dialogue stages (summarize/tools) for egress, not just chat replies. |
| X5 | `US/conf/settings.py:11-12`: "UwUchat runs exclusively in cloud (SaaS) mode — no local GPU / edge", `DEPLOYMENT="cloud"` | Contradicts the Local Node premise; client build default mirrors it (`VITE_DEPLOYMENT=cloud`, `UC/vite.config.ts:19`). | Server overlay must become env-selectable for node boots (D-10). Client `VITE_DEPLOYMENT=edge` is a *build* variable (one build per shape) — acceptable without forking source, but it means "same build, both backends" needs care: the dual-backend test (§6) runs the **edge-built** bundle against Postgres too, to prove deployment flavour ≠ DB flavour. |
| X6 | S0 §5 slice S1h assumes node env sets `AIRUNNER_REQUIRE_POSTGRES` unset (inert) | D1 confirms client-side irrelevance, but adds: test harness *requires* Postgres today (`US/server/tests/conftest.py` `_require_postgres` + `resolve_test_database_url`, opened §0). | Dual-backend tests cannot reuse `conftest._db` for SQLite — new fixture path needed (D1-1). S0 S1c already says "extended, not bypassed" for the guard; D1 makes that concrete (§6.1). |

### 3.3 What neither doc covers (D1-new)

Path-spelling/transport mismatches that fail **on Postgres today**
(F05 greeting, F32 pricing-health, F25 rooms, F05 proactive-trigger),
the `BASE_URL` prod fallback to `localhost:8188` (§1.1), the Spotify
`FS_BASE`-inside-RPC trap (§1.1), and the possible
`/api/v1/admin/admin/jobs` double prefix (F33). A Local Node that
"only" does S0+PKG work would faithfully reproduce these hosted bugs
on loopback. §4 lists them as server-side fixes so parity means
*working* parity, not bug-for-bug parity — each is flagged whether
hosted behaviour changes.

## 4. Contract divergences a Local Node must fix server-side (no client forks)

Rule: the client build is frozen. Every fix below is server code,
server config/env, installer seeding, or build-time `VITE_*` values
(packaging inputs, not source forks). "Hosted impact" states whether
the fix also changes hosted/compose behaviour (all should be
backwards-compatible there).

| ID | Divergence (evidence) | Server-side fix | Hosted impact |
|---|---|---|---|
| D-01 | **One-origin + prod base.** Prod `BASE_URL` falls back to `http://localhost:8188` (`UC/types/api.ts:3-4`); bare-`/api` fetches use page origin; `wsHost()` uses `VITE_API_BASE_URL` else `location.host` (`client-base.ts:32-39`). Split-origin serving breaks a subset per family. | Node serves statics+HTTP+3 WS on one loopback origin; build with `VITE_API_BASE_URL=http://127.0.0.1:<port>` (or bind 8188 — not recommended); set `AIRUNNER_STATIC_DIR=<client/dist>` (`server_helpers.py:117-135`); supervisor records chosen port in `node.json` (PKG §1.4 port-busy rule) and the *launcher* opens that origin — the already-built bundle cannot learn a runtime port, so port must be fixed at build/install time or the bundle rebuilt per install. **Decide: fixed default port with install-time rebuild on conflict, vs always-8188.** Recommend fixed `127.0.0.1:8188` *for the API origin value* to match the shipped fallback, with PKG's `:8080` treated as superseded — or rebuild. Either way, pick one and test it; do not ship "any port" claims. | None (new boot profile). |
| D-02 | **Greeting path mismatch.** Client RPCs `POST /api/v1/llm/uwu-greeting` (`UC/api/chat.ts:313-317`); server registers only `POST /api/v1/llm/chatbot-greeting` (`rpc_handlers.py:78`). Dispatcher 404s (`events_rpc.py:164-168`). | Register an additional `@_rpc_register("POST", "/api/v1/llm/uwu-greeting")` alias to the same handler. Keep the old path. Add both to contract test. | Fixes hosted too (currently broken or dead code — either way alias is safe). |
| D-03 | **Pricing-health via wrong transport/path.** Client sends RPC `GET/POST /api/v1/admin/pricing-health[/fix]` (`PricingHealthTable.tsx:37-38`); RPC registry has `GET /api/admin/token-usage/pricing-health` (`_health_routes.py:19`); HTTP has the client's path (`admin_health_routes.py:57,125`) but `request()` never uses HTTP. | Register RPC aliases `GET/POST /api/v1/admin/pricing-health[/fix]` delegating to the same logic. Audit for siblings: every `request()` path must exist in the RPC registry — add a CI check that diffs client `request("…", "/…")` literals against `_rpc_routes` (D1-7). | Fixes hosted admin panel. |
| D-04 | **Dead client calls with no server handler**: `GET /api/v1/rooms/{id}/catch-up` (`useRoomCatchup.ts:29`), `POST /api/v1/llm/proactive-trigger` (`UC/api/proactive.ts:12`). Searched `ES/`,`US/`,`AS/`,`FSX/` — absent. | Owner decision per endpoint: (a) implement server-side, or (b) accept permanent 404 parity and record as known-dead so the contract test *expects* 404 on both backends. D1 recommends (b) for rooms (no other rooms surface exists) and (a)-or-(b) for proactive-trigger only if the superuser UI exposes it (caller search: only the api module — UI reachability untraced, §7). Do **not** silently implement rooms. | (b) = none. |
| D-05 | **Absent-dependency families must answer, not vanish.** FastSearch status poll (F30, 30s), push key (F12), celery inspect (F33), Spotify-without-FastSearch (F26), TTS-off (F37). If the node profile simply doesn't mount these, the client gets 404/close loops and console spam; worse, `useWebPush`/`FastSearchIndicator` failures are indistinguishable from "node down". | Node boot profile mounts *stub-honest* handlers: FastSearch `configured:false,healthy:false`; push key → typed disabled body (client already handles missing key path — verify); celery workers → `[]`; Spotify status → disconnected. Stubs live behind the same paths/transports. This is presentation of degraded state, not fake success: bodies must say unconfigured/offline. | None if gated to local profile; stubs must never shadow real handlers in compose. |
| D-06 | **Hosted-account assumptions in auth UX**: email verification/reset (SMTP), OAuth buttons (F17), waitlist/invite gate (`AS/routes.py:104-193`), GeoIP (PKG F-6), dev seed accounts (PKG §0.1 `AIRUNNER_ALLOW_DEV_SEED`). | Node profile: `SIGNUP_MODE=open` (already product default), no invite env, `AIRUNNER_ALLOW_DEV_SEED=0`, capabilities all-false, GeoIP local bypass (S3), verification email either (i) auto-verified local accounts server-side or (ii) verification step satisfied by recovery-key setup — **owner must pick**; email-token reset returns typed "use recovery key" guidance when no mailer configured. Client already has both pages; server responses steer between them. | Gated to local profile. |
| D-07 | **Superuser/economy semantics assume hosted multi-tenancy**: code-mode (F21), admin/cost (F32), jobs (F33) are superuser-gated; code-credits (F24) assume prepaid USD; quota (F16) already unlimited (good precedent). | Node seed creates the single owner account as superuser; credits default to unlimited/local mode server-side (balance reads return a stable non-blocking value; debits recorded but non-gating) **or** credits feature-flagged off with F22 checks short-circuiting — pick one, document in node profile. Never require a top-up HTTP call with no client UI to reach chat. | None (profile-gated). |
| D-08 | **Substrate leftovers the client can observe**: dead semantic bridge (F04 note), `public`-schema models (F22/F24 + engine `pipeline_config`), JSONB/UUID types (F08/F18/F32), contacts upsert (F31), `FOR UPDATE` (F14/F15), ILIKE (F20 tools). | Exactly S0 S1a/S1c/S1e — D1 adds only the *client-observable* acceptance: identical JSON bodies (incl. UUID string form, JSON object round-trip, `turns_used` counts) on both dialects (§6). Delete/re-point the dead bridge; do not port it. | Variants keep PG identical (S0 design rule). |
| D-09 | **Background-work contracts**: F05/F22/F31/F34/F35 enqueue→event flows; DEK relay; mailbox lock; 2s poll; progress hashes (S0 §4.1 inventory). | S0 S1f/S1g in-process runner + event stores in DB/memory. Client-observable invariants to preserve: fast RPC ack shapes, event names/payload keys (`async_object_creation`, `headlesscode_session`, `documents`, `index_progress`, `downloads`), progress field names (`status/current/total/label/error`). | Compose keeps Celery behind `AIRUNNER_TASK_RUNNER` selector (S0 S1f). |
| D-10 | **Deployment flavour hardcoding**: server `DEPLOYMENT="cloud"` (`US/conf/settings.py:12`) disables edge behaviours (FS watchers `server_helpers.py:79-92`, etc.); client `VITE_DEPLOYMENT` default `"cloud"`. | Server: make overlay value env-overridable for node boots (e.g. installer env wins over project overlay — follow the existing `SIGNUP_MODE` precedence pattern `AS/routes.py:110-124`). Client: node build `VITE_DEPLOYMENT=edge`. Audit every `is_cloud()`/watcher/object-storage branch for node correctness (file ingestion on/off is a product decision for F34/F35). | Hosted keeps `cloud`. |
| D-11 | **Disabled-media sockets**: TTS reachable from UI while `AIRUNNER_TTS_ON=False` (F37); STT/art sockets mounted regardless (specs). | Disabled services accept the WS then close with a typed frame / never synthesize — matching whatever hosted-with-TTS-off does today (probe in D1-1; currently **unknown**). Must not 404 the route (client has no 404 handling distinct from network failure). | None. |
| D-12 | **Spotify FS_BASE + FastSearch split-brain** (§1.1, F26/F30): client can be built to prefix RPC paths with a FastSearch origin; server *also* proxies to FastSearch. | Node build: `VITE_FASTSEARCH_BASE_URL=""` (empty). Server: `FASTSEARCH_BASE_URL` unset/empty ⇒ F26 proxy returns disconnected bodies immediately (no DNS hang). Document that client-side FS_BASE is deprecated; do not set it in any shipped build. | None. |

Explicit non-divergences (checked, no fix): RPC query-string merging
(`events_rpc.py:150-160`) already handles the client's `?chatbot_id=`
style; most-specific-route wins (`:178-205`) already protects
`/singleton` vs `/{id}`; dual RPC+HTTP families (F21/F22/F27/F28/F29)
already meet the "both transports" bar; quota is already tierless.

## 5. Card-sized slices (dependency order)

Sizes: S ≤ ~1 day, M = few days, L = ~1–2 weeks incl. tests.
S0 slices (S1a–S1j) are prerequisites, not repeated — D1 slices sit
on top and are numbered D1-1…D1-8. Each leaves compose/Postgres green.

| Slice | Size | Depends on | Work (server/packaging only) | Done when |
|---|---|---|---|---|
| **D1-1 Contract harness + registry census** | M | — (first; everything else asserts through it) | New test package (suggest `US/server/tests/contract/`): (a) boot app against a *disposable* DB via env-selected URL (new fixture beside `conftest._db`, guard extended not bypassed — §6.1); (b) WS-RPC + HTTP test clients speaking T1/T2 exactly as the browser does (token query, `{"type":"rpc"…}`); (c) machine-readable census: dump `_rpc_routes` + FastAPI routes to JSON; (d) probe-and-record current behaviour for D-02/D-03/D-04/D-11/F33-prefix unknowns (turn §7 items into facts). | Census artifact committed; F01/F02/F20 smoke passes on Postgres; the five probed unknowns have recorded status/body in test output. |
| **D1-2 One-origin node boot profile** | M | S0 S1h (supervisor), D1-1 | Boot profile env bundle: `AIRUNNER_STATIC_DIR`, single loopback bind, fixed API origin decision (D-01), `VITE_DEPLOYMENT=edge` build docs, `DEPLOYMENT` env override (D-10), seeded `settings.ini` deny-all + `consent_shown=false` (PKG F-10), no VAPID/Stripe/provider secrets, `AIRUNNER_ALLOW_DEV_SEED=0`. Verify SPA fallback doesn't swallow `/api/*` 404s; SW + manifest served. | Built bundle served from node origin loads, logs in (seeded owner), F02 bootstrap fields all present; unknown `/api/v1/nope` returns JSON 404 not `index.html`; browser-phase fetch ledger = same-origin only. |
| **D1-3 RPC alias fixes** | S | D1-1 | D-02 greeting alias, D-03 pricing-health RPC aliases. Both one-decorator fixes + regression tests through T1. | Client paths return non-404 via WS-RPC on Postgres *and* SQLite; old paths still pass. |
| **D1-4 Local auth completion** | M | S0 S1e, D1-2 | D-06: single-tenant register/login/refresh/delete (S1e), GeoIP local bypass, capabilities all-false proof, email-verification owner decision implemented, recovery-key flow (F15) end-to-end offline, data-export round-trip. | Fresh node: register→login→chat (F03 local)→logout→recovery-key reset→login, network denied; delete-account purges rows (no `DROP SCHEMA`); compose auth tests green. |
| **D1-5 Degraded-honest stubs + superuser seed** | S–M | D1-2 | D-05 + D-07 + D-11: FastSearch/push/celery-inspect/TTS-off answers; owner-as-superuser seed; credits local mode. All profile-gated. | Offline node UI: FastSearch pill shows unconfigured (not spinner-forever), push toggle off, admin panels load (empty), code-mode toggle works for owner, no console 404 loop beyond one typed response per poll. |
| **D1-6 Background contracts on the job runner** | L | S0 S1f/S1g, D1-1 | D-09: port F05/F22/F31/F34/F35 enqueue+event flows to in-DB runner with identical ack/event/progress shapes; headlesscode 2s poll → armed timer; DEK-in-process. | Random-chatbot, KB index, download (mock upstream), headlesscode session (fake dashboard — reuse `US/server/tests/fakes_headlesscode.py` pattern) complete via events with Redis down + port 6379 blocked; browser-close-mid-generation still completes (the F05 promise). |
| **D1-7 Client↔registry drift gate (CI)** | S | D1-1 census | CI job: extract `request("METHOD","/path")` + `fetch("/api…")` literals from `UC/`+`FW/`+`AC/` sources, diff against census; fail on client path with no handler on its transport (allowlist = D-04 known-dead, explicitly listed). | Seeded fake client path fails CI by name; current tree passes with only the D-04 allowlist. |
| **D1-8 Dual-backend contract suite (the D1 acceptance)** | M | S0 S1a–S1e, D1-1…D1-6 | §6 suite run twice (Postgres URL, SQLite file) with golden-body comparison; wire into CI as two jobs sharing one test module. Includes F19 bundle export-on-PG → import-on-SQLite (and reverse) round-trip. | §6.3 checklist green on both; diff report (normalized bodies) empty outside allowlisted volatile fields. |

Ordering note: D1-3 can land immediately (hosted bugfix, no node
dependency). D1-7 should land before D1-8 so the suite can't silently
shrink. S0 S1j (sqlite-vec) stays conditional and does not block D1.

## 6. Dual-backend contract test design

Goal: *the same built client contract, exercised over the wire,
produces the same observable behaviour on Postgres (hosted shape)
and SQLite single-tenant (node shape).* Unit tests of handlers in
isolation do not count — D-02/D-03 exist precisely because handlers
were tested without the transport the client uses.

### 6.1 Harness

- **Two fixtures, one suite.** Parametrize by `AIRUNNER_DATABASE_URL`
  + `AIRUNNER_DB_TENANCY` (`multi`/hosted-default vs `single`):
  `pg` = disposable Postgres (existing guard:
  `US/server/tests/conftest.py` `AIRUNNER_TEST_DATABASE_URL` +
  distinct-from-app-DB check — keep verbatim for the PG leg);
  `sqlite` = `sqlite:///<tmp>/contract.db` created via the S1d
  baseline path (never via replaying PG migrations). The guard's
  `_require_postgres` must be *extended* to accept the sqlite leg
  only under an explicit new env (e.g.
  `AIRUNNER_CONTRACT_SQLITE=1`), never by weakening the PG guard.
- **Wire-level clients.** (a) WS client: connect
  `/api/v1/events?token=`, await `bootstrap`, send
  `{"type":"rpc",id,method,path,body}` exactly as
  `WsApiClient.ts:586` does (including query-string-in-path cases);
  collect `{"type":"event"…}` frames. (b) HTTP client with
  `Authorization: Bearer` for T2 families. (c) LLM-stream client for
  F03 with a **fake local model upstream** (loopback stub speaking
  the Ollama-compatible shape) so generation is deterministic and
  offline on both legs. No test may require internet: hosted
  families (F11/F17/F26–F30/F35-upstreams) are tested in
  *unconfigured* mode (typed disconnected/offline bodies) plus,
  where a fake exists (headlesscode fakes), in fake-upstream mode.
- **Golden-body comparison.** Each case records `(transport, method,
  path) → (status, normalized_body, events[])` per backend, then
  diffs. Normalization allowlist (volatile only): ids, timestamps,
  tokens/JWTs, recovery keys, `cached_at`, port numbers, UUIDs
  (format-checked, value-masked). Everything else — key sets, types,
  error strings/`error_code`s, counts — must match exactly. A diff
  is a failure, not a snapshot update, until triaged into §4.
- **Seed parity.** Both legs seed through the *public API* (register
  owner → create chatbot via F08 → converse via F03-fake → …), not
  by inserting rows, so seeding itself tests F13/F08/F04. Superuser
  granted via the same seed path the node installer uses (D1-5).

### 6.2 Case matrix (minimum; one row = one test function, both legs)

| Area | Cases (assert status + normalized body + events) |
|---|---|
| Transport | F01 health (HTTP+RPC); unknown RPC path → 404 envelope; unknown HTTP `/api/…` → JSON 404 (not SPA HTML, D1-2); unauthenticated RPC → same 401/403 body; `encryption_session_expired` shape (locked DEK read). |
| Bootstrap/settings | F02 all four fields present + equal to F08 singleton/query reads; F08 CRUD per exposed resource used by product (`User`, `Chatbot`, `ApplicationSettings`, `LanguageSettings`, `ProjectSetting`); F08 quota route; F09 privacy get/put round-trip; F10 profile-image round-trip (small + near-limit payload). |
| Chat | F04 create/list/session/select/thread/previews/truncate/delete-message; F03 stream a fake-model turn (tokens, mood, persistence after reconnect); F05 generate-character, generate-uwu-identity, **both greeting spellings** (D-02), create-random-chatbot ack+event (D1-6); F06 models/presets/bootstrap lists; F18 status/block/report/posts/items/cards. |
| Auth/account | F13 register/login/refresh/me/logout/change-password/agree-tos/delete; invite-required; F15 recovery-key lifecycle + reset; F14 config disabled-shape (+ link/login clean 4xx when disabled); F16 quota unlimited shape (HTTP); F17 capabilities all-false; data-export body keys. |
| Product | F19 list/bundle/import + cross-backend round-trip (export PG→import SQLite, export SQLite→import PG, bundle JSON deep-equal modulo ids); signed-bundle verify with node instance key; F20 calendar/journal/productivity lists (incl. empty); F21 code-mode get/put (owner) + 403 (non-owner on PG leg); F22 projects CRUD + session detail/message against fake dashboard + event frames; F23 policy get/post/classify + consent with agent absent (`available()=False` path); F24 balance/topup (admin) + debit non-gating in local mode. |
| Integrations (unconfigured) | F26–F29 status/disconnected shapes; F28 dual-transport equality (same path via RPC and HTTP → same body); F30 status unconfigured shape; F11 geocode/weather offline typed failure (no hang: assert elapsed < bound with DNS blocked); F12 push disabled shape. |
| Admin | F32 events+context, call-chain via **both** spellings/transports, cost-by-turn (HTTP), token-usage summaries, pipeline-config/stages CRUD, pricing-health via **client's RPC path** (D-03), openrouter-models list (sync = offline-gated error); F33 jobs list/cancel on job-table, celery-inspect empty shape, admin-calendar. |
| Framework | F34 KB list/toggle; index-all→search fixture corpus: top-k ids equal, scores within float tolerance (S0 S1b criterion); F35 download start/status/cancel against local fake file upstream (no HF/CivitAI egress); F37 TTS socket disabled behaviour; models list/load/unload against fake sidecar where feasible, else list-only + typed errors. |
| Substrate proofs (SQLite leg only) | Data dir = one `*.db` (+wal/shm); no listener on 5432/6379; `import redis/celery` not executed in local profile (import hook assert, per S0 S1g); restart preserves decrypted history (F04 thread equal before/after); pre-migration snapshot exists after version bump (S1d). Extends PKG §6 / S0 acceptance — run those steps too, don't replace them. |

### 6.3 Pass criteria & CI shape

- Both legs green; normalized diff empty; D-04 known-dead paths
  return identical 404s on both (listed explicitly in the test, so
  implementing one later *fails* until the expectation is updated —
  deliberate tripwire).
- CI: `contract-pg` (service-container Postgres, existing guard env)
  + `contract-sqlite` (no services, network denied) running the
  identical module; plus D1-7 drift gate as a fast pre-job.
- Runtime budget: SQLite leg must run without Docker (that's the
  point). PG leg reuses whatever the repo's current test-DB
  provisioning is — D1 does not change it.
- Failure triage rule: a cross-backend diff is filed as a §4-style
  divergence with the two bodies attached; never fixed by editing
  the client or by widening normalization without review.

## 7. Unknowns — anything not traced to an opened body

Named here so no reader mistakes silence for coverage. Each needs a
runtime probe (D1-1) or an owner decision, not more grep.

1. **F25 rooms / F05 proactive-trigger**: no server handler found.
   Whether hosted prod serves them from a component outside the
   searched trees (another extension/repo) is **unknown**. Probe
   the running compose stack before choosing D-04 (a) vs (b).
   UI reachability of `forceProactiveMessage` also untraced.
2. **F32 pricing-health RPC miss**: inferred 404 from registry
   contents + exact-match dispatcher; not runtime-probed. (Same
   caveat, weaker: F18's five wrapped `_rpc_register` path strings
   in `rpc_chatbot_status.py` were matched by family, not read
   char-by-char.)
3. **F33 jobs HTTP path**: possible `/api/v1/admin/admin/jobs`
   double prefix (mount + route both contain `admin`). Probe both
   spellings; contract test pins whichever is real + RPC path.
4. **Spotify `FS_BASE` set-value behaviour**: whether
   `urlsplit(full_url).path` rescue makes a set
   `VITE_FASTSEARCH_BASE_URL` accidentally work over RPC is
   unprobed. Node build keeps it empty regardless (D-12).
5. **`useBlueskyPosts` import name**: hook imports `fetchBlueskyPosts`
   (`UC/hooks/useBlueskyPosts.ts:2`) while `UC/api/bluesky.ts`
   exports `getBlueskyPosts` (`:69`) in the lines opened — possible
   re-export alias below the opened window or a dead hook. Verify
   before relying on F29 posts coverage.
6. **Generated-image URL embedding (F25)**: no `UC/` fetch for
   `/api/v1/uwuchat/images/…`; presumed `<img src>`/markdown URLs in
   message bodies. Auth model for those GETs (cookie? token query?
   same-origin img without header?) untraced — matters for node
   statics/auth interaction.
7. **RPC payload ceilings**: max WS message size for F10 base64
   banners / F19 large bundle-adjacent payloads — no limit found in
   opened dispatcher code; server/proxy defaults **unknown**.
8. **Email UI driver (F31)**: zero `UC/` callers; whether framework
   settings or another product surface drives connect/sync was not
   traced beyond `UC/`. Node-absent email is safe for *this* client
   only.
9. **TTS-off socket behaviour (D-11)** and **push-disabled client
   handling (F12)**: current hosted behaviour unprobed.
10. **`ProjectSetting` resource exposure site**: bootstrap (F02)
    requires it; framework frozenset (`_registry.py:18-34`) lacks
    it, so product code exposes it somewhere not opened here.
    Node boot must prove exposure (F02 field-presence test covers
    it indirectly).
11. **Packaging unknowns inherited from S0** (not re-litigated):
    `tenseal`/e5 weights per OS (S0 §2.2), bundled SQLite
    `RETURNING` support (S0 §2.3), ILIKE Unicode semantics (S0
    §1.4), local account model (one household vs multi-account,
    S0 D4). D1's test design (§6) is where the middle two get
    answered; the outer two are owner/packaging decisions.
12. **Social/identity sidecar client surface**: no `/api/social/*`
    calls in current `UC/`; future builds unknown (§2.8).

## 8. Appendix — server surface with no audited-client caller (keep-or-drop is a product call, not D1's)

Listed so node-profile pruning doesn't happen by accident. Presence
here ≠ dead code (CLI, tools, other products, or §7-untraced UIs may
call them): Twitch (`US/twitch/routes.py`, prefix `/api/v1/twitch`,
`route_specs.py:55-59`); newspaper (`US/newspaper/routes.py:68-206`
— note: **absent from `US/route_specs.py`** in the opened file;
mount path unknown); email stats/connect (F31); code-credits HTTP
(F24); portable signed/instance-key (F19); Stripe + promotions +
waitlist-admin (`AS/stripe_routes.py`, `promotion_routes.py`,
`waitlist_routes.py`; specs:104-114 — `AC/admin-api.ts:12,207`
*does* call `/api/v1/auth/admin` + `/api/v1/auth/waitlist` from the
auth extension's own admin UI, which is outside `UC/` but inside
the shipped bundle via `virtual:extensions` — node profile must
decide whether that admin UI ships; if it does, these move into
§2.3 scope); Discord gateway lifecycle (no HTTP family; DB-row
driven, PKG F-7); art/canvas/STT/image-file routes (specs:26-79,
dormant per F37); daemon WS bridges
(`art_daemon_ws.py`, `tts_daemon_ws.py` — server-to-daemon, not
browser contract).

---

*Evidence rule for successors: update this file's line cites when
you touch a cited body, and let D1-7's drift gate — not memory —
keep §2 complete.*
