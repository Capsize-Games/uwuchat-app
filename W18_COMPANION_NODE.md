# W18 — desktop companion fresh build + local-node integration

Repo: `/home/joe/Projects/airunner` at
`507fad833681a3eb9be7a2615d33a6fb7b07dfcd` (2026-11-01).
Scope: (1) rebuild the companion onedir bundle from current
source into `/tmp` only and verify it `--net-off`; (2) boot
the local node, register a user, and prove headlessly that
the companion reaches it. No production code was modified.
The working tree already carried modifications to
`local_node/packaging_build.py`, `packaging_layout.py`, and
`server/tests/test_local_node_packaging.py` (mtimes 05:42,
before the 05:43 build below); W18 did not touch them.
All artifacts live under `/tmp/w18`. No git writes.

## 1. Fresh bundle build (verbatim)

Read first: `desktop_companion/packaging/README.md` (build
§6-16, verify §32-46) and `packaging/build_onedir.py`
(isolated venv, pinned `requirements-build.txt`, frozen
audit file, PyInstaller `--noconfirm --clean`,
`PYTHONHASHSEED=0`, closure check at `build_onedir.py:117`).

```sh
python3 projects/uwuchat/desktop_companion/packaging/build_onedir.py \
  --venv-dir /tmp/w18/venv --dist-dir /tmp/w18/dist \
  --work-dir /tmp/w18/work
```

Verbatim tail (`/tmp/w18/build.log`):

```
21440 INFO: Build complete! The results are available in: /tmp/w18/dist
creating build venv: /tmp/w18/venv
+ /tmp/w18/venv/bin/python -m pip install -r .../packaging/requirements-build.txt
+ /tmp/w18/venv/bin/python -m pip install /home/joe/Projects/airunner/packages/uwuchat-api-client
+ /tmp/w18/venv/bin/python -m pip install /home/joe/Projects/airunner/projects/uwuchat/desktop_companion
wrote /tmp/w18/dist/requirements-frozen.txt
+ /tmp/w18/venv/bin/python -m PyInstaller .../packaging/uwuchat.spec --noconfirm --clean --distpath /tmp/w18/dist --workpath /tmp/w18/work
pruned optional plugin: libqgtk3.so
build: shared-library closure: PASS
bundle: /tmp/w18/dist/uwuchat (607.7 MB)
```

Result: `/tmp/w18/dist/uwuchat/uwuchat` (4.7 MB, Nov 1
05:44), 2,999 files, 589 MB on disk,
`requirements-frozen.txt` = 22 pins (PyInstaller 6.22.3,
PySide6 6.9.0, PyJWT 2.15.1, keyring 25.7.0,
websockets 17.2, plus the two local packages by file URL).
Build host: Python 3.13.5, glibc 2.41 (PyInstaller log
`Platform: Linux-...-with-glibc2.41`); see unresolved §6.

Stale trees, for contrast (observed, not rebuilt):

- Repo `packaging/dist-linux/uwuchat/` holds only
  `_internal/`; the executable is missing. Verbatim:
  `bundle layout is missing: .../dist-linux/uwuchat/uwuchat, .../uwuchat_companion/transcript/index.html, .../uwuchat_companion/uwuchat-ghost.png`
- `/opt/uwuchat/uwuchat` exists (Oct 6 14:43, root-owned).
  It was not re-verified in W18; the fresh proof is §2.

## 2. Verify (verbatim)

```sh
python3 projects/uwuchat/desktop_companion/packaging/verify_bundle.py \
  --bundle-dir /tmp/w18/dist/uwuchat --net-off
```

```
verify: bundle layout: PASS
verify: no server/model/MCP runtime in bundle or pins: PASS
usage: uwuchat [-h] [--origin ORIGIN] [--self-test] [--api-origin API_ORIGIN]
               [--oidc-issuer OIDC_ISSUER] [--toggle | --background | --quit]
...
verify: frozen --help: PASS
selftest: transcript document loaded: PASS
selftest: fixture marker rendered: PASS
selftest: remote navigation blocked: PASS
SELFTEST PASS
verify: headless self-test: PASS
VERIFY PASS
```

Exit 0. No `network isolation unavailable` line was
printed, so the self-test ran under `unshare -rn` per
`verify_bundle.py:118-139` (the fallback prints that line).

## 3. How the companion is pointed at a server

Every claim below is from source read in full for W18.

