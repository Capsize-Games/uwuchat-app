# W19 — Local Node AppImage wrapper (unsigned technical)

Repo: `/home/joe/Projects/airunner` at `c060bec1c` (read-only
`git rev-parse`; no git writes made, all work uncommitted).
Closes the W16 §5 remainder "AppImage (Linux primary, PKG
§1.2) not built" as a technical artifact. Patterns reused:
`desktop_companion/packaging/linux/build_appimage.py` (pinned
appimagetool fetch/verify/extract, AppDir staging, artifact
report), its `AppRun` (resolve `$APPDIR`, exec one binary),
and `uwuchat.desktop` (desktop entry shape). Payload: one
Local Node bundle from `local_node/packaging_build.py`,
unchanged. Unsigned: no signing, no notarization, no update
channel. All build artifacts and proofs live under `/tmp/b19`
only and are not committed.

## Artifact produced

| Item | Value |
|---|---|
| Artifact | `/tmp/b19/dist/UwUChat-LocalNode-0.1.0-x86_64.AppImage` |
| Size | 1,491,519,992 bytes, mode 0755 |
| SHA256 (unsigned) | `8cd38bb4d53a5904fb520e552b5f2ab1fe253e5637a7505730f9c095306b931a` in `/tmp/b19/SHA256SUMS` |
| Squashfs | zstd, block 131072 (appimagetool 1.9.1 default); 63,610 files, 5 symlinks, 7,167 dirs, 4,758 duplicate files deduplicated; 30.31% of 4,802,317.93 Kbytes uncompressed |
| AppDir | `AppRun` (0755), `uwuchat-local-node.desktop`, `uwuchat-local-node.svg` (473-byte companion icon copy), `.DirIcon -> uwuchat-local-node.svg`, payload at `usr/lib/uwuchat-local-node/` |
| Payload | Rebuilt W16 bundle (below), including `legal/LICENSE` + `legal/LICENSING.md` the `/tmp/w16` bundle predated |

AppRun (new, `local_node/packaging/linux/AppRun`): resolves
`$APPDIR`, sets `PYTHONDONTWRITEBYTECODE=1` (the AppDir mounts
read-only), and execs the bundle's own launcher unchanged:
`$APPDIR/usr/lib/uwuchat-local-node/uwuchat-node "$@"`. All
node arguments (`--port`, `--data-dir`, operator subcommands)
pass through. Node data stays outside the image in the
per-user dir (`$HOME/.local/share/uwuchat/data`).

Desktop entry: `Terminal=true` on purpose — the node is a
foreground loopback server whose logs and Ctrl-C/SIGTERM stop
live in a terminal; the companion's GUI entry uses `false`.

## Bundle rebuild first (legal/ predated /tmp/w16)

`/tmp/w16` inputs were all still present (verified by
listing, nothing missing): `client-dist` (71 files),
`deps/site-packages` (8.7G) + `deps/ext-deps` (731M),
`requirements-frozen.txt` (386 lines). The current builder
adds `legal/` (`packaging_layout.py:LEGAL_PATHS`, enforced
by `check_bundle`). Verbatim:

```sh
cd /home/joe/Projects/airunner
python3 -m projects.uwuchat.local_node.packaging_build \
    --client-dist /tmp/w16/client-dist \
    --site-packages /tmp/w16/deps/site-packages \
    --site-packages /tmp/w16/deps/ext-deps \
    --requirements-frozen /tmp/w16/requirements-frozen.txt \
    --out-dir /tmp/b19/bundle/uwuchat-local-node-0.1.0-linux-x86_64
# exit 0, wall 74s; layout check passed inside the builder
```

Result: 63,603 files, 4.8G; manifest records 63,602 files,
`signed: false`, version 0.1.0; `legal/LICENSE` byte-identical
to `projects/uwuchat/LICENSE` (`diff` clean). The deps remain
the W16 docker-staged site-packages (same gap as W16 §5, not
re-resolved here).

## AppImage build (verbatim)

```sh
cd /home/joe/Projects/airunner
python3 projects/uwuchat/local_node/packaging/linux/build_appimage.py \
    --bundle-dir /tmp/b19/bundle/uwuchat-local-node-0.1.0-linux-x86_64 \
    --out-dir /tmp/b19/dist --work-dir /tmp/b19/appdir-work \
    --tools-dir /tmp/b19/tools
# exit 0; first run wall 133s (includes tool download),
# final run wall 123s (verified cache reused, no download)
```

appimagetool is the companion's pin (1.9.1, 15,092,216 bytes,
sha256 `ed4ce84f…84eb0`, re-verified on disk at
`/tmp/b19/tools/appimagetool-1.9.1-x86_64.AppImage`). One
behavior-preserving fix after the first build (docker ruff
PLW1510: add explicit `check=False`), then the AppImage was
rebuilt with the final script and both proofs re-run against
the final artifact above. Squashfs timestamps differ run to
run, so the first build's sha256 differs; only the final
artifact's is recorded.

## Files added to the repo (uncommitted, packaging only)

- `projects/uwuchat/local_node/packaging/linux/build_appimage.py`
  (185 lines) — AppDir staging + pinned appimagetool run;
  `--bundle-dir` required, refuses bundles missing
  `uwuchat-node`/`VERSION`/`bundle-manifest.json`/`legal/LICENSE`;
  version defaults to the bundle `VERSION` file.
- `projects/uwuchat/local_node/packaging/linux/AppRun` (8 lines).
- `projects/uwuchat/local_node/packaging/linux/uwuchat-local-node.desktop`
  (9 lines).
- This file. No runtime, port, or builder code changed.

## Verification (final artifact, both run modes)

