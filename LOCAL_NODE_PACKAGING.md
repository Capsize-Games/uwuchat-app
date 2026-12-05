# Local Node Packaging — Card A1 Design

Status: design only, read-only audit. No repo edited.
Contract: `/home/joe/Projects/airunner/projects/uwuchat/LOCAL_ARCHITECTURE.md:20-32`
(one install; loopback UI+API; local data/keys; Capsize services optional;
node works without any of them) and `:54-66` (no telemetry/phone-home;
no silent local→cloud fallback; local embeddings for private data)
and `:80-92` (one router, local GGUF default, BYOK in OS keyring,
signed artifacts + SBOM + canary/rollback).

Legend: **[EXISTS]** opened body/artifact. **[GAP]** no switch/code today;
named as a build slice, never papered over with an invented env var.
**[HUMAN]** needs owner credentials/accounts/money.

---

## 0. How UwUChat runs today (evidence)

### 0.1 Compose dev stack — the only complete runnable shape [EXISTS]

`/home/joe/Projects/airunner/docker-compose.yml`:

| Service | Evidence | Notes |
|---|---|---|
| `server` | `:84-175`, image `uwuchat-server:local`, `docker/Dockerfile`, port `${AIRUNNER_BIND_ADDRESS:-127.0.0.1}:${AIRUNNER_HTTP_PORT:-8080}:8080` `:159`, health `GET /health` `:165` | Bind-mounts `./server ./extensions ./projects` — source, not an artifact. `AIRUNNER_BASE_PATH=/data`, `AIRUNNER_DATABASE_URL=postgresql+psycopg://…@db:5432/…`, `AIRUNNER_REQUIRE_POSTGRES=1`, `AIRUNNER_ALLOW_DEV_SEED:-1` (dev logins `admin@example.com/admin123` `:29-32`) |
| `db` | `:63-82` `pgvector/pgvector:pg16`, volume `airunner_pgdata` | Server is **Postgres-only**: `/home/joe/Projects/airunner/server/src/airunner_engine/database/session.py:1` "PostgreSQL only" |
| `airunner-redis` | `:46-61` | Celery broker/result + distributed limiter |
| `celery`, `celery-sync`, `celery-beat` | `:226-352` | Same image, queues `default,downloads` / `sync`; Beat drives email sync etc. |
| `capsize-persona` `:181-200`, `capsize-social` `:206-221` | built from sibling repos, own SQLite volumes | Called over HTTP by server extensions |
| `client` (profile `client`) | `:355-380` Vite dev server `node:22`, `npm install && npm run dev`, port `VITE_PORT:-5173` loopback | **No production static-UI serving in server today** — grep for `StaticFiles` in `server/src/airunner_engine/api/server.py` = 0 hits. Hosted shape adds Caddy (`projects/uwuchat/deploy/Caddyfile`: `/api/*→server:8080`, else `→client:5173`) |

Wrapper: `/home/joe/Projects/airunner/scripts/docker.sh` — `./scripts/docker.sh up`
auto-layers GPU override, **prompts for OpenRouter key on first run and writes
`projects/uwuchat/.env`** (`ensure_project_env` `:239-286`, `prompt_openrouter_key`
`:189-217`), mirrors it to `HEADLESSCODE_OPENROUTER_API_KEY`, defaults HeadlessCode
on. This is the opposite of offline-first and must not be reused as the Local
Node first-run.

Live proof (2026-10-31, this machine): `docker ps` shows
`airunner-server-1 uwuchat-server:local 127.0.0.1:8080->8080 Up 34h (healthy)`,
`airunner-db-1`, `airunner-airunner-redis-1`.
`docker exec airunner-server-1 python -c "…urlopen('http://127.0.0.1:8080/health')"`
→ `{"status":"healthy","version":"5.0.0",…}`. In-container env (values redacted
where secret): `PYTHONPATH=/app/server/src:/app:/opt/ext-deps`,
`AIRUNNER_BASE_PATH=/data`, `AIRUNNER_LLM_PROVIDER=ollama`,
`AIRUNNER_EMBEDDING_PROVIDER=local`, `AIRUNNER_SKIP_CATALOG_SYNC=1`,
`AIRUNNER_EXTENSIONS=extensions.auth.config,…,projects.uwuchat.config`.
So the *owner's own* stack already runs the F-1/F-2/F-3 mitigations by env —
they are just not the shipped defaults.

### 0.2 Desktop companion — client only, does not start a node [EXISTS]

`/home/joe/Projects/airunner/projects/uwuchat/desktop_companion/README.md:41`
"The companion does not start the UwUChat server or model." QtWidgets/PySide6
shell (`pyproject.toml:12` PySide6 6.9.0, `keyring>=25`, `uwuchat-api-client`),
entry `uwuchat-companion --origin http://127.0.0.1:5173` (API defaults :8080),
HTTP only on loopback, tokens at
`$AIRUNNER_BASE_PATH/uwuchat-companion/{uwuchat-token,capsize-session.json}`
owner-only (`README.md:43-51`), no local transcripts/recovery keys persisted.

Packaging machinery [EXISTS], all from one PyInstaller onedir bundle
(`packaging/README.md:8-30`, `packaging/build_onedir.py`, `packaging/uwuchat.spec`;
deterministic `--noconfirm --clean PYTHONHASHSEED=0`, no UPX; verify =
`packaging/verify_bundle.py --net-off` → `SELFTEST PASS`/`VERIFY PASS`):

- Linux `.deb`: `packaging/linux/build_deb.py` (pure-Python ar/tar, `/opt/uwuchat/`
  + `/usr/bin/uwuchat` + `.desktop`, Ubuntu 24.04 depends list). Built artifact
  present: `packaging/dist/uwuchat_0.1.0_amd64.deb` (`dpkg-deb -f`: Package
  `uwuchat`, Version `0.1.0`, amd64). **Requires root to install — wrong default
  for non-technical; keep as secondary.**
- Linux AppImage: `packaging/linux/build_appimage.py` (pinned appimagetool 1.9.1
  sha256). Per-user, no root — recommended Linux primary.
- Windows: Inno Setup `packaging/windows/uwuchat.iss` — per-user
  `%LOCALAPPDATA%\UwUchat`, `PrivilegesRequired=lowest`, data outside install
  dir preserved on upgrade/uninstall-prompt. Header `:12-13`: "Unsigned build:
  code signing needs an owner decision" **[HUMAN]**.
- Onedir tree present: `packaging/dist-linux/uwuchat/_internal/{PySide6,…}`.
- **macOS: nothing.** No `.dmg`/`.app` builder under
  `desktop_companion/packaging/` or `airunnerdesktop/packaging/` (searched).
  PyInstaller onedir *can* run on a mac runner (same `build_onedir.py`), but
  `.app`/DMG assembly, signing, notarization are all new work **[GAP][HUMAN]**.

### 0.3 airunnerdesktop services packaging — the reusable node machinery [EXISTS]

This is the most mature per-user, no-root, no-Docker machinery in the fleet,
for the **services daemon** (not the UwUChat engine server — different codebase,
see §1.1 decision):

- Bundle spec: `/home/joe/Projects/airunnerdesktop/packaging/linux/services-bundle-spec.toml`
  — PyInstaller 6.12.0 `onedir`, entry `airunner_services.daemon:main`,
  Qt-free, exclusions gate (no `*.gguf/*.safetensors/.env/*.pem/*secret*/*.db`
  in bundle `:371-405`), sidecars in `bin/` (`llama-server`,
  `whisper-server` `:361-369`).
- Sidecar staging: `packaging/linux/stage-sidecars.sh` (pinned tarball →
  `bin/`, manifest extended atomically, fail-closed). Binaries present:
  `airunnerdesktop/build/runtime-sidecars/linux/bin/{llama-server,whisper-server}`.
  Resolution: `services/src/airunner_services/runtimes/bundled_runtime_paths.py:14-43`
  (env override `AIRUNNER_LLAMA_SERVER_BIN` → `$AIRUNNER_BUNDLE_ROOT/bin/<name>` → PATH).
