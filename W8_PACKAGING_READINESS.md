# W8 — Local Node packaging readiness (read-only)

Repo: `/home/joe/Projects/airunner`. No repo file modified.
Sources read in full: `projects/uwuchat/LOCAL_NODE_PACKAGING.md` (PKG),
`LOCAL_ARCHITECTURE.md` (ARCH), `D1_CONTRACT_DIFF.md` (D1),
`S0_SUBSTRATE_SPIKE.md` §5–§6 (S0). Code bodies opened are cited
`path:line`; search was used only to locate candidates.

## 0. Cross-doc conflict that frames everything

PKG §1.1 recommends embedded user-space Postgres. That is **stale**:
D1 §3.2-X2 records S0's verdict (SQLite, single-tenant) superseding
PKG §1.1/§1.4/§3, incl. backup `pg_dump` → SQLite `VACUUM INTO`.
All slices below assume the S0 SQLite substrate. PKG §0.1's "no
production static-UI serving" is also stale (D1 §3.2-X1):
`server/src/airunner_engine/api/server_helpers.py:117-135`
implements `_mount_static_files` (`AIRUNNER_STATIC_DIR`, `html=True`,
mounted last at `/`) — verified by opening the body.

## 1. Dependency-ordered implementable slices

IDs keep their source-doc names (PKG S*, S0 S1*, D1 D1-*). "Files"
were verified to exist on disk 2026-10-31 (existence-checked; bodies
opened where cited below). New paths are marked NEW (verified absent:
`projects/uwuchat/local_node/` does not exist).

### P0 — D1-1 Contract harness + registry census (first; no deps)
- Entry: none. Everything else asserts through it (D1 §5).
- Files: NEW `projects/uwuchat/server/tests/contract/` beside
  `projects/uwuchat/server/tests/conftest.py` (exists; its
  `_require_postgres` guard must be *extended*, D1 §6.1); dump
  `_rpc_routes` from `server/src/airunner_engine/api/routes/events_rpc.py`
  (`_rpc_register:124-142`, `_dispatch_rpc:145-175` per D1 §1-T1).
- Exit: census JSON committed; F01/F02/F20 smoke green on Postgres;
  §2 probes U2/U3/U9 below recorded as facts (D1 §5 D1-1 "Done when").

### P1 — D1-3 RPC alias fixes (parallel with P0; hosted bugfix)
- Entry: D1-1 harness to regression-test through WS-RPC (T1).
- Files: greeting alias beside
  `server/src/airunner_engine/api/routes/rpc_handlers.py:78`
  (only `POST /api/v1/llm/chatbot-greeting` exists; client sends
  `/uwu-greeting`, D1 D-02); pricing-health RPC aliases delegating to
  `server/src/airunner_engine/api/routes/token_usage_routes/_health_routes.py:19`
  (see probe U2).
- Exit: both client spellings non-404 via WS-RPC on PG and SQLite;
  old spellings still pass (D1 §5).

### P2 — S1a Dialect-variant types (S0 §5)
- Entry: S0 decision accepted (owner D1, §3 below) — merge-gating only.
- Files (exist): `server/src/airunner_engine/database/db/column.py`,
  `.../database/session.py`, the 7 JSONB models named in S0 §5-S1a
  under `.../database/models/`.
- Exit: `create_all` on in-memory SQLite in a unit test; PG
  `create_all` diff empty (S0 §5).

### P3 — S1b Vector store port (Wave-8 vector, see §4)
- Entry: S1a variant for `document_chunk`.
- Files (exist): `server/src/airunner_engine/llm/managers/agent/pgvector_store.py`,
  `.../database/models/document_chunk.py`, dead query in
  `.../llm/managers/prompt_builder/per_turn_bridge_semantic.py`
  (remove/re-point, do not port — D1 D-08, S0 §7 adjacent defect).
- Exit: RAG index+search tests pass on SQLite (brute force, capped)
  and PG; scores match within float tolerance on fixture corpus (S0 §5).

### P4 — S1c Query-site portability
- Entry: S1a. Files (exist): `projects/uwuchat/server/email/contacts.py`,
  `projects/uwuchat/server/code_credits_service.py` (`.returning` at
  `:93` per D1 F24), 8 `with_for_update` + 8 ILIKE sites (S0 §1.4).
- Exit: contacts-upsert/credits/calendar-ILIKE tests on both dialects;
  test-DB guard extended not bypassed (S0 §5). Also settles probes
  U11-b/c.

### P5 — S1d SQLite baseline + setup (largest substrate slice)
- Entry: S1a–S1c. Files (exist):
  `server/src/airunner_engine/database/setup_database.py` (+
  `setup_migrations.py`, `setup_public.py`, `setup_shared.py` per S0 §5).
- Exit: fresh `sqlite:///` data dir → full schema; inspector parity
  test vs PG head green; re-run no-op; pre-migration snapshot on
  version bump (S0 §5).