Scripts kept at `/tmp/b19/prove.sh` and
`/tmp/b19/prove-direct.sh`; logs at `/tmp/b19/proof.log` and
`/tmp/b19/proof-direct.log`. Each boot ran in one shell with
`env -i PATH=/usr/local/bin:/usr/bin:/bin HOME=<fresh>`, no
`PYTHONPATH`, no repo venv, no LLM backend configured.

Extract mode (`prove.sh`):

```
$IMG --appimage-extract        # EXTRACT_EXIT=0
EXTRACTED_FILES=63610  EXTRACTED_SYMLINKS=5   (4.8G)
PRESENT AppRun / uwuchat-local-node.desktop / .svg,
  usr/lib/uwuchat-local-node/{uwuchat-node,VERSION,
  legal/LICENSE,legal/LICENSING.md,bundle-manifest.json,
  app/projects/uwuchat/client/dist/index.html,
  app/projects/uwuchat/local_node/__main__.py}
.DirIcon -> uwuchat-local-node.svg
venv/bin/python -> python3 -> /usr/bin/python3 (preserved)
APPRUN_EXECUTABLE=yes   LEGAL_IDENTICAL=yes
HEALTH_CODE=200 {"status":"healthy","version":"5.0.0",...}
STATIC_CODE=200  (GET /)
CMDLINE=<extract>/usr/lib/uwuchat-local-node/venv/bin/python
  -m projects.uwuchat.local_node --static-dir <extract>/.../dist
EXE=/usr/bin/python3.13
data: $HOME/.local/share/uwuchat/data dir 0700,
  airunner.db{,-shm,-wal} + jwt-secret 0600
kill -TERM -> uvicorn "Shutting down" ... "Application
  shutdown complete." / "Finished server process"
NODE_WAIT_EXIT=143 (128+SIGTERM)  PORT_AFTER_STOP=CLOSED
```

AppRun took no arguments (default 127.0.0.1:8188). Full
extracted listing (63,610 lines) is kept at
`/tmp/b19/proof-extract/files.txt`.

Direct FUSE mode (`prove-direct.sh`, artifact itself,
`--port 18199` passed through AppRun):

```
$IMG --appimage-help            # HELP_EXIT=0
HEALTH_CODE=200 {"status":"healthy",...}
mount: ...AppImage on /tmp/.mount_UwUChapOfNAP type
  fuse... (ro,nosuid,nodev,...)   <- read-only mount proven
cmdline python runs from /tmp/.mount_UwUChapOfNAP/usr/lib/...
kill -TERM -> same graceful uvicorn shutdown
PORT_AFTER_STOP=CLOSED
```

Post-stop check in a fresh shell: no AppImage mounts, ports
8188/18199 closed, and `pgrep -af projects.uwuchat.local_node`
matched only the checking shell's own command line (no node
process survived either proof).

## Standards checks (new script)

```sh
docker compose exec -T server python -m ruff check \
  projects/uwuchat/local_node/packaging/linux/build_appimage.py
# All checks passed!  (after the check=False fix above)
python3 -m py_compile <same>           # COMPILE_OK
sh -n .../packaging/linux/AppRun       # APPRUN_SYNTAX_OK
awk length>79                          # none (185-line file)
AST function spans                     # 13 fns, max 18 lines
grep noqa/type:ignore/ts-ignore        # none
```

Host `python3 -m ruff` is absent, so ruff ran in the pinned
docker server as in W16. No durable pytest was added: the
bundle layout tests already cover the payload
(`test_local_node_packaging.py`); AppImage staging is proven
by the artifact runs above, not a unit test.

## Unresolved (verbatim gaps; partial by design)

- **Unsigned technical artifact only.** No signing
  (AppImage has no embedded signature here), no update
  channel (`UPDATES.md` still states disabled + TODO PKG
  S6), no SBOM. Owner-gated, unchanged.
- **No frozen interpreter** (inherited from W16): the
  payload venv python is a symlink to host `/usr/bin/python3`
  and `pyvenv.cfg` names `/usr/bin/python3.13`. The artifact
  requires Python 3.13 x86_64 Linux + a FUSE-capable host
  (or `--appimage-extract`) on the target. Proven on this
  host only; no second-machine/distro run was performed.
- **Deps are still the W16 docker-staged site-packages**
  (`nvidia`/`triton` pruned), not a clean resolve from
  `requirements-frozen.txt`; CUDA paths absent/unproven.
- **Proof depth is boot-level**: `/health` 200 and static
  `/` 200 on both run modes. No register/login/WS/chat
  probe was re-run against the AppImage (W16 proved those
  against the same bundle payload in tar form; the client
  dist and deps here are byte-reused from `/tmp/w16`). No
  LLM backend was configured; chat with none returns the
  node's existing typed error (W16).
- **No `.deb`, Windows, or macOS wrappers** (unchanged from
  W16 §5); no companion shell/supervisor/`llama-server`
  sidecar; no first-run GUI; no network-denied egress run.
  The desktop entry needs a real desktop session to smoke
  (icon/menu integration is unproven — only its file shape
  mirrors the companion's).
- Exit on SIGTERM is 143 (128+15) as observed by `wait`;
  uvicorn's own log shows an orderly shutdown. No
  signal-handling change was made.
- `/tmp/b19` (bundle 4.8G + AppDir 4.8G + extracted proofs
  ~9.6G + artifact 1.4G) does not survive a reboot; rebuild
  with the verbatim commands above. `pyvenv.cfg`'s
  `command=` line records the `/tmp/b19` build path (W16
  behavior, unused at runtime; `check_bundle` gates repo
  paths only).
- Repo `client/dist` remains root-owned/stale (W16); the
  artifact carries the W16 staging build, not a fresh
  client build.