- Per-user install: `packaging/linux/install.sh` + `MANUAL_INSTALL.md` — no
  root/Python/Docker; layout `~/.local/share/airunner/{versions/<ver>,bin/,data/}`
  + menu entry; refuses system prefixes; reinstall replaces only
  `versions/<ver>`, never `data/`.
- Upgrade/rollback: `packaging/linux/upgrade.sh` — stage to
  `versions/.staging-<ver>-<pid>`, verify, atomic `current` symlink swap,
  keep-previous, `upgrade-state.json`; rollback re-points `current` only
  (never downgrades a migrated DB; daemon snapshots DB pre-migration).
- Uninstall: `packaging/linux/uninstall.sh` + `UNINSTALL.md` — data preserved
  by default; `--delete-data --yes` deletes an allowlist only
  (`airunner.db*`, `settings.json`, `service.log`); `models/ media/ backups/`
  never deleted.
- Debian system packages also exist (older shape):
  `/home/joe/Projects/airunner_6.1.3-1_all.deb`,
  `airunner-services_6.1.3-1_all.deb` (`dpkg-deb -f`: `airunner-services 6.1.3-1 all`),
  `airunnerdesktop/debian/{control,rules,airunner.airunner-headless.service,…}`.
  Systemd unit exists there for the headless daemon.
- Update check (opt-in, **unwired**): `services/src/airunner_services/downloads/update_check.py:1-12,125-144`
  — `check_for_updates(transport, current_version, opt_in=…)` raises unless
  `opt_in=True`, refuses while `AIRUNNER_OFFLINE_MODE=1`, verifies signed
  manifest + sha256/size. Transport is an injected `Protocol` (`:54-68`);
  **no production manifest URL/host exists** (EGRESS U1). [GAP for §1.5]

### 0.4 The core problem A1 must solve

There are **two server codebases** and neither is today a one-install Local Node:

1. **UwUChat engine server** (`airunner/server` + `projects/uwuchat`) — the
   actual chat product. Needs Postgres+pgvector, Redis, 3 Celery processes,
   Vite-or-Caddy for UI, sibling persona/social services. Consent defaults
   allow-all (F-10). Cannot be handed to a non-technical user as-is.
2. **Services daemon** (`airunnerdesktop/services`) — offline-first, SQLite,
   onedir-packaged, GGUF sidecar — but it is the AIRunner art/LLM daemon,
   **not** UwUChat (no UwUChat accounts/conversations/portable bundles).

A1 therefore cannot "package what exists". It must pick a convergence (§1.1)
and the acceptance test (§6) must fail until the F-flag gaps (§2) close.
Presenting the compose stack or the companion .deb as "the Local Node" would
be a false claim.


---

## 1. One-install Local Node shape

### 1.1 Decision A1-D1: node runtime (recommendation, owner-confirmable)

**Recommended: one per-user bundle, three co-located processes supervised by
the companion shell — no Docker, no root, no system Python.**

```
UwUChat (companion shell, tray)          <- the thing the user clicks
  └─ supervisor (new, small)
       ├─ uwuchat-node  (engine server, single-tenant, loopback :8080)
       │     ├─ embedded Postgres (user-space, data dir)   [GAP: slice S1]
       │     ├─ in-process task runner replacing Celery+Redis for
       │     │    single-user queues                        [GAP: slice S1]
       │     └─ serves built client/ statics + /api/v1/*   [GAP: slice S2]
       ├─ llama-server sidecar (bin/llama-server, loopback, GGUF) [EXISTS binary]
       └─ (optional) whisper-server sidecar                 [EXISTS binary]
Browser (default) -> http://127.0.0.1:8080/     Companion -> same origin
```

Why not the alternatives:

- **Ship compose to end users:** rejected. Requires Docker Desktop install
  (admin, virtualization, GBs), breaks offline first-run (image pulls), and
  `docker.sh` prompts for a cloud key. Compose remains the *self-host/dev*
  variant (§5), exactly as `LOCAL_ARCHITECTURE.md` separates shapes.
- **Rebuild UwUChat on the services daemon:** rejected for v1 scope. Services
  has the right packaging/offline posture but none of the UwUChat product
  surface (chatbots, encrypted history, portable bundles
  `projects/uwuchat/server/PORTABLE_BUNDLES.md`). Reuse its *machinery*
  (onedir spec shape, install/upgrade/uninstall scripts, sidecar staging,
  offline policy), not its daemon.
- **Embedded Postgres vs SQLite port:** engine session layer is
  Postgres-only (`database/session.py:1,41-55`; pgvector type in tenant
  search_path `:77`). A SQLite port touches migrations + vector store.
  User-space Postgres (initdb in the data dir, unix-socket/loopback-ephemeral
  port, supervised) is the smaller honest slice; a spike (S0) must prove
  pgvector availability per OS or fall back to local-e5 + non-vector search
  for v1. **[GAP] No embedded-Postgres machinery exists in either repo
  (searched packaging trees). Do not promise a date before S0.**
- **Celery/Redis:** for one user, replace with an in-process/SQLite- or
  Postgres-backed job table + worker thread; keep Celery only in compose
  variant. Beat jobs (email 4h, headlesscode poll) default **off** locally
  (§2 F-7/F-8). **[GAP S1]**

Fallback if S0 fails: v1 Local Node = companion + services-style bundle that
*manages a local compose stack* is **not** acceptable as "one install" — if
S0 fails, A1 must return to owner with the SQLite-port cost, not silently
ship Docker.

### 1.2 Installer per OS (from existing machinery)

One version, one bundle layout on every OS (mirrors services P05/P06):
`<prefix>/versions/<ver>/{uwuchat-node, uwuchat(companion), bin/llama-server,
client/(built statics), legal/, bundle-manifest.json, VERSION}` +
`<prefix>/current` link/copy + launcher. Models/DB/settings never inside
`versions/` (services-bundle-spec exclusions are the template).

| OS | Primary artifact | Built by | Status |
|---|---|---|---|
| Linux x86_64 | `UwUChat-<ver>-x86_64.AppImage` (per-user, double-click) + `.tar.zst` fallback | Extend `desktop_companion/packaging/linux/build_appimage.py` to stage node+sidecar+statics into the AppDir; `AppRun` starts supervisor | AppImage builder [EXISTS] for companion only; node payload [GAP S5] |
| Linux (Debian/Ubuntu) | `uwuchat_<ver>_amd64.deb` (secondary, needs sudo — label it) | Extend `packaging/linux/build_deb.py` staging (`/opt/uwuchat`) | [EXISTS] companion-only; node payload [GAP S5]. Apt-repo distribution is an owner infra decision, not assumed |
| Windows x64 | `UwUchat-Setup-<ver>-x64.exe` per-user, no admin | Existing `packaging/windows/uwuchat.iss` + `build_setup.py`; add node payload + supervisor entry; keep `PrivilegesRequired=lowest`, data-preserved uninstall | [EXISTS] companion-only. **Unsigned → SmartScreen warning until [HUMAN] cert (§8)** |
| macOS (arm64 first) | `UwUChat-<ver>.dmg` with `UwUChat.app` | New: PyInstaller onedir on mac runner (`build_onedir.py` is OS-parameterised) + `.app`/DMG assembly script | **[GAP S5][HUMAN]** Apple Developer ID + notarization (§8). Intel = second slice, do not block arm64 |
| All | `SHA256SUMS` + detached signature + SBOM (SPDX/CycloneDX) + `bundle-manifest.json` per bundle | Services pattern: manifest covers every byte (`stage-sidecars.sh`); SBOM/signing in release CI only (`LOCAL_ARCHITECTURE.md:89-92`) | Manifest [EXISTS pattern]; SBOM+release signing key **[GAP S6][HUMAN]** |

