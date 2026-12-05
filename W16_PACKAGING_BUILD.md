# W16 — Local Node Linux packaging build (unsigned technical)

Repo: `/home/joe/Projects/airunner` at `975a0f2be` (master).
Authority: `projects/uwuchat/LOCAL_NODE_PACKAGING.md` (PKG),
read in full; slice ordered by `W8_PACKAGING_READINESS.md` §1
(P16 / PKG S5). PKG §1.1's embedded-Postgres text is stale per
W8 §0; the shipped node is the existing SQLite single-tenant
`projects/uwuchat/local_node/` (default port 8188, a parameter;
D-01 undecided — unchanged here). All work uncommitted. No
signing, no notarization, no license claims (H2 unconfirmed),
no real update channel. Build artifacts live under `/tmp/w16`
only and are not committed.

## Artifact produced (Linux only)

PKG §1.2 names, for Linux, an AppImage primary plus a
`.tar.zst` fallback over one onedir-shaped bundle. This slice
produces the bundle and the `.tar.zst` fallback. The AppImage,
`.deb`, Windows, and macOS wrappers are unresolved (§5).

| Item | Value |
|---|---|
| Artifact | `/tmp/w16/UwUChat-LocalNode-0.1.0-linux-x86_64.tar.zst` |
| Size | 2,092,177,626 bytes (2.0G) |
| SHA256 (unsigned) | `edf997201a512a6d2e2e0367d677271e5d9aa716b56a2aab572bc5d401128fdf` in `/tmp/w16/SHA256SUMS` |
| Bundle contents | 63,601 files, 4.8G unpacked; manifest records 63,600 files (itself excluded) |
| Tar entries | 70,766 |
| Bundle layout | `uwuchat-node` launcher, `smoke.sh`, `VERSION` (0.1.0), `bundle-manifest.json` (`signed: false`), `requirements-frozen.txt` (386 pins), `UPDATES.md` (disabled + TODO PKG S6), `app/` (engine `server/src`, `projects/uwuchat/{local_node,server,hooks,config.py,lifecycle.py,tool_config.py}`, `extensions/`, built `client/dist` — test trees pruned), `venv/` (pinned deps; `nvidia`/`triton` pruned) |

Launcher: resolves its own directory, sets a relative
`PYTHONPATH` (`app/server/src:app`), `PYTHONNOUSERSITE=1`, and
execs the bundle venv python with
`-m projects.uwuchat.local_node --static-dir <bundle dist>`.
Data dir is the node's existing per-user default
(`$XDG_DATA_HOME/uwuchat/data`); the proof below used a fresh
`HOME` and no `--data-dir`.

## Exact build commands (verbatim, in order)

Client — the real build is blocked by the root-owned repo
`dist` (files `root:root`, Vite `EACCES` unlinking
`dist/assets/KaTeX_AMS-Regular-BQhdFMY1.woff2`; `tsc` passed
before the failure). Per the slice terms the same inputs were
built to a staging dir, without `VITE_SENTRY_DSN`:

```sh
cd /home/joe/Projects/airunner/projects/uwuchat/client
npm run build            # FAILS: EACCES on repo dist (8s)
npx tsc -b && npx vite build --outDir /tmp/w16/client-dist \
    --emptyOutDir        # exit 0, wall 8s, 71 files, 3.4M
```

Pinned Python deps — staged from the pinned dev image
(`uwuchat-server:local`, the image the compose stack runs),
not a fresh resolve; recorded as a gap in §5:

```sh
docker exec airunner-server-1 pip freeze \
    > /tmp/w16/requirements-frozen.txt     # 386 lines
docker cp airunner-server-1:/usr/local/lib/python3.13/site-packages \
    /tmp/w16/deps/site-packages            # 8.7G
docker cp airunner-server-1:/opt/ext-deps /tmp/w16/deps/ext-deps
                                           # 731M; both cps 55s
```

Bundle + artifact (builder added by this slice, §3):