### P6 — S1e Single-tenant auth
- Entry: S1d. Files (exist): `extensions/auth/server/routes.py`
  (provisioning `:469-512` per S0/D1 F13), `extensions/auth/server/routes_admin.py`
  (delete `:403-431`). S0 §7 warns these bodies were line-cited only —
  open fully before editing.
- Exit: register→login→logout→delete on SQLite single mode, no
  `DROP SCHEMA`; compose multi-tenant auth tests green (S0 §5).

### P7 — S1f In-process job runner + S1g Redis-surface removal (Wave-8 job runner, §4)
- Entry: S1d (job table needs baseline). Required under *either* DB
  (S0 §4.2/§5 note).
- Files: NEW `server/src/airunner_engine/tasks/job_runner.py` +
  job model; exist: `server/src/airunner_engine/tasks/celery_app.py`
  (kept behind `AIRUNNER_TASK_RUNNER` selector, D1 D-09),
  `projects/uwuchat/server/headlesscode_event_store.py`,
  `projects/uwuchat/server/uwu_creation_event_store.py`,
  `projects/uwuchat/server/routes/admin_jobs_routes.py` (re-point at
  job table; see probe U3).
- Exit S1f: all 19 jobs enqueue→claim→succeed/fail/retry in-process;
  no `celery` import with `AIRUNNER_TASK_RUNNER=inprocess`.
  Exit S1g: local boot with Redis unset + port 6379 blocked; no
  `import redis` executed (import-hook assert) (S0 §5).

### P8 — PKG S3 Offline master gate + F-fixes (can start before P2 finishes, PKG §7)
- Entry: none (engine gates help every shape).
- Files (exist): `server/src/airunner_engine/downloads/policy.py`
  (allow-all defaults `:12-41` per PKG §2),
  `projects/uwuchat/server/ai_pipeline.py`,
  `projects/uwuchat/server/dialogue_routing.py` (DIALOGUE-only hook
  `:54-66,122-149`; LAN default daemon URL `:54-55` per D1 F03),
  `projects/uwuchat/server/conf/settings.py` (`DEPLOYMENT="cloud":12`,
  `AIRUNNER_TTS_ON=False:65-67` per D1), `projects/uwuchat/lifecycle.py`.
- Exit: EGRESS jail test green for default config, xfails cite F-ids;
  hosted behaviour unchanged with offline flag unset (PKG §7-S3).
  Note D1 §3.2-X3: product overlay already defaults local embeddings
  + catalog/GeoIP off (`embedding_provider.py:346`, `conf/settings.py:49-57`)
  — node boot must not re-introduce hosted defaults.

### P9 — S1h Supervisor + D1-2 one-origin node boot (incl. PKG S2 statics wiring)
- Entry: P5, P6, P7, P0; owner decision D-01 (§3) for the port value.
- Files: NEW `projects/uwuchat/local_node/`; exist:
  `server/src/airunner_engine/api/server_helpers.py:117-135` (statics),
  `projects/uwuchat/client/vite.config.ts`, `projects/uwuchat/client/main.tsx`
  (build without `VITE_SENTRY_DSN`, PKG §2), `projects/uwuchat/lifecycle.py`.
- Exit: clean data dir → `/health` 200 → built UI at loopback origin
  logs in; unknown `/api/v1/nope` returns JSON 404, not `index.html`;
  F02 bootstrap fields all present (D1 §5 D1-2). `StaticFiles(html=True)`
  swallowing `/api/*` 404s is the named risk (D1 §3.2-X1).

### P10 — D1-4 Local auth completion
- Entry: P6, P9; owner decision D-06 (§3).
- Files (exist): `extensions/auth/server/routes.py`,
  `extensions/auth/server/recovery_routes.py` (F15, D1 §2.3),
  `extensions/auth/server/oauth_capabilities_routes.py` (F17).
- Exit: network-denied register→login→chat→recovery-key reset→login;
  capabilities all-false (not 404); delete purges rows (D1 §5).

### P11 — D1-5 Degraded-honest stubs + superuser seed
- Entry: P9; owner decision D-07 (§3) for credits semantics.
- Files (exist): `server/src/airunner_engine/api/routes/rpc_push.py`
  (probe U9), `projects/uwuchat/server/routes/admin_jobs_routes.py`,
  `server/src/airunner_engine/api/routes/tts.py` (probe U9),
  `projects/uwuchat/server/code_credits_service.py`.
- Exit: offline UI shows unconfigured/disabled bodies, admin panels
  load empty, owner code-mode works, no 404 poll loops (D1 §5).

### P12 — D1-6 Background contracts on the job runner
- Entry: P7, P0. Files (exist):
  `projects/uwuchat/server/routes/random_chatbot_rpc.py` (F05),
  `projects/uwuchat/server/headlesscode_service.py` (F22),
  `projects/uwuchat/server/tests/fakes_headlesscode.py` (fake upstream).