Rule: the OS installer is a *thin wrapper over the same onedir bundle*.
No OS gets different server code. `verify_bundle.py --net-off` pattern
(onedir layout + frozen `--help` + headless self-test, network namespace)
is extended to boot the node (§6).

### 1.3 First-run flow (non-technical, offline-capable)

No terminal, no `.env` editing, no cloud key prompt. Installer → launch:

1. **Welcome (1 screen).** "UwUChat runs on this computer. Nothing is sent
   anywhere unless you turn it on." Shows data folder (§3) with *Change…*.
   No account wall. No Capsize sign-in required (`LOCAL_ARCHITECTURE.md:47`
   local account mode).
2. **Create local unlock.** Username + password (local account) → derives/
   unwraps encryption keys on-device (`LOCAL_ARCHITECTURE.md:56-57`).
   Recovery key shown once with "save this; losing both password and this
   key loses encrypted history" (`:50-52`) + [Copy] [Download .txt]
   [I saved it]. Reuse companion rule: recovery keys shown in memory only,
   never persisted by the app (`desktop_companion/README.md:49-51`).
   **No dev seed accounts** — installer env sets `AIRUNNER_ALLOW_DEV_SEED=0`
   (compose default `1` at `docker-compose.yml:110` must never ship).
3. **Model choice (skippable, default local).** Three radio cards:
   (a) *On this computer (recommended, private)* — pick/download a GGUF
   (§4.1); if offline and none present, "Chat will be ready after you add
   a model file" + [Choose a .gguf file…]. Never blocks the rest of setup.
   (b) *Use my OpenRouter key (the provider sees your conversations)* —
   BYOK field (§4.2), exact wording per `LOCAL_ARCHITECTURE.md:59-61`.
   (c) *Decide later.* There is **no default cloud** and no silent fallback.
4. **Privacy defaults screen = §2 table in plain words**, all network
   features OFF, each with an opt-in toggle that names the destination
   (e.g. "Weather — sends approximate location to Open-Meteo"). [Continue]
   persists via `set_service_settings(..., consent_shown=True)`
   (`downloads/policy.py:69-78` engine) — consent is recorded *after*
   deny-defaults are written, fixing F-10's pre-allowed consent
   (EGRESS §9 F-10).
5. **Done.** Supervisor starts node+sidecar, waits for `GET /health=200`,
   opens `http://127.0.0.1:8080/` in the default browser and shows the
   companion tray/ghost. A "Node: Local · Network: Off" status pill is
   visible in both UIs (reads the §2 master switch, S3).

First run must complete with the network cable unplugged (§6 is the test).
Model *download* is the only step allowed to say "needs internet" and it
is deferrable.

### 1.4 Loopback UI, start/stop

- **URL: `http://127.0.0.1:8080/`** — matches today's server bind
  (`docker-compose.yml:159`, services `MANUAL_INSTALL.md:54`
  `curl http://127.0.0.1:8080/health`). Node serves built `client/dist`
  statics at `/` and API at `/api/v1/*` on the *same origin* (kills the
  Vite :5173/:5175 + proxy split in `projects/uwuchat/client/vite.config.ts`).
  Bind `127.0.0.1` only; LAN exposure is a self-host/compose concern (§5),
  never an installer option. Port busy → supervisor picks next free
  loopback port, records it in `<data>/node.json`, companion/browser use
  that; never bind `0.0.0.0` as a fallback.
- **Start:** OS app launch (menu/desktop/Start Menu/Applications) →
  supervisor → children → health-wait (≤40s, mirroring compose
  `start_period: 40s`) → open browser *only on explicit launch*, not on
  autostart. Single-instance via owner-only local socket (companion
  already does this: repeated launches contact the running process,
  `README.md:38-41`; `--background/--toggle/--quit` reuse).
- **Stop:** tray *Quit UwUChat* / companion `--quit` → supervisor stops
  sidecar, then node (drain WS), then embedded Postgres; closing the
  window collapses to tray (existing companion behaviour `README.md:33-36`),
  it does **not** kill the node — the distinction is labelled in the tray
  menu ("Hide window" vs "Stop node and quit").
- **Autostart:** OFF by default. Optional per-user login item
  (XDG autostart `.desktop` / HKCU Run / LaunchAgent) toggled in Settings;
  Windows installer registers none today (`uwuchat.iss:11`) and v1 keeps that.
- **Crash:** supervisor restarts a dead child ≤3 times with backoff, then
  surfaces "Node stopped — [Restart] [Open logs]" in companion; logs in
  data dir (§3), never uploaded (no Sentry DSN shipped, §2).

### 1.5 Update

- **Default: no phone-home.** Update check is opt-in only, reusing
  `update_check.py` invariants: `opt_in=True` required, refused while
  offline mode on, signed manifest + sha256/size verified before any
  install (`update_check.py:89-144` services). Settings toggle "Check for
  updates (contacts <update host>)" default OFF; manual [Check now]
  button always available and is itself the opt-in for that check.
- **Mechanics:** download artifact → verify vs manifest → stage as new
  `versions/<ver>` → DB snapshot → migrate on first boot of new version →
  atomic `current` swap → health-check; failure ⇒ re-point `current` to
  previous (data untouched). This is `upgrade.sh` P07 verbatim; port its
  state file (`upgrade-state.json`) and `--keep-previous 1`.
- **Channels:** stable/canary per `LOCAL_ARCHITECTURE.md:89-92`; canary is
  a Settings opt-in, stable default.
- **[GAP S6]** Production `UpdateTransport` + manifest host do not exist
  (EGRESS U1: "no concrete production transport or manifest URL in opened
  src"). v1 may ship with *manual reinstall-to-update* (download new
  installer, run it; data preserved) and the in-app check disabled-hidden
  until S6 lands. Do not ship a check that points at a placeholder host.
- **Offline update:** running a newer installer from USB works fully —
  it is the same stage-and-swap; this is also the downgrade/rollback path.


---

## 2. Offline-first defaults — F-1…F-10 mapping

Sources: `/home/joe/Projects/airunner/projects/uwuchat/EGRESS_INVENTORY.md:698-720`
(§9 table) + §0 control planes (`:27-68`), each row body cited there.
Engine consent store = INI `$AIRUNNER_BASE_PATH/config/settings.ini`,
section/key split on `/`
(`/home/joe/Projects/airunner/server/src/airunner_engine/config/local_settings_store.py`
`_settings_path()`), keys `privacy/allow_*`
(`server/src/airunner_engine/downloads/policy.py:12-41`, all default `True`).
Services has the model to copy: `is_service_allowed()` returns `False` for
everything while offline (`airunnerdesktop/services/.../downloads/policy.py:48-61`),
offline unless `AIRUNNER_OFFLINE_MODE=0`
(`airunner_common/settings.py:66` vendored).

**Master design rule (S3):** the Local Node ships a *node env file owned by
the installer* (not user-edited `.env`) + a seeded `settings.ini`, and the
engine gains the services-style global gate `AIRUNNER_OFFLINE_MODE=1` as
its shipped default. Today the engine has **no global offline switch**
(EGRESS §0: "`url_safety.py` has SSRF validation only") — adding it with
services semantics (deny overrides per-service allows) is required; until
it lands, every row below must be switched individually. Rows marked
**NO SWITCH** cannot be fixed by config and block the §6 test until coded.