| Question | Answer (file:line) |
|---|---|
| Required flag | `--origin` is mandatory; missing prints `Missing required --origin.` and returns 2 (`src/uwuchat_companion/app.py:56-63`). `--self-test` is the only origin-free mode (`app.py:59-60`). |
| Origin rules | HTTPS, or HTTP loopback only; origin only, no path/query/credentials (`origin.py:19-36`). |
| API origin default | `--api-origin` else `default_api_origin(origin)`: same origin except Vite `http://loopback:5173` → `:8080` (`app.py:64`, `app.py:87-100`, `origin.py:39-53`). A node origin therefore maps to itself. |
| OIDC issuer default | `--oidc-issuer` else the API origin (`app.py:67`, `app.py:79-84`). |
| Wiring | `CompanionWindow` calls `configure(api_origin, base_path, issuer)` (`window.py:44-48`); `configure` sets `UWUCHAT_BASE_URL` + `UWUCHAT_TOKEN_FILE` and clears `UWUCHAT_TOKEN` (`api_service.py:31-38`). Token file: `<base>/uwuchat-companion/uwuchat-token` (`profile.py:54-61`); base from `AIRUNNER_BASE_PATH` or `~/.local/share/airunner` (`profile.py:25-38`). |
| Password auth (used here) | Window startup runs `characters` (`window.py:75-83`); login runs `uwuchat_auth.login` then `characters()` (`api_service.py:100-109`). `login` = `POST /api/v1/auth/login`, stores origin-bound pair mode 0600 (`packages/uwuchat-api-client/src/uwuchat_api_client/auth.py:115-127`). `characters` first calls `GET /api/v1/auth/capsize/identity/status` (`api_service.py:105-113`), then the WS bootstrap. Workers call `api_service.execute` (`api_worker.py:31-42`). |
| Health | API-client `status()` = `GET /api/v1/health` (`auth.py:192-197`). Node mounts health at both `/health` and `/api/v1/health` (`server/src/airunner_engine/api/server_routes_specs.py:11-17`, handler `api/routes/health.py:59-66`). |
| WebSocket auth | Client sends `Authorization: Bearer` on `ws(s)://<origin>/api/v1/events` (`client.py:21-33`); server accepts query `?token=` or that header (`server/src/airunner_engine/api/ws_tenant.py:62-70`). Roster = first `bootstrap` frame's `chatbots` (`client.py:117-138`); RPC = `rpc`/`rpc_response` frames (`client.py:56-72`). |
| Capsize/OIDC auth | `authorize()` fetches `{issuer}/.well-known/openid-configuration`, requires `issuer` match, PKCE + browser + loopback callback `127.0.0.1:18763`, RS256 ID-token check (`oidc_flow.py:25-30`, `oidc_flow.py:63-74`, `oidc_flow.py:145-157`); then `POST /api/v1/auth/capsize/login` (`api_service.py:116-125`). Blocked vs the node — §5. |

Minimal node invocation that follows from the table:

```sh
uwuchat --origin http://127.0.0.1:18188
# --api-origin defaults to the same origin (not :5173);
# --oidc-issuer defaults to it too (only affects Capsize sign-in)
```

## 4. Local node boot + registration (verbatim)

Node source: the `/tmp/w16` bundle (task-allowed route;
sha256 re-checked `edf99720…fdf`, matching
`/tmp/w16/SHA256SUMS`). Commits since that bundle's tree
(`f6bc532cd` packaging files only, `ec66d1586` license,
`507fad833` ledger) change no node runtime code; the
companion bundle in §1 is fresh from current source.
Entry/flags: `local_node/__main__.py:32-83` (`--data-dir`,
`--host` loopback-only, `--port`, `--static-dir`; default
port 8188 at `local_node/config.py:19`).

```sh
setsid -f env -i PATH=/usr/local/bin:/usr/bin:/bin \
  HOME=/tmp/w18/node-home \
  /tmp/w16/bundle/uwuchat-local-node-0.1.0-linux-x86_64/uwuchat-node \
  --data-dir /tmp/w18/node-data --port 18188
# pid 1863887; health OK on try 5 (~10 s)
curl --noproxy '*' http://127.0.0.1:18188/health
# {"status":"healthy","version":"5.0.0","uptime":4.54...,"pid":1863887,...}
```

Registration + every companion call below ran in one probe
(`/tmp/w18/companion_probe.py`, run with the fresh build
venv `/tmp/w18/venv/bin/python`, which has the current
`uwuchat_companion` + `uwuchat-api-client` installed).
Verbatim output (`/tmp/w18/companion-probe.log`):