- Exit: random-chatbot/KB-index/download/headlesscode complete via
  events with Redis down; ack/event payload keys unchanged (D1 D-09).

### P13 — D1-7 Drift gate → P14 D1-8 Dual-backend suite (D1 acceptance)
- Entry: P0 census (P13); P2–P6 + P9–P12 (P14).
- Exit P13: seeded fake client path fails CI by name; tree passes
  with only the D-04 allowlist. Exit P14: D1 §6.3 checklist green on
  PG + SQLite; F19 bundle PG→SQLite and reverse round-trip equal.

### P15 — PKG S4 Models + secrets (GGUF sidecar, e5, keyring)
- Entry: P9 (supervisor owns sidecar), P8 (offline gate).
- Files (exist): `server/src/airunner_engine/cloud/llm/model_builders.py`,
  `projects/uwuchat/server/embedding_provider.py`,
  `projects/uwuchat/server/dialogue_routing.py:54-59`
  (`UWUCHAT_CHAT_DAEMON_URL/MODEL`); reference (sibling repo, exists):
  `/home/joe/Projects/airunnerdesktop/packaging/linux/stage-sidecars.sh`.
  Engine has **no keyring code today** (PKG §4.2 GAP S4).
- Exit: PKG §6 steps 3–5, 10; `grep -r OPENROUTER <data>` finds no
  key material; keys only in OS keyring (ARCH:83-84).

### P16 — PKG S5 Bundle + installers (the packaging build proper)
- Entry: P9 bootable node, P14/P15 for a *shippable* bundle (bundle
  mechanics alone need only P9, §4).
- Files (exist): `projects/uwuchat/desktop_companion/packaging/build_onedir.py`,
  `uwuchat.spec`, `verify_bundle.py`, `linux/`, `windows/` (listed on
  disk); `projects/uwuchat/desktop_companion/pyproject.toml`;
  NEW `packaging/macos/`; reference (exists):
  `/home/joe/Projects/airunnerdesktop/packaging/linux/{services-bundle-spec.toml,install.sh,upgrade.sh,uninstall.sh}`.
- Exit: four artifacts install per-user on clean VMs;
  `verify_bundle.py --net-off` extended to boot the node →
  `VERIFY PASS`; PKG §6 steps 1–3 per OS.

### P17 — PKG S7 Backup/export UI; P18 PKG S8 compose variant; P19 PKG S6 updates; P20 PKG S9 egress CI
- S7 files (exist): `projects/uwuchat/server/portable_routes.py`,
  `projects/uwuchat/server/portable/` (export API [EXISTS], PKG §3);
  exit = PKG §6 step 8, backup contains no secrets (asserted).
- S8 files: NEW `docker-compose.local-node.yml` +
  `projects/uwuchat/.env.local-node.example`; exist:
  `docker-compose.yml`, `scripts/docker.sh` (must NOT be reused:
  it prompts for an OpenRouter key, PKG §0.1/§5.4);
  exit = PKG §6 run with `internal: true`.
- S6: production `UpdateTransport`+manifest host do not exist
  (PKG §1.5 GAP); **not a launch blocker** — offline reinstall-to-update
  works from P16 (PKG §7-S6). S9: standing jail test, PKG §7.

Launch-critical path (PKG §7, re-based on S0/D1):
P0 → P2–P6 → P7 → P9 → P10/P11 → P15 → P16 (Linux+Windows) → macOS →
P17/P18 → P19/P20. P1 and P8 can land any time.

## 2. D1-1 runtime probes — D1 §7 unknowns, answered or probed exactly

Common probe rig (D1-1): running compose stack or P0 harness; obtain
JWT via `POST /api/v1/auth/login`; WS probes connect
`ws://127.0.0.1:8080/api/v1/events?token=<jwt>`, await `bootstrap`,
send `{"type":"rpc","id":1,"method":M,"path":P,"body":{}}` exactly as
`client/src/features/api/WsApiClient.ts:568-587` (D1 §1-T1).

### U1 (§7.1) Rooms catch-up + proactive-trigger handler existence — ANSWERED from code (in-tree); hosted-outside-tree needs probe
- Client: `projects/uwuchat/client/hooks/useRoomCatchup.ts:27-31`
  RPCs `GET /api/v1/rooms/${roomId}/catch-up?since=…`, errors swallowed
  (`.catch(() => {})` :58). `projects/uwuchat/client/api/proactive.ts:8-12`
  HTTP-fetches `${BASE_URL}/api/v1/llm/proactive-trigger` (superuser).
- Server: no handler in `server/src/`, `projects/uwuchat/server/`,
  `extensions/` (searched `proactive-trigger|rooms/|catch-up`, opened
  hits: only comments/event names). Reachability now traced: **neither
  symbol has any caller in the product client** — `useRoomCatchup` and
  `forceProactiveMessage` appear only at their definitions
  (grep over `projects/uwuchat/client` excluding `node_modules`).
  Both are dead client code today, which strengthens D-04 option (b).