| Flag | What leaves by default (EGRESS) | Local Node shipped default — exact env/config | Gap? |
|---|---|---|---|
| **F-1** A7 catalog beacon | `GET openrouter.ai/api/v1/models` every boot (`api/server.py:238`→`llm/openrouter_catalog.py:35-47`) + on-demand pricing fetches (`llm/pricing.py:84-96`, `_pricing_fetch.py:84-105`) | `AIRUNNER_SKIP_CATALOG_SYNC=1` (stops startup task, `server.py:159-169`) **and** `privacy/allow_openrouter=false` | **PARTIAL / NO SWITCH for pricing path** — on-demand fetches "have no opt-out and ignore `privacy/allow_openrouter`" (EGRESS A7). S3 must gate pricing/catalog behind the master offline check + serve costs as "unknown (offline)" |
| **F-2** A6 embeddings | Document/email/query text → OpenRouter `POST /v1/embeddings`, incl. background indexing (`projects/uwuchat/server/embedding_provider.py:32,334-349`; default `openrouter`) | `AIRUNNER_EMBEDDING_PROVIDER=local` → `LocalE5EmbeddingProvider` (in-process e5-large, 1024-dim, "local files only" `:289-325`). Installer must bundle/stage e5 weights or disable KB/email indexing with a visible "needs local embedding model" state — never fall back to cloud | Switch [EXISTS]; weights staging [GAP S4] (HF fetch would violate F-4 offline; ship in bundle or first-run local-file pick) |
| **F-3** A1 cloud pipeline | Full prompts → OpenRouter; static default `MODEL_PROVIDER=OPENROUTER` (`conf/model_settings.py:17` via `ai_pipeline.py:71`); newspaper summarizer posts directly (`newspaper/summarizer.py:22`) | `AIRUNNER_LLM_PROVIDER=ollama`, `AIRUNNER_OLLAMA_BASE_URL=http://127.0.0.1:<sidecar-port>`, `UWUCHAT_CHAT_DAEMON_URL=http://127.0.0.1:<sidecar-port>`, `UWUCHAT_CHAT_DAEMON_MODEL=<loaded-gguf>`, **unset** `UWUCHAT_CHAT_PROVIDER` (i.e. not `openrouter`, `dialogue_routing.py:54-66,131-134`), `privacy/allow_openrouter=false`, `privacy/allow_openai=false`, `privacy/allow_deepinfra=false`, `privacy/allow_muse=false`, **no `OPENROUTER_API_KEY`/`LLM_API_KEY` in node env** | Dialogue hook [EXISTS] but covers DIALOGUE only (EGRESS A1); **all** pipeline stages + summarizer must route via the one router (LOCAL_ARCH `:82`) [GAP S3]. Note shipped `UWUCHAT_CHAT_DAEMON_URL` default is a LAN container name (`http://lan-daemon-daemon-1:11434`) — installer must always overwrite with loopback |
| **F-4** A10/B5 `from_pretrained` | 113 loader sites resolve repo-ids + ETag/HEAD to huggingface.co; bypass consent **and** services offline (EGRESS A10/B5) | Node env: `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `HF_HUB_ETAG_TIMEOUT` irrelevant once offline; `privacy/allow_huggingface=false`; loaders given local paths only | Env [EXISTS as library contract] but "nothing in-repo sets them" — installer/supervisor must export them for *every* child process [GAP S3: assert in §6 DNS ledger; ideally also `local_files_only=True` at loaders] |
| **F-5** A27 weather | Lat/lon → Open-Meteo per turn when chatbot `use_weather_prompt` + profile lat/lon (`per_turn_context.py:230-253`; engine default allow `policy.py:37`) | `privacy/allow_openmeteo=false` in seeded `settings.ini` + `AIRUNNER_LLM_USE_WEATHER_PROMPT=False` (already UwUChat project default `projects/uwuchat/server/conf/settings.py:25`) + no profile location seeded | [EXISTS] (services already defaults this `False`, B9 — engine must match) |
| **F-6** A29 GeoIP | User IP → `http://ip-api.com/json/{ip}` (plain HTTP sans key) on every public-IP register/login; fail-closed (`extensions/auth/server/geoip_lookup.py:59-67`, `geoblock.py:262-287`) | Local node serves loopback only ⇒ `resolve_country` short-circuits for private/loopback IPs (EGRESS A29) — so default install **does not fire**. Still ship: do not enable auth-extension geoblock for local mode | **NO SWITCH** — "No env disables the lookup itself" (EGRESS A29/§9). S3 must add e.g. local-mode bypass/`AIRUNNER_GEOIP_ENABLED=0` (name TBD in code, do not document as existing) and fail §6 if a public-IP login path is ever exposed. Any future LAN/public bind (§5) is blocked on this fix |
| **F-7** A14/A18 Discord gateway | Persistent Discord WS at boot per DB row; message text → persona → its LLM (`discord_gateway/client.py:72-80`, `lifecycle.py:81-105`) | Fresh install: zero `DiscordGatewayServer` rows ⇒ nothing connects. Installer seeds none; Discord is a per-user opt-in worker added in Settings (`LOCAL_ARCHITECTURE.md:76-77`) | **NO ENV KILL-SWITCH** ("DB rows only", EGRESS §9). S3 adds a master local-mode gate so lifecycle does not even start gateways while offline. Until then §6 asserts: fresh DB ⇒ zero rows ⇒ zero connects |
| **F-8** A23 email Beat | JMAP poll every 4h per `connected` account (`server/tasks/periodic_tasks.py:23-24,39-51`) | Fresh install: no connected mail account; email ingestion opt-in local-only (`LOCAL_ARCHITECTURE.md:64`). Local node: Beat/sync scheduler **not started** by default (S1 task runner registers no periodic email job until user connects an account) | Per-account disconnect [EXISTS]; scheduler-off-by-default [GAP S1/S3]. `EMAIL_SYNC_HOUR/MINUTE` only reschedule (EGRESS A23) — not an off switch, do not present as one |
| **F-9** D2/D3 Identity auto-Accept | Remote Follow ⇒ actor fetch + signed Accept egress, no user click (`capsize-identity federation_helpers.py:20-30,55-84`; `routes_inbox.py:108-110`) | Local Node **does not run capsize-identity or any federation inbox**. Capsize Identity is an optional external OIDC issuer only (`LOCAL_ARCHITECTURE.md:30-32,45`); ActivityPub is Phase 2 (`:77-78`). Shipped node: no `CAPSIZE_*` federation config, no inbox route exposed | **[GAP in identity, out of node scope]** — "no federation on/off setting exists" (EGRESS D3). If identity is ever bundled (§5 self-host may), S3-equivalent there must add a federation-off default. Node v1 avoids the surface entirely; document that, don't claim a switch |
| **F-10** §0 consent defaults | Engine `policy.py` allow-all; consent screen shown *after* services pre-allowed (`privacy/consent_shown` `policy.py:49-51`) | Installer seeds `settings.ini` **before first boot**: `[privacy] allow_huggingface=false, allow_civitai=false, allow_duckduckgo=false, allow_openmeteo=false, allow_openrouter=false, allow_openai=false, allow_deepinfra=false, allow_muse=false` (INI form of `privacy/allow_*` keys), `consent_shown=false` until first-run privacy screen (§1.3 step 4) writes user choices. Plus master `AIRUNNER_OFFLINE_MODE=1` | Seeding [GAP S3 — trivial]; changing `_SERVICE_DEFAULTS` to deny in engine is the durable fix but affects hosted shape — do it behind local-mode, keep hosted behaviour explicit |

Additional shipped-off settings (not F-rows but required for "no phone-home"):

- `SENTRY_DSN` unset server-side (opt-in only, `api/server_sentry.py:53-55`)
  and client built **without** `VITE_SENTRY_DSN` (`projects/uwuchat/client/main.tsx:10-16`;
  browser init has no PII scrubber — EGRESS T2 — so a shipped DSN would be a defect).
- Push: no `VAPID_PRIVATE_KEY/VAPID_PUBLIC_KEY` (disabled unless both set,
  `notifications/push_service.py:22-30`, EGRESS A37).
- No `STRIPE_API_KEY`, no Google/Steam/Spotify/Twitch/itch client secrets
  in node env (all inert when unset: A15/A31/A32). Product has no billing
  (`LOCAL_ARCHITECTURE.md:11-12`) — billing UI hidden in local mode.
- Web tools default off: DuckDuckGo/arXiv/scrape have **no engine policy
  gate** (A24-A26 "disable by disabling the web-search tool category") —
  shipped tool config disables web-search/scrape categories until user
  opt-in *and* offline mode off. FastSearch base URL empty
  (`tools/web_tools.py:61-64` empty = no-op) unless user configures a
  local instance. Kiwix/Nominatim likewise tool/route-gated by offline (A28/A30).
