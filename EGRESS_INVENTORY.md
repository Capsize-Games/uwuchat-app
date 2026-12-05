# Egress inventory — Card F1 (read-only audit)

Scope opened (source bodies read, not search hits alone; tests, `dist/`
builds, `.worktrees/`, vendored `.venv/`, lockfiles, docs/plans excluded):

- `/home/joe/Projects/airunner` — `server/src` (engine), `projects/uwuchat`
  (server + client + desktop_companion), `client/src`, `extensions/`
  (auth, fastsearch, social, persona) — i.e. the paths a local UwUChat
  node runs.
- `/home/joe/Projects/airunnerdesktop/services` — `src/airunner_services`.
- `/home/joe/Projects/capsize-social` — `capsize_social/`.
- `/home/joe/Projects/capsize-platform/services/capsize-identity` —
  `src/capsize_identity/`.

Method: one broad URL/call-site scan per repo, then the body of every
distinct destination opened and cited `file:line` below. Rows are numbered
A (airunner), B (services), C (capsize-social), D (capsize-identity).
Trigger vocabulary: **startup** (process boot), **request** (a user/API
action), **background** (timer/beat/loop), **inbound-triggered** (a remote
party's action causes local egress).

Legend: ⚠️ = sends data by default without an explicit user action (also
collected in §6).

---

## 0. Control planes (read these first — they decide most rows)

### Engine (`airunner/server`) — per-service consent, default ALLOW
`server/src/airunner_engine/downloads/policy.py:11-41` defines
`privacy/allow_huggingface|civitai|duckduckgo|openmeteo|openrouter|openai|deepinfra|muse`,
**all defaulting `True`** (`_SERVICE_DEFAULTS`, lines 32-41), persisted in
the local settings store. Enforced at: cloud model builders
(`cloud/llm/model_builders.py:161,202,344,365` via
`_raise_if_remote_disabled`), download service dispatch
(`downloads/service.py:19-25`), weather injectors
(`llm/managers/prompt_builder/per_turn_context.py:246-249`,
`per_turn_extras.py:32-34`, `llm/managers/agent/weather_mixin.py:25`).
**Not enforced** on: OpenRouter catalog/pricing fetches (A7), DuckDuckGo /
arXiv / scrape tools (A13/A14/A16 — no `is_duckduckgo_allowed` caller exists
in engine `src`), Nominatim (A18), Kiwix (A20), GeoIP (A19), and the
~`from_pretrained` loaders (A10). There is **no global offline switch** in
the engine (`url_safety.py` has SSRF validation only).

### Services (`airunnerdesktop/services`) — offline-first
`services/src/airunner_services/downloads/policy.py:48-61`:
`is_service_allowed()` returns `False` for everything while
`is_offline_mode()`; `url_safety.py:58-66` reads
`airunner_common.settings.AIRUNNER_OFFLINE_MODE`, defined
`AIRUNNER_OFFLINE_MODE = _env_bool("AIRUNNER_OFFLINE_MODE", "1")`
(airunner_common settings.py:66, vendored copy) — **offline unless the
operator explicitly sets `AIRUNNER_OFFLINE_MODE=0`**. Per-service defaults
underneath are mostly `True` except Open-Meteo `False`
(`policy.py:28-35`). `safe_fetch_url/safe_fetch_bytes` raise
`OfflineModeBlocked` (`url_safety.py:43-55`). Gap: the Hugging Face
`transformers`/`diffusers` libraries do not consult this policy (B5).

### capsize-social — default closed
`capsize_social/config.py:47-57`: federation bridge
`federation_publication_enabled=False`, queue/userinfo URLs and relay
allowlist empty by default (`SOCIAL_` env prefix, line 20). Discord and
Bluesky rows need a stored, user-supplied credential before any call.

### capsize-identity — env-configured, no hidden endpoints
`src/capsize_identity/settings.py:27-54` (`CAPSIZE_*`): every external
destination is either SMTP settings or a URL taken from a federation
counterpart's own actor document. `actor_resolve_dns=True` by default
(line 34) — see N1.

---

## 1. Model providers (prompts leave the machine)

### A1. OpenRouter — chat completions ⚠️ (UwUChat cloud default)
- Destination: `https://openrouter.ai/api/v1` (OpenAI-compatible),
  `server/src/airunner_engine/cloud/llm/model_builders.py:172`
  (`create_openrouter_model`, lines 150-188). Upstream pinned per model
  family: `anthropic/*`+`google/*` → `google-vertex`, `meta/muse-*` →
  `AIRUNNER_MUSE_PROVIDER` (default `meta`), else auto-route with
  fallbacks (lines 111-147, 163-179).
- Trigger: request (every LLM generation routed to this provider).
- Data sent: **full prompt** — system prompt/persona, conversation
  history, tool definitions/results, user message; API key
  (`openai_api_key=api_key`, line 171). A local PII-masking layer exists
  (`AIRUNNER_PII_MASKING_ENABLED`, tested in
  `tests/unit/test_pii_integration.py:267-340`) but masking is a transform,
  not a block.
- Default?: UwUChat's static pipeline default is cloud:
  `conf/model_settings.py:17` `MODEL_PROVIDER = ModelService.OPENROUTER.value`,
  consumed at `projects/uwuchat/server/ai_pipeline.py:71` (`PROVIDER =
  os.getenv("AIRUNNER_LLM_PROVIDER", MODEL_PROVIDER)`) for every pipeline
  stage (dialogue, classification, summarization… `ai_pipeline.py:95-264`).
  On a *local* node, `projects/uwuchat/server/dialogue_routing.py:54-66`
  re-points DIALOGUE at the LAN daemon unless
  `UWUCHAT_CHAT_PROVIDER=openrouter` — but that hook covers dialogue only;
  see A6 for embeddings. The newspaper summarizer posts article text
  straight to `https://openrouter.ai/api/v1/chat/completions`
  (`projects/uwuchat/server/newspaper/summarizer.py:22`, key from
  `OPENROUTER_API_KEY`/`LLM_API_KEY` lines 43-45).
- User control: `privacy/allow_openrouter=false` (policy.py:16, enforced
  model_builders.py:161); or `AIRUNNER_LLM_PROVIDER=ollama` +
  `AIRUNNER_OLLAMA_BASE_URL`, or `UWUCHAT_CHAT_DAEMON_URL/MODEL` for local
  dialogue.

### A2. DeepInfra — chat completions
- `https://api.deepinfra.com/v1/openai`, `model_builders.py:207`
  (`create_deepinfra_model`, 191-213). Trigger: request, only when that
  provider/model is selected. Data: full prompt + API key.
  Control: `privacy/allow_deepinfra` (enforced line 202).

### A3. OpenAI — chat completions
- `create_openai_model`, `model_builders.py:333-352` — LangChain
  `ChatOpenAI` with no `openai_api_base`, i.e. the library default
  `https://api.openai.com/v1`. Trigger: request on provider selection.
  Data: full prompt + API key. Control: `privacy/allow_openai` (line 344).

### A4. Meta Muse — chat completions
- `https://api.meta.ai/v1`, `model_builders.py:370`
  (`create_muse_model`, 354-381); also reachable as an OpenRouter upstream
  (A1). Data: full prompt + API key. Control: `privacy/allow_muse`
  (line 365).

### A5. Ollama-compatible daemon — local/LAN by configuration
- `create_ollama_model(base_url="http://localhost:11434")`,
  `model_builders.py:312-331`. UwUChat local dialogue default is a LAN
  container: `UWUCHAT_CHAT_DAEMON_URL` default
  `http://lan-daemon-daemon-1:11434` (`dialogue_routing.py:54-56`); code
  mode uses `HEADLESSCODE_OLLAMA_URL` (dialogue_routing.py:5-9). Trigger:
  request. Data: full prompt, but to an operator-chosen host — egress only
  if the operator points it off-box. No policy-key gate (treated as local).

### A6. OpenRouter — embeddings ⚠️ (document text, background indexing)
- `https://openrouter.ai/api/v1/embeddings`,
  `projects/uwuchat/server/embedding_provider.py:32`; batches of document/
  query text (`embed_documents`/`embed_query`, lines 49-80; key
  `OPENROUTER_API_KEY` lines 69-76). Model default
  `qwen/qwen3-embedding-8b` (`conf/model_settings.py:21`).
- Trigger: request **and background** — knowledge-base/email indexing jobs
  embed stored document text without a contemporaneous user action.
- Default?: **cloud even on a local node.** `ai_pipeline.py:44-57` states
  embeddings "never go through the ChatModelFactory;
  `embedding_provider.py` … posts to OpenRouter"; local e5-large requires
  explicitly setting `AIRUNNER_EMBEDDING_PROVIDER=local`. Not gated by
  `privacy/allow_openrouter` (own httpx client).

### A7. OpenRouter — model catalog / pricing ⚠️ (startup phone-home)
- `GET https://openrouter.ai/api/v1/models`, **unauthenticated**, no
  prompt data — but it is a per-boot beacon (source IP + timing + the fact
  an AIRunner node started).
- Triggers: **startup, every boot** — `api/server.py:238`
  `asyncio.create_task(_sync_catalog_on_startup())` →
  `llm/openrouter_catalog.py:35-47` (`OPENROUTER_MODELS_URL` line 14);
  request-path fallbacks `llm/pricing.py:84-96` and
  `api/routes/token_usage_routes/_pricing_fetch.py:84-105` fetch the same
  URL whenever a cost lookup misses the local cache; also
  `llm/chat_model_selection.py:30-35,154-156`.
- Control: `AIRUNNER_SKIP_CATALOG_SYNC=1` stops only the startup task
  (`server.py:159-169`). The on-demand pricing fetches have **no opt-out
  and ignore `privacy/allow_openrouter`** — gap.

### A8. Eval judge providers — Groq / OpenRouter (eval harness only)
- `https://api.groq.com/openai/v1/chat/completions` and OpenRouter,
  `eval/judge_providers.py:30-31`; service/model/keys from
  `JUDGE_SERVICE`/`JUDGE_MODEL`/`<SERVICE>_API_KEY` env (lines 65-79,
  195-202). Data: eval prompts + candidate completions. Not on any serving
  path a local chat node runs per-request; invoked only by eval runs.

### B1. OpenRouter (services)
- `https://openrouter.ai/api/v1`,
  `services/src/airunner_services/llm/adapters/chat_model_factory_model_builders.py:90-105`.
  Request-triggered, full prompt + key. Control: offline by default (§0);
  then `privacy/allow_openrouter` (enforced line 97).

### B2. OpenAI (services)
- `chat_model_factory_model_builders.py:129-143`, library-default
  `api.openai.com`. Same data/control as B1 (`allow_openai`, line 136).

### B3. Ollama (services)
- `chat_model_factory_model_builders.py:108-126`, default
  `http://localhost:11434`, operator-overridable `base_url`. Local unless
  repointed. (GGUF in-process models, lines 81-87, make no network call
  themselves — but see B5 for weight fetching.)

No model-provider code exists in capsize-social or capsize-identity
(searched `openai|anthropic|openrouter|ollama` — zero hits in either src).

---

## 2. Model / asset downloads (inbound bytes, outbound request + metadata)

### A9. Hugging Face Hub — explicit downloads
- `https://huggingface.co/{repo_id}/resolve/...` and
  `https://huggingface.co/api/models/{repo_id}/tree/...`:
  `downloads/huggingface_download_worker/_download_single_file.py:17`,
  `_download_gguf_file.py:110`, `llm/utils/model_downloader.py:92-94`.
  Trigger: request (user picks a model to download; job service).
  Data sent: repo/file identifiers, optional HF token header, source IP.
  Control: `privacy/allow_huggingface` at the download-service dispatch
  (`downloads/service.py:19-25`); `HF_HUB_OFFLINE=1` also blocks at the
  library level (not set anywhere in-repo).

### A10. Hugging Face Hub — implicit via `from_pretrained` ⚠️
- 113 `from_pretrained` call sites across engine+services src (e.g.
  `llm/managers/mixins/model_loader_mixin.py:232,261,375,416`,
  `tokenizer_loader_mixin.py:39,68,96,127`, Z-Image/SD loaders under
  `edge/art/...`). When `model_path` is a repo id — or a local dir missing
  files — `transformers`/`diffusers` resolve against `huggingface.co`,
  and even fully-cached loads issue ETag/HEAD checks unless offline env
  is set. Trigger: request (model load), but the *network* part is
  invisible to the user and **bypasses `privacy/allow_huggingface`**
  (loaders don't consult policy.py). Data: repo ids + revision metadata.
  Control today: only `HF_HUB_OFFLINE=1` / `TRANSFORMERS_OFFLINE=1` env
  (operator-set; nothing in-repo sets them).

### A11. MiniLM ONNX asset fetch (eval prototype)
- `https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/<pinned-sha>/...`
  via `urllib.request.urlretrieve`,
  `llm/managers/mixins/fast_tool_classifier/minilm.py:32-49`. Module states
  "not wired into any production path" (lines 7-9); downloads on first
  eval use if cache misses. No policy gate.

### A12. CivitAI — metadata, downloads, thumbnails
- `https://civitai.com/api/v1` (`downloads/civitai.py:21,35-39`; CLI
  `bin/airunner_civitai_download.py:97`), search query params
  (`civitai.py:42-54`), optional bearer API key (`_auth_headers`).
  Thumbnails: `downloads/civitai_thumbnails.py:81-99` GETs image URLs
  taken from CivitAI payloads (arbitrary CDN hosts). Trigger: request
  (model browser / download). Data: search terms, model ids, key.
  Control: `privacy/allow_civitai` at download dispatch
  (`downloads/service.py:24`); the browse/search helpers themselves do
  not re-check it.

### A13. Kiwix catalog (+ ZIM files) — listed here, detail in §5 A30.

### B4. Hugging Face downloads (services)
- `services/.../downloads/huggingface_download_worker.py:1033,1128`
  (`https://huggingface.co/{repo_id}/resolve/{revision}/{file}`).
  Request-triggered via download jobs; blocked by default offline mode +
  `privacy/allow_huggingface` (`downloads/service.py:17-23` in services).

### B5. `from_pretrained` implicit HF (services) ⚠️ (offline-mode gap)
- Same loader population as A10 under `services/src/airunner_services`
  (LLM, Z-Image, SD, tokenizers). **`AIRUNNER_OFFLINE_MODE` does not stop
  these** — nothing sets `HF_HUB_OFFLINE`/`local_files_only`. A services
  node that believes itself offline can still resolve repo ids against
  huggingface.co at model-load time. This is the sharpest default-egress
  gap in the services package.

### B6. CivitAI (services)
- `services/.../downloads/civitai.py`, `bin/airunner_civitai_download.py`
  — mirror of A12. Offline-default + `privacy/allow_civitai`.

---

## 3. Federation / relays / first-party services

### C1. Nostr relays (capsize-social) — wss://, allowlist-gated
- Destination: per-request `nostr:` destinations → `websockets.connect(relay_url)`,
  sends `["EVENT",{signed event}]`, `capsize_social/federation_relay.py:62-75`.
- Trigger: request only (`POST /api/federation/...`, requires Bearer token +
  NIP-98 proof + linked key, `routers/federation_publications.py:47-129`).
- Data: the user's signed post (public by design) + source IP.
- Control: whole bridge **off by default** (`SOCIAL_FEDERATION_PUBLICATION_ENABLED`,
  config.py:51); every relay must prefix-match
  `SOCIAL_FEDERATION_RELAY_ALLOWLIST` (federation_relay.py:12-35, checked at
  federation_publications.py:121). Empty allowlist = all relays refused.

### C2. Identity federation queue (capsize-social → capsize-identity)
- `httpx.post(settings.federation_queue_url, content=raw, Authorization: Bearer, X-Nostr-Proof)`,
  `capsize_social/federation_queue.py:19-35`. Trigger: same publication request.
  Data: byte-identical publication body + caller credentials (to the
  operator-configured first-party queue URL). Control:
  `SOCIAL_FEDERATION_QUEUE_URL` empty (default) = endpoint 503s
  (federation_publications.py:41-42).

### C3. OIDC userinfo (capsize-social → identity)
- `httpx.get(settings.oidc_userinfo_url, Authorization: Bearer <caller token>)`,
  `capsize_social/federation_userinfo.py:19-28`. Trigger: publication
  authorization. Data: the caller's own access token to the configured IdP.
  Control: `SOCIAL_OIDC_USERINFO_URL` (default empty = disabled).

### C4. OIDC JWKS (capsize-social)
- `jwt.PyJWKClient(url, cache_jwk_set=True, lifespan=300, timeout=3)`,
  `capsize_social/account_auth.py:15-16,47-48`. Trigger: first
  account-token validation, then ≤ every 300 s on demand. Data: plain GET,
  no user data. Control: `SOCIAL_OIDC_ISSUER` + `SOCIAL_OIDC_JWKS_URL`;
  unset = account auth path refuses (account_auth.py:25).

### D2. ActivityPub remote-actor fetch (capsize-identity)
- `GET {actor_url}` `Accept: application/activity+json`,
  `src/capsize_identity/federation_helpers.py:20-30`. Destination host is
  whatever remote instance the actor URL names (arbitrary internet hosts),
  SSRF-validated first (`validate_remote_url`, line 21), redirects refused.
- Triggers: request (local user follows a remote actor,
  `routes_activitypub.py:87-152`) and **inbound-triggered** (a remote
  `Follow` arriving at the inbox causes a fetch of that actor,
  `routes_inbox.py:32+`). Data: GET only; reveals this server's IP and
  interest in that actor.

### D3. ActivityPub signed inbox delivery (capsize-identity)
- `POST {remote inbox}` with HTTP Signature, body = `Follow` / `Undo` /
  `Accept` activity JSON, `federation_helpers.py:55-84`
  (`_send_signed`). Triggers: request (follow `routes_activitypub.py:130-142`,
  unfollow lines 192-194) and **inbound-triggered auto-Accept**
  (`routes_inbox.py:108-110` — a remote Follow is answered without a local
  user click). Data: local actor URL + activity only; no private content.
  Control: no federation on/off setting exists in settings.py — routes are
  always registered; disable by not exposing the service / firewall. Gap
  worth noting, though payloads are public federation metadata.

### A14. Discord gateway (UwUChat bot) ⚠️ (persistent, auto-connects)
- Destination: Discord gateway + REST (via `discord.py`:
  `gateway.discord.gg` / `discord.com/api`), one `discord.Client` per
  conversation-enabled server row,
  `projects/uwuchat/server/discord_gateway/client.py:72-80`.
- Trigger: **startup** — engine lifespan starts extension background tasks
  (`server/src/airunner_engine/api/server.py:234`) → UwUChat lifecycle
  `projects/uwuchat/lifecycle.py:81-105` → `start_discord_gateways()`
  (`discord_gateway/lifecycle.py:68-72`). Bot token fetched from
  capsize-social first (`discord_gateway/token.py:8-16` → A17).
- Data: receives channel/DM message content (intents incl.
  `message_content`, client.py:77-78); sends bot replies; message text is
  forwarded to capsize-persona for reply generation (A18) — so Discord
  message content transits to the persona service and its LLM.
- Control: per-server DB rows (`DiscordGatewayServer.conversation_mode`);
  no env kill-switch found in lifecycle.py. Removing/disabling the rows
  (or not deploying the uwuchat extension) stops it.

### A15. Steam / Spotify / Twitch / itch.io — account linking (UwUChat)
All request-triggered OAuth/OpenID link flows; nothing fires until a user
clicks "connect". Credentials come from env; unset = flow unavailable.
- Steam: OpenID `https://steamcommunity.com/openid/login`
  (`projects/uwuchat/server/steam/routes.py:54`, `_proxy.py:121`) + Web API
  `https://api.steampowered.com` (`steam/_webapi.py:11-12`, `STEAM_API_KEY`).
  Data: SteamID, profile/library queries.
- Spotify: `https://accounts.spotify.com/api/token` +
  `https://api.spotify.com/v1/me` (`spotify/rpc.py:418,445`;
  `SPOTIFY_CLIENT_ID/SECRET` lines 291-295). Data: auth code, profile.
- Twitch: `https://id.twitch.tv/oauth2/token`,
  `https://api.twitch.tv/helix/users|schedule` (`twitch/_webapi.py:25,56,90`;
  `AIRUNNER_TWITCH_CLIENT_ID/SECRET` lines 11-12). Also the standalone
  auth-extension Twitch OAuth (`extensions/auth/server/twitch_oauth.py:36-39`).
- itch.io: `https://itch.io/user/oauth` + `https://itch.io/api/1`
  (`itch/_api.py:18-19`; `ITCHIO_OAUTH_CLIENT_ID` line 12).

### A16. Bluesky / AT Protocol PDS (UwUChat + capsize-social)
- UwUChat: session via shared `capsize-bluesky` lib against the account's
  PDS (default `https://bsky.social`), plus public feed reads at
  `https://public.api.bsky.app/xrpc/app.bsky.feed.getAuthorFeed`
  (`projects/uwuchat/server/bluesky/_oauth.py:24,57-64`). Data: handle +
  **app password** (to the PDS only), post text on publish.
- capsize-social (counted in this row): `BlueskyAccountClient(service=account.pds_host)`,
  login on account create/update and before every content action
  (`capsize_social/routers/bluesky_accounts.py:99-100,135-136`,
  `routers/_bluesky_common.py:31-38`; default `pds_host="https://bsky.social"`,
  `schemas.py:14`, `models.py:37`). Trigger: request only. The exact XRPC
  hosts beyond the configured PDS live in the external `capsize-bluesky` /
  `atproto` libraries — **not opened; unresolved** (§8).

### A17. capsize-social service (UwUChat → first-party, configurable host)
- `SOCIAL_BASE_URL` default `http://127.0.0.1:8880`, `X-API-Key` from
  `SOCIAL_API_KEY` (`extensions/social/server/provider.py:21-25`).
  Carries social-connection operations incl. the Discord gateway-token
  fetch (A14). Loopback by default; egress only if operator repoints it.

### A18. capsize-persona service (UwUChat → first-party, configurable host)
- `PERSONA_BASE_URL` default `http://127.0.0.1:8879`
  (`extensions/persona/server/provider.py:23-27`). Trigger: Discord
  gateway messages (A14) and persona tools. Data: **message text, author
  and room identifiers** (`discord_gateway/persona.py:63-85`). Loopback by
  default; whatever LLM persona itself calls is out of this inventory's
  repos — unresolved downstream (§8).

### A19. FastSearch service (first-party, configurable host)
- Extension client: `FASTSEARCH_BASE_URL` default `http://127.0.0.1:8001`,
  `FASTSEARCH_API_KEY` header (`extensions/fastsearch/server/provider.py:26-31`).
- Engine web tools: same envs, but **empty base URL = silently no-op**
  (`tools/web_tools.py:61-64,144-147`); endpoints `/api/search/`,
  `/api/news/latest-summary/`, `/api/news/search/` carry the **search
  query** (lines 68-111, 149-154). Trigger: LLM tool call during a chat
  request. FastSearch's own downstream providers (its docstring mentions
  NewsAPI.org + DuckDuckGo News, web_tools.py:51-53) are a second hop
  outside these repos — unresolved (§8).
- Browser: UwUChat client polls same-origin `/api/v1/fastsearch/status`
  every 30 s (`client/components/layout/FastSearchIndicator.tsx:22`) —
  first-party only, not external egress. `client/api/spotify.ts:109`
  reads `VITE_FASTSEARCH_BASE_URL` (build-time; empty default).

### A20. Headlesscode / code-daemon sidecars (local/LAN)
- `projects/uwuchat/server/headlesscode_client.py`, `daemon_docker_client.py`,
  `host_exec_client.py`: operator-configured local/container endpoints for
  code sessions; **Beat polls running sessions every
  `HEADLESSCODE_POLL_SECONDS` (default 2 s)**
  (`server/tasks/periodic_tasks.py:28-30,57-66`). Data: code/task payloads
  to the operator's own daemon. Not internet egress unless repointed, but
  it is continuous background traffic a "local node" emits on its LAN.

### A21. Personal-knowledge gateway (opt-in, loopback default)
- `GET {CAPSIZE_KNOWLEDGE_GATEWAY_URL}` default `http://127.0.0.1:8790`,
  pulls `private_self` records into the local fact store
  (`projects/uwuchat/server/tasks/personal_knowledge_sync.py:25,39-44`).
  **Disabled unless `CAPSIZE_KNOWLEDGE_ENABLE_MEMORY_SYNC=1`** (lines
  32-36; Beat entry only registered then, periodic_tasks.py:68-81,
  interval default 900 s). Inbound data flow; request itself carries no
  user content beyond checkpoint/subject params.

### B7. Sidecar runtime clients (services — loopback, not external)
- `services/.../runtimes/sidecar_{llm,tts,stt,art}_client.py` and
  `daemon_client/gui_daemon_client.py` talk to locally-launched sidecar
  processes (llama.cpp/whisper/TTS/art daemons on loopback ports).
  Enumerated so the egress test can allowlist loopback explicitly rather
  than treat these as leaks. No external host literals in these modules.

### C5. Discord REST (capsize-social)
- `https://discord.com/api/v10` — `GET /users/@me` (token validation),
  `GET /guilds/{id}?with_counts=true`, `POST /channels/{id}/messages`
  (`capsize_social/discord_client.py:12,23-56`), plus channel-guild check
  `GET /channels/{id}` (`discord_channel_scope.py:14-19`). REST-only, no
  gateway (module docstring lines 3-7). Trigger: request (validate/post
  with a user-supplied bot token). Data: bot token, message content being
  posted. Control: no token stored = no calls; service-wide gate is the
  `SOCIAL_API_KEY` caller check (config.py:25-28).

---

## 4. Email / SMTP

### D1. SMTP (capsize-identity) — default host smtp.fastmail.com
- `smtplib.SMTP_SSL` (465) / STARTTLS (587), `src/capsize_identity/mail.py:39-56`;
  defaults `smtp_host="smtp.fastmail.com"`, `smtp_port=465`
  (settings.py:46-52), envs `CAPSIZE_SMTP_HOST/PORT/USER/PASSWORD`,
  `CAPSIZE_MAIL_FROM`, backend `CAPSIZE_MAIL_BACKEND=auto|smtp|console`.
- Trigger: request — verification / password-reset mail on account actions
  (`deliver()` mail.py:129-138; bodies contain one-time token links).
- Data: recipient address, subject, token link. **No send happens until
  user+password+from are set**: `auto` falls back to a console/log mailer
  in development and refuses to start in production (mail.py:82-126,
  settings.py:76-91). Control: `CAPSIZE_MAIL_BACKEND=console` (non-prod)
  or simply leaving SMTP creds unset outside production.

### A22. SMTP (airunner auth extension)
- `smtplib.SMTP(SMTP_HOST, SMTP_PORT)` + STARTTLS + login + send,
  `extensions/auth/server/email.py:93-99`; envs `AIRUNNER_SMTP_HOST/PORT/USER/PASSWORD/FROM/USE_TLS`
  (lines 34-40). Trigger: request (verification mail
  `send_verification_email` line 110, reset mail). Data: recipient,
  username, token link. **Unconfigured = logs and skips** (lines 42,
  73-81). Docstring mentions SendGrid/Mailgun/Postmark (lines 3-4) but the
  opened body implements plain SMTP only — no vendor HTTP API calls.

### A23. Fastmail JMAP ingest (UwUChat email sync) ⚠️ (background)
- Mailbox sync through the external `capsize-fastmail` JMAP client
  (`projects/uwuchat/server/email/__init__.py:1-15`); delta sync via
  JMAP `Email/changes` (`email/sync_delta.py:1-23`). Trigger: **Celery
  Beat every 4 h by default for every `connected` account**
  (`server/tasks/periodic_tasks.py:23-24,39-51`; superseded asyncio loop
  in `email/periodic_sync.py:29-51` with the same 4 h default), plus
  on-demand sync requests. Data: JMAP auth (account API token) outbound;
  mailbox content inbound, then chunked through A6 embeddings. Control:
  per-account connect/disconnect; `EMAIL_SYNC_HOUR/MINUTE` only reschedule.
  Exact JMAP host (`api.fastmail.com` expected) lives in the external lib
  — **not opened; unresolved** (§8).

No SMTP/IMAP/JMAP code in airunnerdesktop/services or capsize-social
(searched `smtplib|imap|jmap` — zero hits in either src).

---

## 5. Request-driven third-party APIs & arbitrary fetches

### A24. DuckDuckGo search (engine tools)
- `ddgs`/`duckduckgo_search` library `DDGS()` — queries DuckDuckGo's web
  endpoints (library-chosen hosts: html.duckduckgo.com / lite.duckduckgo.com
  family), `tools/search_providers/duckduckgo_provider.py:9-12,118,223`.
  Trigger: LLM `search_web`/`search_news` tool call. Data: **search query**
  (derived from user conversation). Control: engine has **no
  `is_duckduckgo_allowed` check on this path** (gap vs policy.py:14);
  disable by disabling the web-search tool category. Services version is
  gated (B8).

### A25. arXiv API
- `https://export.arxiv.org/api/query`,
  `tools/search_providers/arxiv_provider.py:24`. Trigger: LLM research
  tool. Data: query string. No policy gate in engine.

### A26. Arbitrary-URL scrape / fetch (engine) ⚠️ (LLM-directed)
- `scrape_website` tool → `WebContentExtractor.fetch_and_extract_with_metadata`
  (`tools/web_tools.py:399-463`, `tools/web_content_extractor.py:227+`),
  Scrapy `llm_guided_spider`, and vision image-URL loading
  (`llm/adapters/mixins/generation_vision_image_loading.py:35-38` via
  `safe_fetch_bytes`). Destination: **any http(s) URL the user pastes or
  the model chooses**, SSRF-screened by `url_safety.py` (private/loopback
  IPs blocked, size/redirect caps via `AIRUNNER_SCRAPER_*` envs,
  url_safety.py:198-208). Data: GET (URL itself may embed user content);
  fetched pages enter the prompt. Control: tool-category disable; no
  per-service policy key covers arbitrary fetch in the engine.

### A27. Open-Meteo weather + geocoding ⚠️ (per-turn, conditional)
- `https://api.open-meteo.com/v1/forecast` +
  `https://geocoding-api.open-meteo.com/v1/search`
  (`services/weather_service.py:28-29,109-119`). Triggers: weather RPC /
  LLM weather tool (request), and **ambient per-turn injection**: when a
  chatbot has `use_weather_prompt=True` and the user profile has lat/lon,
  every conversational turn fetches weather (1 h cache)
  (`llm/managers/prompt_builder/per_turn_context.py:230-253`). Data sent:
  **user latitude/longitude** (2-dp dedup bucketing lines 48-58, full
  precision in the request params). Control: `privacy/allow_openmeteo`
  (enforced per_turn_context.py:248) — but defaults **allow** in engine
  policy.py:37. Services default is deny (B9).

### A28. Nominatim (OpenStreetMap) geocoding
- `https://nominatim.openstreetmap.org/search|reverse`,
  `api/routes/rpc_location.py:16-17,41-46,86-91`, UA identifies the
  project repo (lines 18-20). Trigger: request (`/api/v1/geocode/*`).
  Data: city/country string or exact lat/lon. No policy-key gate.

### A29. ip-api.com GeoIP (auth extension) ⚠️ (default-on, no off switch)
- `http://ip-api.com/json/{ip}?fields=countryCode` — **plain HTTP** when
  no key; `https://pro.ip-api.com/...` with `AIRUNNER_GEOIP_API_KEY`
  (`extensions/auth/server/geoip_lookup.py:59-67,110-122`).
- Trigger: **every registration and login with a public client IP**
  (`check_geoblock` geoblock.py:262-287, called from
  `extensions/auth/server/routes.py:302,650`). Data: **the end user's IP
  address** to a third party; 5-min cache (geoip_lookup.py:36-47).
- Control: blocked-list `AIRUNNER_BLOCKED_COUNTRY_CODES` defaults to
  EU/EEA+UK+others (geoblock.py:111-129) and an empty value re-selects the
  default list — and the lookup runs regardless of the list's contents.
  **No env disables the lookup itself.** Fail-closed: provider outage =
  logins denied (geoblock.py:272-276). On a purely local node (loopback/
  private client IPs) `resolve_country` short-circuits (geoblock.py:266-278,
  290+) — so this fires only when the node serves public-IP clients.

### A30. Kiwix catalog
- `https://browse.library.kiwix.org/catalog/v2/entries`
  (`kiwix_api.py:26,44-45` via `safe_fetch_url`). Trigger: request
  (offline-library browse). Data: language/search query. ZIM payloads
  then download from URLs inside the catalog response. No policy gate.

### A31. Google OAuth (auth extension)
- `https://accounts.google.com/o/oauth2/v2/auth`,
  `https://oauth2.googleapis.com/token`,
  `https://www.googleapis.com/oauth2/v2/userinfo`
  (`extensions/auth/server/oauth.py:32-34`, httpx line 19). Trigger: user
  clicks Google sign-in. Data: auth code client-side redirect, then
  code+secret exchange server-side. Control: `AIRUNNER_GOOGLE_CLIENT_ID/SECRET`
  unset = feature hidden (lines 25-29).

### A32. Stripe billing (auth extension)
- Stripe SDK → `https://api.stripe.com` (SDK default):
  `stripe.Customer.create(email, name, metadata{account_id})`
  (`extensions/auth/server/stripe_routes.py:186-197`), checkout/portal/
  subscription/refund/dispute calls (lines 276,296,340,485-504,593-613,656).
  Trigger: request (billing actions); webhook handling is inbound
  (signature-verified, `stripe_routes_webhook.py:61`). Data: customer
  email + username + account id, price/subscription ids — no card data
  (hosted checkout). Control: `STRIPE_API_KEY` unset = 503 (lines 159-163).

### A33. GitHub API (UwUChat coding-job tools)
- `POST https://api.github.com/repos/{repo}/issues` and status `GET`,
  Bearer `GITHUB_TOKEN` (`projects/uwuchat/server/tools/coding_job_tools.py:121-139,175-184`).
  Trigger: LLM tool, but **two-step user confirmation required**
  (`confirmed=False` returns a confirm prompt, lines 109-120). Data: task
  description text → **public/private GitHub issue**. Control: token
  unset = tool no-ops.

### A34. Mattermost (UwUChat tool)
- Operator-configured Mattermost server via its driver
  (`projects/uwuchat/server/tools/mattermost_tools.py:49-100,137+`;
  per-role token envs). Trigger: LLM tool call. Data: message content to
  the configured (usually self-hosted) server. Unconfigured = no-op
  message (line 220).

### A35. Capsize Identity OIDC — browser side (UwUChat client)
- The browser fetches `{issuer}/.well-known/openid-configuration`, then
  POSTs the token endpoint and GETs JWKS on the **configured issuer
  origin only** (`client/auth/capsizeOidc.ts:55-93,197`,
  `capsizeIdToken.ts:19`); issuer comes from same-origin
  `/api/v1/auth/capsize/config` (`client/api/capsize.ts:48`). Trigger:
  user clicks Capsize sign-in/link. Data: PKCE auth code flow; no prompt
  data. Default issuer in identity settings is `https://capsize.online`
  (identity settings.py:32) — a local node operator can point this at a
  self-hosted identity instead.

### A36. Browser-rendered third-party resources (clients)
- Avatar `<img src>` accepts arbitrary http(s) URLs (e.g. Steam CDN)
  (`projects/uwuchat/client/utils/avatar.ts:13-18`) — the browser leaks
  viewer IP/UA to that host on render, no proxying. Profile "social
  links" are outbound `<a href>` templates for ~35 networks
  (`client/data/socialLinks.ts`, e.g. x.com:91, bsky.app:98) — navigation
  only on click, not fetches. No third-party fonts/trackers/embeds found
  in either client's opened entry points.

### B8. DuckDuckGo + arXiv (services)
- Mirrors A24/A25 under `services/.../tools/search_providers/`, but DDG is
  policy-gated: `tools/web_tools.py:171,248` checks
  `is_duckduckgo_allowed()` (which itself is offline-denied by default).

### B9. Open-Meteo (services) — default OFF
- `llm/managers/agent/weather_mixin.py:92` checks
  `is_openmeteo_allowed()`; services default for the key is `False`
  (`downloads/policy.py:33`) *in addition to* offline-first. Two locks;
  the model answer for A27.

### B10. Arbitrary-URL fetch (services)
- `tools/web_content_extractor.py:319` and the downloads route
  (`api/routes/downloads.py:205`) go through `safe_fetch_url/bytes`,
  which enforce SSRF rules **and `OfflineModeBlocked`**
  (`url_safety.py:43-66,149+`). Destination is still user/LLM-chosen once
  online mode is explicitly enabled.

### B11. Kiwix (services)
- `services/.../kiwix_api.py:43` via `safe_fetch_url` — offline-blocked
  by default, unlike engine A30.

---

## 6. Update checks

### U1. Services update check — opt-in, no production endpoint wired
- `services/.../downloads/update_check.py:1-12,125-144`:
  `check_for_updates(transport, current_version, *, opt_in)` **raises
  unless `opt_in=True` and refuses while `AIRUNNER_OFFLINE_MODE=1`**
  (lines 89-97,136-139); "Nothing runs at import or startup" (line 11).
  The transport is an injected `Protocol` (lines 54-68) — **no concrete
  production transport or manifest URL exists in opened src**, so today
  this makes zero network calls in a shipped local node. When wired, it
  would fetch a signed manifest + artifact (sha256/size verified,
  lines 156-188) — version string is compared locally; the fetch itself
  reveals IP + timing to the manifest host. **Host unresolved until a
  production transport lands** (§8).

### U2. Engine — dead setting, no update egress
- `ApplicationSettings.latest_version_check` (default `True`,
  `database/models/application_settings.py:170-175`; mirrored in services
  at `application_settings.py:177-184`) has **no consumer** in either src
  tree (searched) — vestige of the desktop GUI. No pypi/github-release
  check exists in the server paths a local node runs.

### U3. capsize-social / capsize-identity — none
- No update/version-check code in either src (searched
  `update|latest|pypi|release` call paths; only CRUD "update" handlers).

---

## 7. Analytics / telemetry / error reporting

### T1. Sentry — engine server (opt-in only)
- `server/src/airunner_engine/api/server_sentry.py:44-67`: init **no-ops
  unless `SENTRY_DSN` is set** (lines 53-55); called once at app creation
  (`api/server.py:323`). When on: exceptions + traces (10% sample) POST
  to the DSN's Sentry ingest host (operator's own project — could be
  sentry.io or self-hosted). Privacy posture is deliberate:
  `send_default_pii=False`, `max_request_body_size="never"`, and a
  `before_send` scrubber strips request bodies so prompts never leave
  (lines 33-41,63-66). Stack traces / route names / environment tag
  (`AIRUNNER_DEPLOYMENT_MODE`) still leave. Control: leave `SENTRY_DSN`
  unset (default).