- Remaining probe (outside-tree hosted component?):
  `curl -si -H "Authorization: Bearer $JWT" http://127.0.0.1:8080/api/v1/rooms/1/catch-up?since=2020-01-01T00:00:00Z`
  and the WS-RPC equivalent + `curl -si -XPOST …/api/v1/llm/proactive-trigger -d '{"chatbot_id":1}'`.
  404 JSON on both ⇒ D-04(b) 404-parity is safe. Any 2xx ⇒ a component
  outside the searched trees serves it; D1 §2 must gain a family and
  P9 must mount/implement it before packaging.

### U2 (§7.2) Pricing-health RPC-vs-HTTP — ANSWERED from code
- Client sends **RPC** (never HTTP): `projects/uwuchat/client/components/admin/PricingHealthTable.tsx:37`
  `request("GET","/api/v1/admin/pricing-health")`, `:38`
  `request("POST","/api/v1/admin/pricing-health/fix")`; `request()` is
  WS-RPC only (D1 §1-T1).
- RPC registry has only `GET /api/admin/token-usage/pricing-health` —
  `server/src/airunner_engine/api/routes/token_usage_routes/_health_routes.py:19`
  (opened). No RPC `…/fix` at all. Dispatcher exact-matches and 404s
  on miss (`events_rpc.py` `_dispatch_rpc`, opened: `urlsplit` →
  `clean_path` → `_find_rpc_handler` → `{"status":404,…}`).
  ⇒ **client GET and POST both 404 over the socket today** (inference
  from registry+dispatcher, now confirmed at both bodies).
- HTTP twin exists at the client's spelling:
  `server/src/airunner_engine/api/routes/admin_health_routes.py:57`
  `GET /pricing-health`, `:125` `POST /pricing-health/fix`, mounted
  with prefix `/api/v1/admin` (`server_routes_specs.py:80-83`, opened)
  ⇒ HTTP `GET /api/v1/admin/pricing-health` is real but unreachable
  from `request()`. This is D-03; fix = RPC aliases (P1).
- Probe to pin in D1-1: WS-RPC GET both spellings + HTTP GET.
  Expected now: RPC client-spelling 404, RPC registry-spelling 200/403,
  HTTP 200/403. Any other result means a duplicate registration
  exists and P1 shrinks to a test-only change.
- F18 wrapped paths (§7.2 caveat) now read char-by-char in
  `server/src/airunner_engine/api/routes/rpc_chatbot_status.py`:
  `:45-46 GET /api/v1/chatbots/{chatbot_id}/status`,
  `:67-68 POST …/block`, `:92-93 DELETE …/block`,
  `:127-128 POST …/omnipotent-knowledge`, `:212-213 POST …/report`.
  Caveat closed; still call them in the contract test (D1 §6.2).

### U3 (§7.3) `/api/v1/admin/admin/jobs` double prefix — ANSWERED: yes, on HTTP only
- Mount: `projects/uwuchat/server/route_specs.py:118-120` mounts
  `admin_jobs_routes` at prefix `/api/v1/admin` (opened).
- Router paths themselves contain `/admin`: `@router.get("/admin/jobs")`,
  `"/admin/jobs/{job_id}"`, `@router.post("/admin/jobs/{job_id}/cancel")`
  in `projects/uwuchat/server/routes/admin_jobs_routes.py` (opened in full).
  ⇒ Real HTTP paths are `/api/v1/admin/admin/jobs…`.
- RPC twins in the same file are clean: `@_rpc_register("GET",
  "/api/v1/admin/jobs")` and `"POST","/api/v1/admin/jobs/{job_id}/cancel"`.
- Probe: `curl -si -H "Authorization: Bearer $SU_JWT" …/api/v1/admin/jobs`
  vs `…/api/v1/admin/admin/jobs` + WS-RPC GET `/api/v1/admin/jobs`.
  Double-prefix 200 + single 404 ⇒ pin double spelling in contract
  test (or fix mount — a hosted-visible change needing its own review,
  S0-D7 §3). Single-prefix 200 ⇒ FastAPI mount differs from reading;
  record actual `app.routes` dump from P0 census as truth.

### U4 (§7.4) Spotify `FS_BASE` urlsplit rescue — ANSWERED from code (works accidentally, narrowly)
- Client: `projects/uwuchat/client/api/spotify.ts:109-113`
  `FS_BASE = VITE_FASTSEARCH_BASE_URL || ""`, `fsUrl = FS_BASE+path`,
  used as the **RPC path** at `:121-183` (opened).
- Dispatcher: `split = urlsplit(path); clean_path = split.path`
  (`events_rpc.py`, `_dispatch_rpc` opened). For
  `https://host:port/api/v1/spotify/status/1`, `urlsplit(…).path` is
  `/api/v1/spotify/status/1` ⇒ **matches; a set FS_BASE accidentally
  works** iff it is a bare origin. If FS_BASE carries a path prefix
  (`https://host/fs`), `.path` becomes `/fs/api/v1/…` ⇒ 404. Query in
  FS_BASE would be merged into body (dispatcher query-merge, opened).