- Avatar `<img>` remote-URL leak (A36 `client/utils/avatar.ts:13-18`):
  local mode should proxy/block remote avatars or warn — [GAP S3, minor];
  §6 browser phase must not fetch third-party hosts with default seed data
  (seed uses no remote avatar URLs).
- `CAPSIZE_KNOWLEDGE_ENABLE_MEMORY_SYNC` unset (already double-opt-in, A21).
- capsize-social, if ever co-located: defaults already closed
  (`SOCIAL_FEDERATION_PUBLICATION_ENABLED=false`, empty relay allowlist,
  `capsize_social/config.py:47-57`) — keep; do not seed relay/queue URLs.

**Turning the internet on** is one Settings action with per-service
toggles behind it: set `AIRUNNER_OFFLINE_MODE=0` (services semantics)
*and* flip only the chosen `privacy/allow_*`. The UI copy for cloud chat
must state the provider sees the conversation (`LOCAL_ARCHITECTURE.md:60-61`).
There is no "online = allow everything" state.

---

## 3. Data locations, backup, export

Per-user, outside `versions/` (services install/upgrade/uninstall contract,
`MANUAL_INSTALL.md:63-72`, `UNINSTALL.md` — reuse verbatim):

| OS | App (`versions/<ver>` + `current`) | Data root (default, changeable at first run) |
|---|---|---|
| Linux | `~/.local/share/uwuchat/versions/…` (AppImage: bundle is the file itself; versions dir still used for staged updates) | `~/.local/share/uwuchat/data/` (respect `$XDG_DATA_HOME`). Note: legacy AIRunner data is `~/.local/share/airunner` (`desktop_companion/README.md:48`) — offer *import*, do not silently share the dir |
| Windows | `%LOCALAPPDATA%\UwUchat\` (existing Inno default `uwuchat.iss:26`) | `%LOCALAPPDATA%\UwUchat\data\` — fix the current companion split where data home is `%LOCALAPPDATA%\airunner` (`uwuchat.iss:62` `DataDirName='airunner'`); uninstall prompt text must name the new path |
| macOS | `/Applications/UwUChat.app` (or `~/Applications`) | `~/Library/Application Support/UwUChat/data/` |

Data-root layout (node env: `AIRUNNER_BASE_PATH=<data>`,
`AIRUNNER_USER_DATA_PATH=<data>`, `HF_HOME=<data>/huggingface` — compose
already uses this triple `docker-compose.yml:126-134`):

```
data/
  node.json                 # port, version, data-schema version (non-secret)
  config/settings.ini       # privacy/allow_* seeded per §2 (local_settings_store)
  db/                       # embedded Postgres cluster (or airunner.db if S0 picks SQLite)
  models/gguf/              # user GGUF files (never in bundle, never deleted by uninstall)
  models/embeddings/        # local e5 weights if staged (F-2)
  huggingface/              # HF cache (only populated by explicit online downloads)
  uwuchat-companion/        # uwuchat-token, capsize-session.json (0600, existing)
  uwuchat-portable-sync/    # instance-ed25519.key (0600), trusted-peers.json (existing, PORTABLE_BUNDLES.md)
  logs/                     # node/sidecar/supervisor logs, rotated, never uploaded
  backups/                  # pre-migration DB snapshots (upgrade.sh contract)
  exports/                  # user-initiated exports (below)