```sh
cd /home/joe/Projects/airunner
python3 -m projects.uwuchat.local_node.packaging_build \
    --client-dist /tmp/w16/client-dist \
    --site-packages /tmp/w16/deps/site-packages \
    --site-packages /tmp/w16/deps/ext-deps \
    --requirements-frozen /tmp/w16/requirements-frozen.txt \
    --out-dir /tmp/w16/bundle/uwuchat-local-node-0.1.0-linux-x86_64
tar --zstd -cf /tmp/w16/UwUChat-LocalNode-0.1.0-linux-x86_64.tar.zst \
    -C /tmp/w16/bundle uwuchat-local-node-0.1.0-linux-x86_64
```

Wall time: client 8s + deps extract 55s + bundle 65s + tar
18s = **146s** staging-to-artifact. The first bundle attempt
(61s) failed the layout check: the new secret gate matched
vendored library files (`certifi/cacert.pem` public CA bundle,
`*secret*.py` modules, lexicon `.db` data). The gate now
covers the bundle root and `app/` only (our payload), which is
the PKG exclusion intent; the second attempt is the artifact.

## Files added to the repo (uncommitted)

- `projects/uwuchat/local_node/packaging_layout.py` (162 lines)
  — layout constants, `check_bundle()`, manifest writer.
  Parent fixes before commit: `check_bundle` split (21→16-line
  span) and `.py` added to the repo-path gate suffixes; both
  critic nits. Parent clean-room re-proof (fresh
  `/tmp/w16-parent-proof`, scrubbed env, own probe): sha256
  OK, module `__file__` inside bundle, health 200, register
  201, login 200, static index 200, data files 0600.
- `projects/uwuchat/local_node/packaging_build.py` (208 lines)
  — the builder CLI above; refuses an existing out-dir.
- `projects/uwuchat/server/tests/test_local_node_packaging.py`
  (118 lines) — durable layout-invariant tests (§4).
- This file. No hosted default, port, or runtime code changed.

## Clean-room proof (the point of the slice)

Fresh prefix, fresh `HOME`, `env -i` (no `PYTHONPATH`, no repo
venv), artifact unpacked outside the repo, real HTTP/WS:

```sh
rm -rf /tmp/w16-proof && mkdir -p /tmp/w16-proof/home
tar --zstd -xf /tmp/w16/UwUChat-LocalNode-0.1.0-linux-x86_64.tar.zst \
    -C /tmp/w16-proof                       # wall 19s
setsid -f env -i PATH=/usr/local/bin:/usr/bin:/bin \
    HOME=/tmp/w16-proof/home \
    UWUCHAT_LOCAL_NODE_OLLAMA_BASE_URL=http://127.0.0.1:11434 \
    UWUCHAT_LOCAL_NODE_OLLAMA_MODEL=qwen3-vl:4b-instruct-q4_K_M \
    /tmp/w16-proof/uwuchat-local-node-0.1.0-linux-x86_64/uwuchat-node
```