- Probe: WS-RPC `GET https://example.invalid:9999/api/v1/spotify/status/1`
  vs `GET https://example.invalid/fs/api/v1/spotify/status/1`.
  Non-404 for the first confirms the rescue; either way the node build
  keeps `VITE_FASTSEARCH_BASE_URL=""` (D-12) — probe result only
  decides whether a misbuilt bundle fails loudly or silently works.

### U5 (§7.5) `useBlueskyPosts` import name — ANSWERED: broken/dead
- `projects/uwuchat/client/hooks/useBlueskyPosts.ts:2` imports
  `fetchBlueskyPosts` from `../api/bluesky` (opened).
  `projects/uwuchat/client/api/bluesky.ts` exports are `:46 connectBluesky`,
  `:60 getBlueskyStatus`, `:69 getBlueskyPosts`, `:78 disconnectBluesky`
  — no `fetchBlueskyPosts` export/alias in the opened export list.
- Probe: in Docker (host has no Node, AGENTS.md:425-429):
  `docker compose --profile client run --rm client sh -c "cd /app/projects/uwuchat/client && npx tsc --noEmit" 2>&1 | grep useBlueskyPosts`.
  A TS error ⇒ the shipped bundle cannot have included this hook
  (tree-shaken/dead) — F29 posts coverage must not be claimed until
  renamed; no error ⇒ an alias exists below the window, record its line.

### U6 (§7.6) Generated-image auth — ANSWERED server-side; client embedding still unknown
- Server requires a JWT header: `projects/uwuchat/server/generated_image_routes.py:48-56`
  `account_id = Depends(require_auth)` (opened in full);
  `extensions/auth/server/dependencies.py:15-25` `require_auth` 401s
  unless auth middleware populated `request.state.account_id` from the
  `Authorization` header (opened). Path guards: date `YYYYMMDD` else
  422 (`:20-22`), filename must be `chat_*.png` leaf else 422
  (`:35-44`), per-account root isolation (`:24-30`).
  ⇒ A bare `<img src=/api/v1/uwuchat/images/…>` (no header possible)
  **401s**; only a `fetch`+blob/object-URL path can work.
- Existing tests bypass auth by calling the handler directly:
  `projects/uwuchat/server/tests/test_generated_image_routes.py:41-45`
  (owned 200), `:52-60` 404, `:63-71` 422, `:91-99` cross-account 404
  (opened). Auth carriage is untested there.
- Client embedding: no `/uwuchat/images` fetch or `generated_image_id`
  consumer found in `projects/uwuchat/client` (searched). Probe:
  generate an image in the compose UI, capture the browser network
  log for `/api/v1/uwuchat/images/…`; plus
  `curl -si …/api/v1/uwuchat/images/<date>/chat_x.png` (no header → expect 401)
  and with `Authorization: Bearer` (→ 200 image/png).
  If the UI shows images with no such request, bytes travel another
  transport (RPC blob/base64) and P9 statics/auth is unaffected; if it
  401s in-browser, that is a live hosted bug D1 must add (server-side
  signed-URL or cookie), blocking image display in the node equally.

### U7 (§7.7) RPC size ceilings — ANSWERED from code
- `ws_max_size=16 * 1024 * 1024` (16 MiB) at
  `server/src/airunner_engine/api/api_server.py:57` and identically
  `server/src/airunner_engine/api/server_thread.py:87` (opened, comment:
  "room for large canvas documents… preventing memory exhaustion").
  This is uvicorn's per-message WS cap; base64 F10 payloads inflate
  ~4/3, so effective binary ceiling ≈12 MiB before JSON overhead.
- Probe (P0 harness): WS-RPC `POST /api/v1/user/profile-image` with
  base64 bodies at 1/8/12/15 MiB. Record the exact close code/body at
  first failure; the node must reproduce it byte-identically (same
  uvicorn settings in the supervisor launch, P9) — a different cap is
  a contract diff, not an improvement, until §4-triaged.

### U8 (§7.8) Email UI driver (F31) — UNKNOWN, probe specified
- No `projects/uwuchat/client` caller (D1 F31). Probe: boot compose
  UI, open every Settings section (framework sections mount via
  `UC/components/settings/SettingsModal.tsx`, D1 F09), watch network
  for `/api/v1/…email…`/`connect`/`sync`; and census-grep the
  framework bundle sources (`client/src`) for the F31 paths, opening
  hits. Found ⇒ email joins P12 scope. Not found ⇒ node-absent email
  is safe for this client; keep Beat off (PKG F-8).