```

Secrets: API keys in OS keyring (§4.2), **not** in `settings.ini`, node env
file, or DB plaintext. Node env file (installer-owned, in `data/config/`,
0600) holds only non-secret wiring + generated `AIRUNNER_JWT_SECRET`
(auto-generated, never prompted — reuse `docker.sh:179-187,264-267`
`gen_jwt_secret` behaviour, minus the OpenRouter prompt).

**Backup story (must be explainable in one sentence in-app):**
"Copy the data folder while UwUChat is stopped." Concretely:
- Settings → *Back up…* stops writes, snapshots DB (`pg_dump`/file copy of
  `db/` while Postgres stopped), then writes
  `exports/uwuchat-backup-<date>.zip` = {DB dump, `config/settings.ini`,
  `node.json`, portable-sync public key} **excluding** keyring secrets,
  session tokens, model weights (listed by filename+sha256 in a manifest
  inside the zip so restore can say what's missing). [GAP S7 — no such
  backup endpoint/command exists today; `cp -a data/` per
  `UNINSTALL.md:§3` is the current manual equivalent and the v1 fallback
  instruction.]
- Pre-upgrade snapshot to `backups/` is automatic (upgrade contract §1.5)
  and kept for the previous version; rollback never downgrades DB —
  if a migration is irreversible the UI must say so before updating.

**Export story [EXISTS]:** character/conversation portable bundles —
`GET /api/v1/uwuchat/portable/characters/{id}/bundle`,
`POST …/portable/import`, signed variant `…/signed-bundle` +
`…/import-signed` with Ed25519 instance key + `trusted-peers.json`
(`PORTABLE_BUNDLES.md`). Bundles explicitly exclude credentials/tokens/
provider settings and contain decrypted data ("keep private, trusted
channel only"). In-app: Settings → *Export a character…* writes the JSON
to `exports/` (or user-chosen path). "Everything exports"
(`LOCAL_ARCHITECTURE.md:74`) also needs a full-account export
(all characters + settings) — [GAP S7, small loop over existing API].
Restore = fresh install → first-run *Restore from backup…* / *Import
character…*, both fully offline operations.

**Uninstall:** app removed, data preserved by default; delete-data only
via explicit `--delete-data --yes`-equivalent confirmation, allowlist
only, `models/` + `backups/` + `exports/` never auto-deleted
(`UNINSTALL.md` services contract). Windows Inno uninstall prompt
already implements keep-by-default (`uwuchat.iss:69-84`) — retarget path.


---

## 4. Local GGUF and BYOK

### 4.1 Local GGUF (default route)

- **Runtime:** bundled `llama-server` sidecar [EXISTS binary + staging +
  resolution, §0.3]. Supervisor launches it on a loopback ephemeral port
  with the selected GGUF; node talks Ollama-compatible HTTP to it.
  Wiring (all [EXISTS] env): `AIRUNNER_LLAMA_SERVER_BIN` override else
  `$AIRUNNER_BUNDLE_ROOT/bin/llama-server`
  (`runtimes/bundled_runtime_paths.py:14-58`,
  `runtimes/llama_cpp_runtime_settings.py:261-262`);
  `UWUCHAT_CHAT_DAEMON_URL=http://127.0.0.1:<port>` +
  `UWUCHAT_CHAT_DAEMON_MODEL=<name>` (`dialogue_routing.py:54-59` — the
  daemon "ignores the requested model name and serves whatever GGUF is
  loaded, so the model string is cosmetic" `:47-48`), or equivalently
  `AIRUNNER_LLM_PROVIDER=ollama` + `AIRUNNER_OLLAMA_BASE_URL` (engine
  `create_ollama_model` default `http://localhost:11434`,
  `cloud/llm/model_builders.py:312-331`). Pick **one** in node env (the
  `UWUCHAT_CHAT_DAEMON_*` pair — it's UwUChat's own hook) and have S3 make
  every pipeline stage honour it; two competing routings is how F-3 leaks.
- External local servers also work unchanged: user-run Ollama/LM Studio/
  llama.cpp on loopback/LAN — Settings "Model server URL" writes the same
  two env values + restart. LAN URL ⇒ UI warns "prompts go to that
  computer" (EGRESS A5: operator-chosen host).
- **Getting a model, offline-honest:** (a) *Choose a .gguf file…* — copies
  (or references, user picks) into `data/models/gguf/`, sha256 recorded,
  works with no network; USB-friendly. (b) *Download a recommended model*
  — explicit online action, only with offline-mode off +
  `privacy/allow_huggingface=true`, via engine download service dispatch
  (`downloads/service.py:19-25` gate, HF worker A9); progress + cancel;
  after download, `HF_HUB_OFFLINE=1` runtime means loads never re-check
  the hub (F-4). **Weights are never bundled in the installer**
  (services-bundle-spec `:16-18,371-381` — also keeps installer small and
  licensing per-model the user's problem).
- **Hardware honesty:** first-run detects RAM/VRAM (best-effort) and
  recommends a quant size class in plain words; if no suitable local
  model, chat shows "No model yet" with the two buttons above — **never**
  silently routes to cloud (`LOCAL_ARCHITECTURE.md:61`). GPU layers/
  context are advanced settings with safe defaults; CPU-only must work.
- Embeddings follow the same rule (F-2): local e5 staged as files, or
  KB/email features show "off until a local embedding model is added."
- Model swap = supervisor restarts sidecar only (node/UI stay up);
  in-flight generation is cancelled with a visible notice.

### 4.2 BYOK (OpenRouter first; other cloud builders exist)

- Providers with engine builders + policy gates today [EXISTS]:
  OpenRouter `https://openrouter.ai/api/v1` (`model_builders.py:150-188`),
  DeepInfra (`:191-213`), OpenAI (`:333-352`), Meta Muse (`:354-381`),
  each enforced by `_raise_if_remote_disabled` → `privacy/allow_*`.
  v1 UI exposes **OpenRouter only** (it's UwUChat's documented cloud,
  `ai_pipeline.py:19` + `LOCAL_ARCHITECTURE.md:83`); others stay
  config-only until a card says otherwise. Capsize never supplies or
  pays for keys (`LOCAL_ARCHITECTURE.md:16`).
- **Storage: OS keyring** — requirement is explicit
  (`LOCAL_ARCHITECTURE.md:83-84` "stored in the OS keyring on the node").
  Companion bundle already ships `keyring` backends (Secret Service /
  Credential Manager, `packaging/README.md:73-76`; macOS Keychain via
  same lib). **[GAP S4]** The *engine server* has no keyring code today —
  builders take `api_key` resolved from env/settings (e.g.
  `OPENROUTER_API_KEY` in `embedding_provider.py:69-76`,
  `newspaper/summarizer.py:43-45`); S4 adds a keyring-backed secret
  resolver on the node (service name `uwuchat-node`, keys
  `openrouter_api_key` etc.), env as compose-only fallback (§5). Keys
  never go to Capsize Identity (`LOCAL_ARCHITECTURE.md:40-41`), never
  into `settings.ini` plaintext, never into backups/exports (§3).
- **Enabling cloud is three deliberate acts**, all in Settings → Model:
  paste key (validated only on *Test connection* click — that click is
  the network consent) → toggle "Allow OpenRouter" (writes
  `privacy/allow_openrouter=true`, requires master offline off) → pick
  cloud model per the one-router rule. Per-conversation OpenRouter
  override already wins over local default by design
  (`dialogue_routing.py:101-119`) — UI must badge such chats "Cloud".
  Removing the key deletes the keyring entry and flips allow back off.
- **Catalog/pricing while BYOK:** model list fetch (A7) happens only when
  the user opens the cloud model picker with cloud allowed — never at
  boot (F-1). Costs display "billed to your OpenRouter account".
  PII masking stays on for cloud egress (`AIRUNNER_PII_MASKING_ENABLED=True`
  project default `conf/settings.py:70`; note EGRESS A1: masking is a
  transform, not a block — UI copy must not oversell it).
- Embeddings stay local even when chat is BYOK (F-2 default does not
  follow the chat toggle; separate explicit toggle if ever offered).

---

## 5. Self-host compose variant

Audience: technical users / LAN homeserver / staging. This is today's
stack productised, **not** the non-technical path.

**Ship:** a new `docker-compose.local-node.yml` in
`/home/joe/Projects/airunner/` derived from `docker-compose.yml` with:

1. **Pinned images, no source bind-mounts, no build by default.**
   `server/celery*` use a published `uwuchat-server:<ver>` image
   (`AIRUNNER_IMAGE` var already exists `docker-compose.yml:85`);
   `client` replaced by a static image serving built `dist` (or the S2
   server-statics build) behind the existing Caddy shape
   (`projects/uwuchat/deploy/Caddyfile`, `capsize-service.compose.yml:55-73`
   Caddy on `127.0.0.1:18080`). `--profile client` Vite dev stays dev-only.
2. **Loopback by default:** keep `${AIRUNNER_BIND_ADDRESS:-127.0.0.1}:8080`,
   `${POSTGRES_BIND_ADDRESS:-127.0.0.1}:5432` (`:71-74,157-159`). LAN use =
   operator sets bind + puts Caddy/TLS in front + reads the F-6 warning
   (public-IP logins trigger GeoIP until fixed; private LAN IPs short-
   circuit per A29). Document, don't hide.
3. **Offline-first env template** `projects/uwuchat/.env.local-node.example`
   (committed, secret-free) carrying exactly the §2 values:
   `AIRUNNER_SKIP_CATALOG_SYNC=1`, `AIRUNNER_EMBEDDING_PROVIDER=local`,
   `AIRUNNER_LLM_PROVIDER=ollama`, `UWUCHAT_CHAT_DAEMON_URL=http://host.docker.internal:11434`
   (or an added `llama` profile service running the sidecar image),
   `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`,
   `AIRUNNER_ALLOW_DEV_SEED=0`, `AIRUNNER_DB_TENANCY=single`,
   generated `AIRUNNER_JWT_SECRET` + `POSTGRES_PASSWORD` (operator-set,
   no `airunner/airunner` defaults in the example), no `OPENROUTER_API_KEY`,
   no `SENTRY_DSN`/VAPID/Stripe/OAuth secrets. A companion
   `settings.ini` seed (all `privacy/allow_*=false`) mounted to
   `/data/config/settings.ini` on first boot only.
4. **First boot without `docker.sh` prompts:** `docker compose up -d`
   must not prompt for a cloud key. That means **not** using
   `scripts/docker.sh` (its `ensure_project_env full` prompts `:239-262`)
   for this variant — ship a thin `scripts/local-node.sh up|down|logs|backup`
   or just document raw compose. Operator creates the first account in
   the UI (local account mode); `docker.sh auth create-user` path
   (`:399-404` `compose exec server python -m extensions.auth.server.manage`)
   documented as break-glass.
5. **Optional Capsize services stay optional:** `capsize-persona` /
   `capsize-social` behind `--profile social` (off by default — Persona's
   default generation points at OpenRouter `docker-compose.yml:187-191`,
   A18 second hop); `capsize-identity` + Caddy front door behind
   `--profile identity` reusing `deploy/capsize-service.compose.yml`
   wholesale. Discord/email workers remain per-user opt-ins (F-7/F-8).
6. **Ops:** named volumes as today (`airunner_pgdata`, `airunner_data`)
   + documented backup (`pg_dump` via `compose exec db`, copy
   `airunner_data`); upgrade = bump image tag, `pull`, `up -d`
   (migrations on boot; snapshot first per runbook); health via existing
   `/health` checks. GPU via existing `docker-compose.gpu.yml` layer.

Acceptance for §5 = §6 test run against the compose variant with
`internal: true` network (plus a second run with egress open only to a
mock OpenRouter when BYOK toggled). The variant must fail loudly (not
fall back to cloud) when the local model daemon is absent.

---

## 6. Acceptance test — fresh install, network denied

Goal (from EGRESS §11, reuse its harness design `EGRESS_INVENTORY.md:748-843`):
prove a *shipped-default* install does useful local chat with **zero**
non-loopback connections, and fails closed everywhere else. Run per OS
artifact + once for the compose variant. This test is the A1 definition
of done; F-rows with NO SWITCH above make it **fail today** — that is
the point. Land failing cases as xfail citing the F-id + slice (EGRESS
§11.4), never as skips.

### 6.1 Setup

1. Clean VM/user account per OS. No pre-existing `~/.local/share/airunner`
   / uwuchat data, no HF cache, no keyring entries, no Docker (installer
   variants).
2. Network denied **before** install: Linux network namespace
   (`unshare -rn`, loopback up) or compose `internal: true` network;
   Windows/macOS: host firewall deny-all-outbound for the app + router-
   level disconnect where namespace unavailable. Only route out (for
   observation) is the EGRESS §11.1 jail where available: sinkhole DNS
   logging every qname, TLS sink on 443/465/587, eBPF/tcpdump `connect`
   backstop. Where the full jail isn't available (Win/mac v1), firewall
   deny log + OS connection monitor is the evidence — say which was used.
3. Installer + a small test GGUF + e5 weights (if S4 stages separately)
   delivered via local media (copied into VM before network denial).
   Record installer sha256 vs `SHA256SUMS`.

### 6.2 Steps and pass criteria

| # | Step | PASS iff |
|---|---|---|
| 1 | Install (AppImage run / Setup.exe / DMG / compose `up`) with network denied | Install completes; no download attempted; app appears in OS launcher |
| 2 | Cold boot, 60 s idle (EGRESS phase a) | **Zero** non-loopback connects **and zero non-loopback DNS qnames**. (Kills F-1 beacon, F-4 ETag, F-7 gateway, update checks, Sentry.) Any qname = FAIL with qname in report |
| 3 | First-run flow §1.3: local account + recovery key, privacy screen defaults, skip cloud, choose local `.gguf` from local file | Completes offline; `settings.ini` shows all `privacy/allow_*=false` pre-consent then user's (unchanged) choices; no `OPENROUTER_API_KEY` anywhere in data dir (grep); browser opens loopback URL; `/health` 200 |
| 4 | Chat: send canary `EGRESS_CANARY_<uuid>`, get a reply from local GGUF; second turn (history/encryption round-trip); restart node, log in, history decrypts | Replies generated; canary appears in **no** outbound payload/DNS (sink/firewall log empty); sidecar logs show local generation; no cloud fallback error path taken |
| 5 | KB: upload a text doc containing a second canary; wait for indexing; ask about it (if RAG in v1 scope) | Embedding done locally (`AIRUNNER_EMBEDDING_PROVIDER=local`) or feature shows explicit offline-unavailable — canary never leaves (F-2) |
| 6 | Idle background, 10 min with scheduler running (compress Beat where configurable); profile has lat/lon set + a chatbot with weather flag on; trigger a turn | Still zero egress (F-5 weather blocked, F-8 no JMAP — no mail account; F-1 pricing path: open token-usage UI ⇒ no fetch, costs "unknown") |
| 7 | Negative cloud probes: open Model settings (cloud picker), web-search tool in chat, "Check for updates", Connect Discord/Email entries | Each shows an explicit "off / needs internet + your OK" state and makes **zero** connection attempts until its own opt-in toggle+action. Toggling offline-mode off *without* per-service allow still ⇒ zero |
| 8 | Export + backup: export character bundle; create backup; uninstall (keep data); reinstall same version; import/restore | Bundle imports on the fresh install; history intact; reinstall reuses data dir untouched except migrations; models not re-downloaded |
| 9 | Update offline: run next-version installer from local media | Stage-and-swap succeeds, `current` flips, pre-migration snapshot exists in `backups/`, chat works; rollback (previous installer / upgrade-state) restores prior version serving same data where migration permits |
| 10 | BYOK negative→positive (network still denied): paste fake key, Test connection | Fails with clear offline error, key stored in keyring only (assert absent from `settings.ini`/env/DB/logs via grep), allow-flag remains off until explicit toggle. (Positive BYOK chat is tested separately **with** network against mock/real OpenRouter — not part of this denied-network run) |

Global criteria: sink/firewall/DNS ledger ⊆ loopback only; every allowlist
exception cites an EGRESS row id; test report (per EGRESS §11.4) committed
as release evidence. Performance floor: cold start→health ≤40 s and
first token from test GGUF on the reference VM recorded (number set by
S0 spike on real hardware, not guessed here).


---

## 7. Build order — card-sized slices

Order is dependency-first; each slice is independently reviewable and
leaves the tree working. Repos: **AR**=`/home/joe/Projects/airunner`,
**ARD**=`/home/joe/Projects/airunnerdesktop`. Estimates are card sizes,
not dates.

| Slice | What | Repo + files | Done when |
|---|---|---|---|
| **S0 Spike: node substrate** (decision gate) | Prove embedded user-space Postgres+pgvector per OS OR cost the SQLite port; prove single-process task runner can replace Celery+Redis for single-tenant; measure cold start. Output = decision note amending §1.1 | AR: `server/src/airunner_engine/database/session.py`, `…/database/setup_database.py`, `server/src/airunner_engine/tasks/` (read/spike branch); ARD services SQLite experience as reference `services/src/airunner_services/database/` | Written decision + throwaway proof booting engine with `AIRUNNER_DB_TENANCY=single`, loopback, no Redis. **Blocks S1. If both paths fail, return to owner — do not default to Docker-for-users** |
| **S1 Single-tenant node runtime** | Supervisor + child lifecycle; embedded DB init/migrate/snapshot; in-process job runner (no periodic email/headlesscode jobs by default); loopback-only bind; `node.json` port record; logs | AR new: `projects/uwuchat/local_node/` (supervisor, spec-named files per S0); AR: `projects/uwuchat/lifecycle.py`, `projects/uwuchat/server/tasks/periodic_tasks.py` (gate periodic registration), `docker-compose.yml` untouched | `uwuchat-node` boots from a clean data dir, `/health` 200, register/login/chat against external llama-server; compose stack still green |
| **S2 Built UI same-origin** | Production `vite build` of `projects/uwuchat/client`, server serves statics at `/` + SPA fallback, built **without** `VITE_SENTRY_DSN`; remove Vite-dev assumption (ports/proxy) for shipped mode | AR: `projects/uwuchat/client/vite.config.ts`, `client/package.json` build script, `server/src/airunner_engine/api/server.py` (+ routes) static mount, `projects/uwuchat/client/main.tsx` (DSN guard) | `http://127.0.0.1:8080/` serves full UI with no Node process; §6 step 3 browser phase fetches loopback only |
| **S3 Offline master gate + F-fixes** | Engine `AIRUNNER_OFFLINE_MODE` (services semantics) wired into `is_service_allowed`, `safe_fetch_*`, catalog/pricing fetches (F-1), all pipeline stages + summarizer via one router (F-3), HF offline env + loader `local_files_only` (F-4), GeoIP local-mode off switch (F-6), Discord lifecycle gate (F-7), seeded deny `settings.ini` + first-run consent order (F-10), tool-category defaults off (A24-A26), remote-avatar handling (A36). Add EGRESS §11.2 static pre-gates + `egress_allowlist.yaml` | AR: `server/src/airunner_engine/downloads/policy.py`, `…/url_safety.py`, `…/llm/openrouter_catalog.py`, `…/llm/pricing.py`, `…/api/routes/token_usage_routes/_pricing_fetch.py`, `projects/uwuchat/server/{ai_pipeline.py,dialogue_routing.py,newspaper/summarizer.py}`, `extensions/auth/server/{geoip_lookup.py,geoblock.py}`, `projects/uwuchat/lifecycle.py` + `server/discord_gateway/lifecycle.py`; reference ARD: `services/src/airunner_services/{downloads/policy.py,url_safety.py}` | EGRESS jail test green for engine default-config (xfails only where this card explicitly defers, each citing F-id); hosted compose behaviour unchanged when offline flag unset |
| **S4 Models + secrets** | Sidecar launch (llama-server) from supervisor; GGUF file-pick + library in `data/models/gguf/`; local e5 staging + `AIRUNNER_EMBEDDING_PROVIDER=local` default; keyring secret resolver for BYOK (engine), Settings UI for both; HF download flow behind double opt-in | AR: `projects/uwuchat/local_node/` (sidecar mgmt — port path logic from ARD `services/.../runtimes/bundled_runtime_paths.py`, `runtimes/sidecar_launcher.py`), `server/src/airunner_engine/cloud/llm/model_builders.py` (key resolution), `projects/uwuchat/server/embedding_provider.py`; AR client Settings (model section); companion keyring already ships (ARD/AR `desktop_companion/packaging`) | §6 steps 3-5, 10 pass; `grep -r OPENROUTER <data>` finds no key material |
| **S5 Bundle + installers** | Node onedir spec (clone shape of ARD `packaging/linux/services-bundle-spec.toml`: exclusions, manifest, `bin/` sidecars via `stage-sidecars.sh` pattern); extend companion AppImage/.deb/Inno to carry node payload; new macOS .app/DMG; extend `verify_bundle.py` to boot node `--net-off` | AR: `projects/uwuchat/desktop_companion/packaging/{build_onedir.py,uwuchat.spec,verify_bundle.py,linux/{build_appimage.py,build_deb.py,AppRun},windows/{uwuchat.iss,build_setup.py}}`, new `packaging/macos/`; ARD reference: `packaging/linux/{services-bundle-spec.toml,install.sh,upgrade.sh,uninstall.sh,stage-sidecars.sh}` (port scripts, keep upstream copies) | All four artifacts install per-user on clean VMs; `VERIFY PASS` incl. node boot; §6 steps 1-3 per OS |
| **S6 Updates + release pipeline** | Production `UpdateTransport` (signed manifest host), channel logic, in-app check (default off); release CI: tests + adversarial review + license/dep scans + SBOM + signing + staging smoke + canary (LOCAL_ARCH `:89-92`) | ARD pattern: `services/src/airunner_services/downloads/update_check.py` + `update_manifest.py`; AR: `projects/uwuchat/local_node/` update glue + `.github/workflows/` release workflow (repo CI home TBD by S6) | Signed update from staging host installs/rolls back on a test node; offline reinstall-to-update works before this slice (S5) so S6 is not a launch blocker |
| **S7 Backup/export UI** | One-click backup zip + restore at first run; full-account export loop over portable API; uninstall keep-data parity per OS | AR: `projects/uwuchat/server/portable/{exporter.py,importer.py}`, `projects/uwuchat/server/portable_routes.py`, client Settings; installers from S5 for uninstall text | §6 step 8 passes; backup contains no secrets (asserted by test) |
| **S8 Self-host compose variant** | `docker-compose.local-node.yml` + `.env.local-node.example` + runbook; profiles for social/identity; no-prompt boot | AR: `docker-compose.local-node.yml` (new), `projects/uwuchat/.env.local-node.example` (new), `projects/uwuchat/deploy/{Caddyfile,capsize-service.compose.yml}` (reuse), docs page under `projects/uwuchat/` | §5 criteria + §6 run with `internal: true` passes |
| **S9 Egress CI gate (standing)** | Jail test (EGRESS §11.1) nightly + static pre-gates per-PR; `egress_allowlist.yaml` review rule | AR (+ ARD/social/identity later): test harness per EGRESS §11.3 seeding | New egress = red build with diff; §6 is the release-gate superset of this test |

Launch-critical path: **S0 → S1 → S3 → S2 → S4 → S5** (§6 passing on
Linux+Windows) → macOS in S5-second-half → S7/S8 → S6/S9 hardening.
S3 can start before S0 finishes (engine gates help every shape).

---

## 8. Needs the human [HUMAN]

Nothing below can be agent-completed; each blocks only its named item.

1. **Windows code-signing certificate** (Authenticode, ideally EV for
   SmartScreen reputation). Flagged in-tree: `uwuchat.iss:12-13`
   "Unsigned build: code signing needs an owner decision." Until then
   Setup.exe = SmartScreen warning; website copy must say so honestly.
2. **Apple Developer Program + Developer ID cert + notarization**
   credentials (App Store Connect API key for CI notarization).
   No account ⇒ macOS ships unsigned (Gatekeeper right-click-open) or
   not at all. Owner picks.
3. **Release signing key custody** for update manifests + `SHA256SUMS`
   (S6) and bundle/content-safety policy signing (services precedent:
   signed policy "provisioned in trusted release CI", bundle-spec
   `:20-23`). Owner generates/holds key, decides CI secret storage.
4. **Distribution accounts/channels:** download host / update-manifest
   host (domain + TLS), itch.io page if used (companion has
   `packaging/itch/{itch-page.md,itch-settings.md}` drafts), GitHub
   Releases if used, apt repository signing key **only if** owner wants
   `apt install` (not assumed in §1.2; .deb direct-download needs none).
   Microsoft Store / Mac App Store are **not** in this design (sandbox
   rules vs sidecar processes) — owner decision if ever wanted.
5. **License confirmation:** Apache-2.0 decided 2026-11-29
   (owner; counsel check dropped the same day). Companion declares
   MIT (`desktop_companion/pyproject.toml:10`) — permissive-to-permissive,
   no conflict for bundling; record both in the SBOM.
6. **Model recommendation choice:** which GGUF(s) the first-run
   "download a recommended model" offers (license + size + content
   posture is a product/legal call). Design ships *none* as default
   until owner names one; file-pick path works regardless.
7. **Donations/site claims:** uwuchat.com copy, crypto donation
   addresses (`LOCAL_ARCHITECTURE.md:11-12,27-28`) — owner-supplied;
   "No public claim ships ahead of its evidence" (`:92`) ⇒ site must not
   claim offline/local until §6 evidence exists per OS.

---

## 9. Evidence index (bodies opened for this design)

- `/home/joe/Projects/airunner/projects/uwuchat/LOCAL_ARCHITECTURE.md` (full)
- `/home/joe/Projects/airunner/projects/uwuchat/EGRESS_INVENTORY.md` (full, incl. §0 control planes, §9 F-1…F-10, §11 test design, A37 addendum)
- `/home/joe/Projects/airunner/docker-compose.yml`, `/home/joe/Projects/airunner/scripts/docker.sh`, `/home/joe/Projects/airunner/projects/uwuchat/deploy/{capsize-service.compose.yml,Caddyfile}`
- Live runtime: `docker ps` + `docker exec airunner-server-1 … /health` + in-container env (§0.1)
- `/home/joe/Projects/airunner/projects/uwuchat/{config.py,server/conf/settings.py,server/ai_pipeline.py,server/dialogue_routing.py,server/embedding_provider.py,server/PORTABLE_BUNDLES.md}`
- `/home/joe/Projects/airunner/server/src/airunner_engine/{downloads/policy.py,config/local_settings_store.py,database/session.py}`
- `/home/joe/Projects/airunner/projects/uwuchat/desktop_companion/{README.md,pyproject.toml,packaging/README.md,packaging/linux/build_deb.py,packaging/linux/build_appimage.py (head),packaging/windows/uwuchat.iss}` + `dpkg-deb -f packaging/dist/uwuchat_0.1.0_amd64.deb`
- `/home/joe/Projects/airunnerdesktop/packaging/linux/{services-bundle-spec.toml,MANUAL_INSTALL.md,UNINSTALL.md,upgrade.sh (head),stage-sidecars.sh (head)}`, `services/src/airunner_services/{downloads/policy.py,downloads/update_check.py (head),runtimes/bundled_runtime_paths.py}`, sidecar binaries in `build/runtime-sidecars/linux/bin/`, `dpkg-deb -f /home/joe/Projects/airunner-services_6.1.3-1_all.deb`
- `/home/joe/Projects/airunner/projects/uwuchat/client/vite.config.ts`

Unresolved carried from EGRESS §10 (affect §2 completeness claims):
`capsize-bluesky`/`atproto` XRPC hosts, `capsize-fastmail` JMAP hosts,
FastSearch/persona second-hop providers, library-internal CDN endpoints.
Local Node defaults keep all of those surfaces off/unconfigured; turning
any on requires its own inventory row before release.