### T2. Sentry — browsers (opt-in only, weaker scrubbing)
- `projects/uwuchat/client/main.tsx:10-16` and `client/src/main.tsx:12-14`:
  `@sentry/react` init gated on build-time `VITE_SENTRY_DSN`,
  `tracesSampleRate: 0.1`. **No `before_send` scrubber and no
  `sendDefaultPii: false` in the opened browser inits** — if an operator
  builds with a DSN, default SDK context (URL, UA, breadcrumbs) goes to
  that Sentry host. Off unless the build sets it.

### T3. Everything else — none found
- Zero hits for PostHog, Segment, Mixpanel, Amplitude, Google Analytics/
  gtag, Plausible, Matomo, Firebase, or home-grown `/telemetry`/`/analytics`
  beacons across all four src trees (searched by name). Token-usage/cost
  accounting (A7's consumers) is local-DB only. capsize-social and
  capsize-identity have **no** error-reporting SDK at all. Services has
  no Sentry either (searched — zero hits in services src).

---

## 8. DNS-only egress

### N1. SSRF-guard resolution (identity, engine, services)
- capsize-identity resolves every remote actor/inbox host before fetching
  (`validate_remote_url(..., resolve_dns=settings.actor_resolve_dns)`,
  federation_helpers.py:21,62; default `True`, settings.py:34 →
  `CAPSIZE_ACTOR_RESOLVE_DNS=false` disables the *check*, not resolution
  itself). Engine/services `url_safety._resolve_host_ips` call
  `socket.getaddrinfo` on every `safe_fetch_*` (services url_safety.py:127-146).
  Effect: the system resolver sees every federation/scrape hostname even
  for requests later blocked — relevant if the threat model includes a
  hostile upstream resolver.

### N2. Ordinary resolution
- Every https/wss row above implies a DNS lookup via the OS resolver
  (Do53/DoH per host OS config — none of the four codebases pin a
  resolver). No hardcoded DNS servers, no DoH endpoints, no mDNS/LLMNR
  code found. NodeInfo/WebFinger in identity are **served**, not fetched
  (`routes_federation.py:26-56`) — listed to forestall a false positive.

---

## 9. ⚠️ Default-without-explicit-user-action — consolidated flags

| # | Where | What leaves, by default | Off switch |
|---|-------|------------------------|------------|
| F-1 | Engine startup (A7) | Boot beacon GET to openrouter.ai, every start | `AIRUNNER_SKIP_CATALOG_SYNC=1` (startup only; pricing-path fetches unswitchable) |
| F-2 | UwUChat embeddings (A6) | Indexed document/email/query **text** to OpenRouter, incl. background jobs | `AIRUNNER_EMBEDDING_PROVIDER=local` |
| F-3 | UwUChat cloud pipeline (A1) | Full prompts to OpenRouter unless local routing envs set | `AIRUNNER_LLM_PROVIDER=ollama` / `UWUCHAT_CHAT_DAEMON_URL`; `privacy/allow_openrouter=false` |
| F-4 | `from_pretrained` loads (A10/B5) | Repo-id resolution + ETag checks to huggingface.co; bypasses consent policy **and** services offline mode | `HF_HUB_OFFLINE=1` (operator env; nothing sets it) |
| F-5 | Per-turn weather (A27) | User lat/lon to Open-Meteo per turn (cached 1 h) when profile+chatbot flags set | `privacy/allow_openmeteo=false` (engine defaults allow) |
| F-6 | GeoIP (A29) | End-user IP to ip-api.com (plain HTTP sans key) on every public-IP login/register | **None** — no env disables the lookup |
| F-7 | Discord gateway (A14+A18) | Persistent Discord WS at boot; channel text → persona service → its LLM | DB rows only; no env kill-switch found |
| F-8 | Email Beat (A23) | JMAP polling every 4 h per connected account | Disconnect account (per-user action, then automatic forever) |
| F-9 | Identity auto-Accept (D2/D3) | Actor fetch + signed Accept to any remote that Follows a local user | None in settings (public metadata only) |
| F-10 | Engine consent defaults (§0) | policy.py ships allow-all; consent screen exists (`privacy/consent_shown`, policy.py:49-51) but services are pre-allowed before it | Set each `privacy/allow_*=false` |

Explicitly **not** default-on: Sentry server+browser (T1/T2), Stripe (A32),
Google/Twitch/Steam/Spotify/itch linking (A15/A31), GitHub issues (A33,
confirm-gated), personal-knowledge sync (A21, double opt-in), services
update check (U1, unwired + opt-in + offline-refused), **all of
capsize-social federation** (C1-C3, default closed), identity SMTP (D1,
inert until creds set), and **everything in airunnerdesktop/services
behind `is_service_allowed`/`safe_fetch_*`** (offline-first, §0) — with
the single B5/F-4 exception.

Also noted for completeness: inbound-only surfaces that are *not* egress —
engine/uwuchat WebSocket APIs (clients connect in), Celery/Redis broker
traffic, Postgres, inter-daemon loopback (B7), Stripe webhooks (inbound),
identity OIDC issuer endpoints (served). The eval harness (A8/A11) and
CLI download scripts (`bin/airunner_civitai_download.py`,
`bin/airunner_hf_download.py`) only run when an operator invokes them.

---

## 10. Unresolved (named gaps — bodies not in scope / not opened)

1. `capsize-bluesky` + `atproto` libraries (A16/C5): exact XRPC hosts
   beyond the configured PDS ( plc.directory DID resolution is typical
   for AT Protocol) — external packages, not in the four repos' src.
2. `capsize-fastmail` JMAP client (A23): exact session/discovery hosts.
3. FastSearch server's own downstream providers (A19 second hop) and
   capsize-persona's LLM provider (A18 second hop) — separate services.
4. Services update manifest host (U1) — no production transport exists yet.
5. `transformers`/`diffusers`/`ddgs`/`discord.py`/Stripe SDK internal
   endpoints are library defaults as cited; their CDN redirect targets
   (e.g. HF `cdn-lfs.huggingface.co`) follow from those libraries.
6. Deployment artifacts (docker-compose files, `deploy/`) may repoint
   `*_BASE_URL` envs — config, not code; out of the opened-src scope.

---

## 11. Automated egress test design (ready to card)

**Goal:** a CI gate that fails if any process, in its shipped default
configuration, opens a non-loopback connection that is not on a reviewed
allowlist — and fails harder if *content* (canary prompt/document text)
appears in any outbound payload.

### 11.1 Harness (per repo, same shape)
1. **Network jail.** Run the service under test in a Linux network
   namespace (`unshare -n` wrapper or a compose network with
   `internal: true`) whose only route out is a test-controlled gateway:
   - a **sinkhole DNS** (e.g. dnsmasq/`coredns` test plugin or
     `/etc/hosts` + `RES_OPTIONS`) that logs every qname and answers
     everything with the sink's IP;
   - a **TLS-terminating sink** (mitmproxy in transparent mode, or a
     small asyncio listener on 443/465/587/11434) with a CA injected via
     `SSL_CERT_FILE`/`REQUESTS_CA_BUNDLE`/`NODE_EXTRA_CA_CERTS`, logging
     SNI, method, path, headers, and body hash + first 4 KiB;
   - raw `tcpdump`/eBPF (`bpftrace` kprobe on `connect`) as the
     ground-truth backstop for non-HTTP egress (SMTP, Discord WS,
     JMAP, Nostr wss) so nothing bypasses via IP literals.
2. **Phases** (fresh state, empty model cache, default env per repo):
   (a) cold boot + 60 s idle; (b) register/login; (c) one chat turn with
   canary text `EGRESS_CANARY_<uuid>` in the prompt, in an uploaded KB
   document, and in profile lat/lon fields; (d) one download-model
   action pointed at the sink; (e) 5 min idle with Beat/background
   running (compress schedules via env where available, e.g.
   `EMAIL_SYNC_HOUR`, `HEADLESSCODE_POLL_SECONDS`).
3. **Assertions:**
   - **DENY-BY-DEFAULT:** the set of sink-observed `(host, port, phase)`
     triples ⊆ that repo's committed `egress_allowlist.yaml` (seeded
     from this inventory's rows). Any new host = red build + diff in the
     failure output.
   - **CANARY:** `EGRESS_CANARY_*` never appears in any sink body/header
     except on allowlisted *content* rows the test explicitly exercised
     (model-provider rows when a cloud provider is deliberately
     selected). In the **default-config** run, canary must appear
     **nowhere** for services (offline-first) and only on F-2/F-3 rows
     for the engine — pin those as expected-fail/xfail tests so fixing
     F-2/F-3 flips them.
   - **STARTUP SILENCE (target state):** phase (a) produces zero
     non-loopback connects. Today this **fails** for the engine (F-1,
     F-7 when rows exist) — land it as xfail citing F-1 until
     `AIRUNNER_SKIP_CATALOG_SYNC` becomes the default or the pricing
     path gains a gate.
   - **OFFLINE ENFORCEMENT (services):** with default env, phases (a)-(e)
     produce **zero** non-loopback connects *including DNS qnames for
     non-loopback domains*; specifically assert a model-load phase
     (B5/F-4) — expected-fail today until `HF_HUB_OFFLINE=1`/
     `local_files_only` is wired.
   - **DNS LEDGER:** assert the qname set ⊆ allowlist hosts (catches
     N1 resolver leakage and IP-literal bypass attempts fail the
     connect-level backstop instead).

### 11.2 Cheap pre-gates (static, run on every PR, no jail needed)
1. **New-destination lint:** ripgrep diff for
   `(https?|wss)://` literals + `(httpx|requests|aiohttp|urlopen|websockets\.connect|smtplib|from_pretrained|snapshot_download|DDGS\()`
   in changed src files; any hit whose host/env is not already a row in
   `egress_allowlist.yaml` fails with "add an inventory row or remove".
2. **Policy-coverage test (engine+services):** AST walk asserting every
   module under `downloads/`, `tools/search_providers/`, `cloud/`,
   `services/weather_*` references its `is_*_allowed()` gate — would
   have caught the A24/A7 gate gaps.
3. **Unit contract tests:** monkeypatch socket layer
   (`pytest-socket --disable-socket`, allow loopback) around: app
   factory + lifespan startup (catches F-1), token-usage cost lookup
   (A7), login route (F-6), embedding of a canary doc (F-2),
   `check_for_updates(opt_in=False)` and offline (U1 invariants),
   identity inbox Follow handling (F-9 recorded as the *only* permitted
   outbound in that test), social publication with bridge disabled
   (assert zero connects, 503).

### 11.3 Per-repo seeding from this inventory
- airunner: allowlist = A1-A36 + T1/T2 **only when their envs are set**;
  default-config run should converge to {A7 (xfail F-1), A5 loopback/LAN,
  A20 loopback}. Card blockers: F-1 gate, F-2 default, F-4 env wiring,
  F-6 off-switch.
- airunnerdesktop/services: default-config allowlist = **∅ non-loopback**;
  online-mode run (`AIRUNNER_OFFLINE_MODE=0`) allowlist = B1-B11 + U1
  (once a transport exists). xfail: B5.
- capsize-social: default allowlist = ∅; configured run = C1-C5 (+ A16 PDS) with
  relay host = sink (assert non-allowlisted relay ⇒ 403 and zero ws
  connects).
- capsize-identity: default allowlist = ∅ at boot/idle; request-phase =
  D1 (sink SMTP), D2/D3 (sink remote actor/inbox), N1 qnames for those
  hosts only. Assert a Follow from an actor URL whose host resolves
  private ⇒ refused **and** no connect (SSRF regression).

### 11.4 Pass criteria to write on the card
- All four repos carry `egress_allowlist.yaml` + jail test in CI
  (nightly if jail is slow; static pre-gates per-PR).
- Zero unexplained `(host, port, phase)` triples; every allowlist entry
  cites an inventory row id (A/B/C/D/T/U/N) from this file.
- Canary string absent everywhere in default-config runs except
  explicitly-xfailed F-rows, each xfail linked to its fix card.

## Addendum (orchestrator, Wave 3 adversarial catch)

### A37 Web Push (missed in first pass)

`server/src/airunner_engine/notifications/push_service.py:36-48` calls
`pywebpush.webpush()` to per-subscription browser push endpoints
(FCM/Mozilla/Apple hosts come from each subscription, not a pinned
constant). VAPID keys come from `VAPID_PRIVATE_KEY`,
`VAPID_PUBLIC_KEY`, `VAPID_CLAIMS_EMAIL` env
(`push_service.py:22-24`); push is disabled unless both keys are set
(`push_service.py:30`). Routes live in
`server/src/airunner_engine/api/routes/rpc_push.py`. Trigger: server
sends a notification. Data: notification title/body to the browser
vendor push service. Local Node default must be off (no VAPID keys).