### U9 (§7.9) TTS-off and push-disabled behaviour — push ANSWERED; TTS half-answered + probe
- Push-disabled: `server/src/airunner_engine/api/routes/rpc_push.py:16-20`
  — empty `VAPID_PUBLIC_KEY` ⇒ `{"status":503,"body":{"error":"Push not
  configured"}}` (opened). Client tolerates it:
  `projects/uwuchat/client/hooks/useWebPush.ts` `getVapidKey()` catches
  → `null`, `subscribe()` returns early on `!key` (opened). ⇒ Clean
  no-op; D-05 needs **no stub** for push. Note: `POST /push/subscribe`
  (`rpc_push.py:25+`) does not check VAPID config and would store a
  subscription anyway — unreachable via this client when key is null.
- TTS-off: route is mounted regardless; opened
  `server/src/airunner_engine/api/routes/tts.py`: WS `/ws` (prefix
  `/api/v1/tts`) closes `4001` if unauthenticated (:138-141), else
  `accept()`s and loops; `synthesize` → `_synthesize_speech` →
  `resolve_tts_client(require_runtime_registry(websocket))` — **no
  `AIRUNNER_TTS_ON` check in the opened body** (flag default `False`
  at `conf/default_settings.py:237`, read at `settings.py:94`).
  Failure therefore depends on runtime-registry state, surfaced as
  `{"type":"error","message":…}` via `_send_error` (:40-42).
  Probe: WS connect `ws://127.0.0.1:8080/api/v1/tts/ws?token=$JWT`,
  send `{"type":"synthesize","text":"probe"}` with TTS off; record
  first frame + whether socket stays open. Error-frame-and-stay-open
  ⇒ D-11 satisfied as-is, pin it. Close/exception ⇒ P11 must add the
  typed-close behaviour; never 404 the route (D-11).

### U10 (§7.10) `ProjectSetting` exposure — ANSWERED
- `projects/uwuchat/server/security/__init__.py:430-433`:
  `expose_resource("ProjectSetting")` with comment naming
  `useImmersion.ts` (opened). Framework frozenset
  `rpc_settings/_registry.py:18-34` indeed lacks it (opened `:1-40`).
  P9 exit test: F02 bootstrap contains the immersion `ProjectSetting`
  and F08 `ProjectSetting` query round-trips (D1 §6.2).

### U11 (§7.11) Inherited packaging unknowns — probes specified (decisions in §3)
- (a) TenSEAL per-OS: lazy `import tenseal` at
  `server/src/airunner_engine/utils/crypto/fhe_helpers.py:72-76`.
  Probe per OS in the frozen onedir (P16 spike):
  `uwuchat-node --selftest-import tenseal` equivalent / frozen
  `python -c "import tenseal; print(tenseal.__version__)"`.
  Import failure on any OS ⇒ S0-D5 fallback (TF-IDF, FHE visibly off).
- (b) Bundled SQLite `RETURNING`: in P4/P9 runtime,
  `python -c "import sqlite3; print(sqlite3.sqlite_version)"` in the
  frozen bundle; ≥3.35 ⇒ `RETURNING` available, credits fallback
  (flush+re-query) still required for parity testing on both paths.
- (c) ILIKE Unicode semantics: P4 tests with non-ASCII fixtures on
  both dialects; any divergence is a D1-§4 filing, not normalisation.
- (d) e5 weights: no probe settles licensing/staging — owner §3.

### U12 (§7.12) Social/identity sidecar client surface — UNKNOWN (future builds)
- Probe: P13 drift gate is the standing answer — any future
  `/api/social/*` literal in client sources fails CI until a family
  is added. No packaging work is blocked today.

## 3. Owner decisions blocking packaging — framed, not decided

Each item quotes the exact options as written in the source doc.
Recommendations recorded in those docs are quoted as theirs, not adopted here.

### O1. D-01 — Fixed port vs per-install rebuild (blocks P9, P16)
Source D1 D-01: prod `BASE_URL` falls back to `http://localhost:8188`
(verified: `projects/uwuchat/client/types/api.ts:3-5`), and "the
already-built bundle cannot learn a runtime port, so port must be
fixed at build/install time or the bundle rebuilt per install.
**Decide: fixed default port with install-time rebuild on conflict,
vs always-8188.**"
- Option A "fixed `127.0.0.1:8188` for the API origin value… with
  PKG's `:8080` treated as superseded": one shipped bundle for all
  installs; consequence — a machine where 8188 is taken cannot run
  the node (PKG §1.4 port-busy fallback becomes impossible for the
  built bundle), and all PKG `:8080` text/health examples change.
- Option B build with `VITE_API_BASE_URL=http://127.0.0.1:<port>` per
  install/rebuild-on-conflict: consequence — installer needs a Node/
  Vite rebuild step or a bundle-patching step per machine, breaking
  "one signed artifact for everyone" (PKG §1.2, ARCH:89-92 signed
  artifacts) unless the patch happens pre-signing per download.
- Unstated third shape (runtime config injection into `index.html`)
  is a **client change** — outside D1's "no client fork" rule; only
  the owner can relax that rule.