```
raw GET /health -> 200 status='healthy' version='5.0.0'
raw GET /api/v1/health -> 200 status='healthy' version='5.0.0'
raw POST /api/v1/auth/register -> 201 access_token=True refresh_token=True
companion _parse_origins('http://127.0.0.1:18188', None) -> ('http://127.0.0.1:18188', 'http://127.0.0.1:18188')
companion _parse_issuer(None, api) -> 'http://127.0.0.1:18188'
api-client auth.status() -> {'origin': 'http://127.0.0.1:18188', 'status': 'healthy', 'version': '5.0.0'}
api_service.configure api=http://127.0.0.1:18188 base=/tmp/w18/companion-base UWUCHAT_BASE_URL=http://127.0.0.1:18188 UWUCHAT_TOKEN_FILE=/tmp/w18/companion-base/uwuchat-companion/uwuchat-token
api_service execute('login') -> list len=0 []
api_service execute('characters') -> list []
api_service execute('load_models') -> keys=['default', 'models', 'selected']
raw GET /.well-known/openid-configuration -> 200 text/html body[:60]='<!doctype html>...'
raw GET /api/v1/auth/capsize/config -> 200 {"enabled":false,"issuer":"","client_id":"uwuchat-web","audience":"capsize-service"}
raw POST /api/v1/auth/capsize/login -> 503 {"detail":"Capsize sign-in is unavailable"}
oidc_flow._metadata(node) -> RuntimeError: Capsize sign-in request failed
COMPANION PROBE DONE
```

Reading: `execute('login')` is the exact `ApiWorker` path
(`POST /api/v1/auth/login` + WS bootstrap roster; empty
roster is correct for a fresh account).
`execute('characters')` additionally proves
`GET …/capsize/identity/status` succeeds authenticated
against the node. `load_models` proves WS RPC
`GET /api/v1/llm/models`. Token file landed mode 0600;
node `airunner.db`/`jwt-secret` mode 0600.

Frozen-exe proof (same seeded token dir, Xvfb `:98`):

```sh
/tmp/w18/dist/uwuchat/uwuchat
# Missing required --origin.   (exit 2)
AIRUNNER_BASE_PATH=/tmp/w18/companion-base DISPLAY=:98 \
  /tmp/w18/dist/uwuchat/uwuchat --origin http://127.0.0.1:18188
# pid 1868273 stayed up; node log delta, verbatim:
# INFO: 127.0.0.1:59750 - "GET /api/v1/auth/capsize/identity/status HTTP/1.1" 200 OK
# INFO: ('127.0.0.1', 59754) - "WebSocket /api/v1/events" [accepted]
# INFO: ('127.0.0.1', 59770) - "WebSocket /api/v1/events" [accepted]
.../uwuchat --origin http://127.0.0.1:18188 --quit   # exit 0, GUI exited
```

Node and Xvfb were then stopped by verified pid; port
18188 no longer answers.

## 5. Exact blocker: Capsize (OIDC) sign-in vs the node

Password login works (§4). Capsize sign-in cannot, by
design on both sides:

1. Companion discovery requires JSON at
   `{issuer}/.well-known/openid-configuration` with a
   matching `issuer` (`oidc_flow.py:25-30`, transport
   `oidc_network.py:72-82`). With the default issuer (the
   node origin) the node serves its SPA shell there
   (`200 text/html`, §4), so `_metadata` raises
   `RuntimeError: Capsize sign-in request failed` before
   any browser step.
2. Even with a real external issuer token, the node
   answers `capsize/config` `enabled:false` and
   `capsize/login` `503 Capsize sign-in is unavailable`
   (§4; same disabled shape as
   `server/tests/test_local_node_census.py:190-195`).

No config default was changed for this; per task terms it
is named unresolved, not patched. Pointing
`--oidc-issuer` at a real Capsize issuer fixes (1) only.

## 6. Tests run (verbatim counts)

```sh
/tmp/w18/venv/bin/python -m unittest discover \
  -s packages/uwuchat-api-client/tests -v
# Ran 39 tests in 0.019s  OK
.../python -m unittest discover \
  -s projects/uwuchat/desktop_companion/tests -p test_origin.py -v
# Ran 3 tests in 0.000s  OK
.../python -m unittest discover \
  -s projects/uwuchat/desktop_companion/tests -p test_selftest_args.py -v
# Ran 2 tests in 0.002s  OK
```

## 7. Unresolved

- Capsize/OIDC sign-in against the local node: blocked
  as §5 (discovery + disabled login). Password auth is
  the working companion path on the node.
- Chat itself was not exercised: no LLM backend env was
  set for the node (`UWUCHAT_LOCAL_NODE_*`, see
  `local_node/README.md`), the fresh roster is empty, so
  `create_random`/`send_message` remain unproven here.
  Health, register, login, identity status, WS bootstrap,
  and models RPC are proven.
- The fresh bundle was built on the host (glibc 2.41),
  not via the hermetic `Dockerfile.build` (bookworm)
  route in `packaging/README.md:25-30`; minimum-glibc
  portability of this artifact is therefore unproven.
  `verify_bundle.py --net-off` passed on this host.
- GUI state was proven by node access log + process
  lifecycle, not by screenshot; which view rendered
  (empty roster vs login) was not visually confirmed.
- `/opt/uwuchat` (Oct 6) was not re-verified in W18.
- Node proof used the `/tmp/w16` bundle, not a node
  rebuild from current source (runtime-identical per §4
  commit check, but not a fresh node build proof).