Host Ollama was warmed first (`POST 127.0.0.1:11434/api/chat`,
the node's first-token bound is 30s). Probe
(`/tmp/w16/probe.py`, run with the bundle venv python) result,
verbatim:

```
health 200 PASS
register 201 PASS
login 200 PASS
static-index 200 PASS
static-asset /assets/index-aogchYpV.js 200 PASS
ws-bootstrap PASS
ws-rpc-create-chatbot id=1 PASS
f03-chat PASS reply='pong'
```

So: `GET /health` 200 healthy; `POST /api/v1/auth/register`
201; login 200; same-origin `/` + hashed asset 200; one WS
bootstrap with all four F02 fields; one F03 chat turn against
host Ollama returning `pong`. Data landed in the per-user
default under the fresh `HOME`
(`~/.local/share/uwuchat/data/{airunner.db,jwt-secret}`, dir
0700, files 0600). The bundle's own smoke entry also passes:
`<bundle>/smoke.sh 18188` → `SMOKE PASS
http://127.0.0.1:18188/health`. Node stopped after the proof
(port 8188 no longer answers).

## Tests (pinned docker pytest + host real-bundle variant)

```sh
docker compose exec -T server python -m pytest \
  projects/uwuchat/server/tests/test_local_node_packaging.py -q
# 7 passed, 1 skipped in 0.09s (skip = real-bundle variant)

UWUCHAT_NODE_BUNDLE_DIR=/tmp/w16-proof/uwuchat-local-node-0.1.0-linux-x86_64 \
PYTHONPATH=server/src:. <bundle>/venv/bin/python -m pytest \
  projects/uwuchat/server/tests/test_local_node_packaging.py -q
# 8 passed in 2.91s

docker compose exec -T server python -m pytest \
  projects/uwuchat/server/tests/test_local_node_boot.py \
  projects/uwuchat/server/tests/test_local_node_config.py -q
# 29 passed in 12.45s

docker compose exec -T server python -m ruff check \
  projects/uwuchat/local_node/packaging_layout.py \
  projects/uwuchat/local_node/packaging_build.py \
  projects/uwuchat/server/tests/test_local_node_packaging.py
# All checks passed!
```

The durable tests assert: entry point exists and is
executable, no repo-absolute paths baked into bundle text
files, no secret-named files in our payload (vendored `venv/`
library names explicitly allowed), updates stated disabled,
manifest covers the files with `signed: false`.

## Unresolved (verbatim gaps; partial by design)

- **AppImage (Linux primary, PKG §1.2) not built** — only the
  `.tar.zst` fallback. Extending
  `desktop_companion/packaging/linux/build_appimage.py` to
  stage this bundle into an AppDir with a supervisor `AppRun`
  is PKG S5 remainder.
- **`.deb` not built; Windows `UwUchat-Setup-<ver>-x64.exe`
  not built; macOS `UwUChat-<ver>.dmg`/`.app` not built** (no
  mac builder exists; PKG [GAP S5][HUMAN]).
- **No frozen interpreter.** The bundle venv's python is a
  symlink to the host `/usr/bin/python3.13`; the artifact
  requires Python 3.13 x86_64 Linux on the target. The
  PyInstaller onedir freeze (`build_onedir.py`/`uwuchat.spec`
  shape, PKG S5) was not attempted for the engine server —
  its spec is companion-only and bans the server runtime.
- **Deps staged from the pinned docker image's
  site-packages**, not installed from `requirements-frozen.txt`
  into a clean venv; `nvidia` and `triton` were pruned, so
  CUDA/GPU paths are absent and unproven. Wheel availability
  for a clean resolve (incl. `tenseal`, `llama-cpp-python`)
  is unproven. `import tenseal` works in this bundle on this
  host (0.3.18); per-OS frozen proof (W8 U11-a) is unresolved.
- **No companion shell, supervisor, or `llama-server`
  sidecar in the artifact** (PKG §1.1 three-process shape).
  Chat needs a user-run backend via the documented
  `UWUCHAT_LOCAL_NODE_*` env (proven against Ollama above);
  with none, the node answers its existing typed
  `LLM runtime unavailable` error.
- **e5 embedding weights not staged** (PKG F-2 [GAP S4]);
  KB/email indexing was not exercised by the proof.
- **No signing, notarization, or SBOM** (PKG §8 [HUMAN]:
  Windows Authenticode, Apple Developer ID, release signing
  key custody). `SHA256SUMS` is unsigned; the manifest says
  `signed: false`. No license file or claims ship (H2
  unconfirmed); the PKG §1.2 `legal/` directory is absent.
- **Updates disabled** (`UPDATES.md`, TODO PKG S6): no
  production `UpdateTransport` or manifest host exists, so
  no check points anywhere real; update = run a newer bundle.
- **First-run GUI flow (PKG §1.3) not in the artifact** — no
  welcome/recovery-key/model-choice screens; accounts are
  created through the web UI/API. `verify_bundle.py --net-off`
  was not extended to boot the node (PKG S5 exit); `smoke.sh`
  is this slice's smoke entry instead. No network-denied
  egress run (PKG §6) was performed.
- **Repo `client/dist` remains root-owned and stale**; the
  artifact carries the staging build. Artifact and staging
  trees live in `/tmp/w16` and `/tmp/w16-proof` only — they
  do not survive a reboot; rebuild with the commands above.
- Artifact size (2.0G compressed) carries the full server
  dependency closure (torch and friends); no minimal-deps
  pruning beyond `nvidia`/`triton` was proven safe.