### O2. D-04 — Implement-vs-404-parity for the broken calls (blocks P13/P14 scope, not P16 mechanics)
D1 lists four path/transport mismatches failing on Postgres today
(§3.3). Two have a documented server-side fix needing no product
decision: D-02 greeting alias and D-03 pricing-health RPC aliases
(P1 — "Fixes hosted too", backwards-compatible). The owner decision
is D-04 verbatim: "Owner decision per endpoint: (a) implement
server-side, or (b) accept permanent 404 parity and record as
known-dead":
- `GET /api/v1/rooms/{id}/catch-up`: (a) means inventing a rooms
  backend that does not exist anywhere in-tree (U1); (b) means the
  contract test *expects* identical 404s and P13 allowlists it.
  D1 recommends (b) ("Do not silently implement rooms") — quoted, not decided.
- `POST /api/v1/llm/proactive-trigger`: (a) means building a
  superuser proactive-message trigger; (b) same 404-parity treatment.
  New evidence for the owner (U1): neither client function has any
  caller in the shipped client today, so (b) removes nothing a user
  can currently reach; (a) is new product surface, not a repair.

### O3. D-06 — Local email verification (blocks P10)
D1 D-06 verbatim options: "verification email either (i) auto-verified
local accounts server-side or (ii) verification step satisfied by
recovery-key setup — **owner must pick**; email-token reset returns
typed 'use recovery key' guidance when no mailer configured."
- (i) Consequence: local accounts carry no proof of email ownership;
  any future hosted↔local account linking inherits unverified emails.
- (ii) Consequence: first-run cannot complete without the recovery-key
  step (PKG §1.3 step 2 becomes mandatory, not presentational);
  "verify email" UI text must not claim an email was checked.
- Either way SMTP-dependent reset cannot be the offline story; F15
  recovery keys are (D1 F13/F15).

### O4. D-07 — Code credits in local mode (blocks P11, F22 usability)
D1 D-07 verbatim: "credits default to unlimited/local mode server-side
(balance reads return a stable non-blocking value; debits recorded but
non-gating) **or** credits feature-flagged off with F22 checks
short-circuiting — pick one". Context: F24 has **no product-client
caller** (D1 §2.4) and ARCH:11-12 says no credits are sold.
- Unlimited-recorded: usage data still accumulates locally (privacy
  copy must say where it lives); hosted debit code path stays exercised.
- Flagged-off: simpler privacy story; consequence — F22 launch checks
  short-circuit, so a later re-enable needs its own migration/test pass.
- Companion decision in the same row (not framed as optional in D1):
  "Node seed creates the single owner account as superuser" — without
  it F21/F32/F33 403 forever on a single-user node (D1 F21).

### O5. TenSEAL / e5 packaging (blocks P15, P16 claims)
- TenSEAL — S0 D5 verbatim: "prove per-OS frozen `import tenseal`, or
  ship with FHE features visibly off (facts/turns still Fernet-encrypted
  at rest; FHE semantic search degraded to TF-IDF…)". Recommendation
  recorded there: "Attempt proof in S5 spike; default to TF-IDF
  fallback + honest UI copy if any OS fails." Consequence of shipping
  FHE-off: any "encrypted semantic search" claim must be withdrawn
  per-OS where the probe (U11-a) fails. Consequence of requiring it:
  a per-OS native-dep build/signing surface joins P16's critical path.
- e5 embeddings — PKG §2 F-2: switch exists
  (`AIRUNNER_EMBEDDING_PROVIDER=local`, now product default per
  D1 §3.2-X3) but "Installer must bundle/stage e5 weights or disable
  KB/email indexing with a visible 'needs local embedding model'
  state — never fall back to cloud"; staging is GAP S4 because an HF
  fetch would violate F-4 offline. Options: bundle weights (installer
  grows by the e5-large artifact; license redistribution check joins
  O7) vs first-run local-file pick (KB features dark until user acts)
  vs ship KB-disabled v1 (PKG §6 step 5 becomes "explicitly unavailable").

### O6. Household account model (blocks P6/P10 privacy claim)
S0 D4 verbatim: "**one** household account (schema-isolation loss is
moot) vs multiple local accounts in shared tables (isolation =
app-level filtering, S1e)". Recorded recommendation: "One account for
v1; multi-account is a later, separately-reviewed claim."
- One account: consequence — everyone using that computer shares
  decrypted history under one unlock; per-person privacy copy is false.
- Multi-account: consequence — tenant isolation becomes application
  filtering on every query (the S1e review burden), and PKG §6 must
  gain cross-account isolation tests before any such claim.

### O7. License (decided 2026-11-29, was H2)
Owner decision: Apache-2.0 for the whole stack (counsel check
dropped). Companion stays MIT — permissive-to-permissive, no
bundling conflict; SBOM/legal bundle (PKG §1.2 `legal/`) carries
Apache-2.0 for uwuchat tree + MIT for the companion package.
- P16 may build artifacts; public distribution uses these fields.
- Note (fleet rule, not a decision): account default is the Capsize
  proprietary license unless explicitly specified otherwise — the
  owner confirmation H2 is exactly that specification point.

### O8. Donation wallets / site claims (blocks public site, not the node build)
ARCH:11-12: "Operations are funded by crypto donations"; ARCH:27-28
uwuchat.com carries "donations". PKG §8.7 verbatim: "uwuchat.com copy,
crypto donation addresses — owner-supplied; 'No public claim ships
ahead of its evidence' ⇒ site must not claim offline/local until §6
evidence exists per OS." Consequence: wallet addresses are
owner-custody secrets-public-keys only the owner can publish; the
site slice (not in §1) is blocked on both the addresses and P16's
per-OS §6 evidence. The node installer itself needs no wallet data.

### O9. Further S0/PKG owner items on the packaging path (quoted for completeness)
- S0 D1 "Accept permanent dual-dialect maintenance… vs eventually
  converging hosted onto one DB" — gates P2 merge policy (S1i CI gate).
- S0 D2 "brute-force cap… vs fund sqlite-vec (S1j) now" — see §4.
- S0 D3 "portable bundles only… vs a DB-level SQLite↔PG converter" —
  gates whether P17 needs a converter slice.
- S0 D7 "is changing hosted behaviour acceptable, or must SQLite
  emulate it?" — the standing triage rule for P4/P5 diffs and U3.
- PKG §8.1–8.4 [HUMAN]: Windows Authenticode cert (in-tree flag
  `uwuchat.iss:12-13` "Unsigned build"), Apple Developer ID +
  notarization, release signing-key custody, distribution/update
  hosts — each blocks only its named artifact/channel (PKG §8).
- PKG §8.6: which GGUF the first-run "download a recommended model"
  offers — P15 ships file-pick regardless; the download card stays
  empty until the owner names a model.

## 4. Wave 8 dependencies: what packaging truly needs

No "Wave 8" roster exists in the opened docs (searched
`projects/uwuchat/*.md` — no hits). Mapping used here, stated
explicitly: **vector = S0 S1b (+ conditional S1j)** and
**job runner = S0 S1f/S1g (+ D1 D1-6)**. If the board defines Wave 8
differently, this section must be re-derived.

### Truly blocks packaging (P16 shippable node)
- **Job runner (S1f/S1g → P7, D1-6 → P12): YES, hard dependency.**
  PKG §1.1 makes an in-process runner replacing Celery+Redis a named
  GAP of the node shape; S0 §4.2 requires it under either DB.
  Without it the bundle would need Redis + 3 Celery processes
  (PKG §0.1) — the multi-process supervisor, data dir, and
  `verify_bundle` shape all change, and F05/F22/F31/F34/F35
  ack→event contracts (D-09) have no local carrier. P16 mechanics
  could wrap *something*, but not the §6-passing node.
- **Vector brute-force port (S1b → P3): YES for the v1 claim set,
  NO for installer mechanics.** Chat/boot/auth do not touch the one
  live pgvector query (D1 §3.1: only F34 is client-visible). A bundle
  could install and chat without P3; it could not pass PKG §6 step 5
  (KB indexing/query locally) or claim RAG. So P3 blocks *release*
  under the current claim set, not P16's first build.

### Does not block packaging
- **sqlite-vec accelerator (S1j): NO.** Explicitly conditional in
  S0 §5 ("Only if D2 measurement triggers it") and D1 §5 ("does not
  block D1"). It adds a per-OS native file to stage/sign; deferring
  it keeps P16's unsigned-native count at Python bundle + sidecars
  (S0 D6 note).
- **FHE/TenSEAL readiness: NO** (conditional on O5) — TF-IDF fallback
  already exists (`knowledge_search.py:47-75` per S0 D5); packaging
  proceeds with FHE visibly off on failing OSes.
- **Updates transport (PKG S6): NO** — offline reinstall-to-update
  works from P16 (PKG §7-S6). **Compose variant (S8/compose): NO** —
  separate audience (PKG §5). **Drift gate/dual suite (P13/P14):**
  not bundle mechanics, but they are the *release evidence*; shipping
  without them violates ARCH:92 "No public claim ships ahead of its
  evidence", so they block announcement, not artifact construction.

## 5. Verification & changed files

- Files changed: `/tmp/w8_packaging_readiness.md` only (this file).
  No repo file modified; no git command run.
- Tests run: none — read-only task against a tree other workers are
  editing; host has no Node/Python (AGENTS.md:425-429) and running
  the suite would race those edits. Verbatim commands used were
  reads only (`cat`/`sed`/`grep`/`ls`/`test -f` over the paths cited).
- Known gaps in this report: U1 hosted-outside-tree, U5 tsc result,
  U6 browser embedding, U8, U9-TTS frame, U12 remain runtime probes
  (exact commands in §2); S0 §1–§4 were used via §5/§6 + D1 cross-
  references rather than re-derived.
