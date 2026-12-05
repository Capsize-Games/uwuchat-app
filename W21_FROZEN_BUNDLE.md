# W21 — Frozen Local Node bundle (no host Python)

Repo: `/home/joe/Projects/airunner`. Predecessor: W16
(`W16_PACKAGING_BUILD.md`), whose bundle venv python is a
symlink to the host `/usr/bin/python3.13`
(`pyvenv.cfg: home = /usr/bin`, `executable =
/usr/bin/python3.13` in the staged artifact), so the W16/W19
bundles require host Python 3.13. All work uncommitted.
Artifacts under `/tmp/w21-frozen` and `/tmp/w21-cleanroom`
only. No hosted default changed: without the new builder
flag the bundle is byte-for-byte the W16 behavior.

## Route picked: (a) vendored python-build-standalone

Route (a) was tried first per the slice terms and works end
to end, so route (b) was not built. The builder gained one
option, `--vendored-python <prefix>`: a standalone CPython
3.13 prefix is copied verbatim to `bundle/python/`, the
pinned dependencies are staged into that interpreter's own
`lib/python3.13/site-packages` (the same `--site-packages`
merge and `nvidia`/`triton` prune as W16), and the launcher
execs only `python/bin/python3.13`. Staging into the
interpreter's real site dir (instead of adding the old venv
dir to `PYTHONPATH`) keeps `.pth` processing native: the
staged deps carry `distutils-precedence.pth` (an `import`
line) and `__editable__.airunner_engine-6.0.0.pth`
(`/app/server/src`, dead in-bundle; the launcher's
`PYTHONPATH` already covers `app/server/src`). `venv/`
remains as a relative-symlink shim (`venv/bin/python` ->
`../../python/bin/python3.13`, `venv/lib/python3.13/
site-packages` -> the real site dir) so tools resolving the
W16 paths keep working.

Route (b), PyInstaller onedir, was read and not pursued:
`projects/uwuchat/desktop_companion/packaging/uwuchat.spec`
freezes the API-only Qt companion client (`console=False`,
`keyring.backends` hidden imports, host-system-lib excludes
for WebEngine). The node is a 386-pin server
(`requirements-frozen.txt`) with large native wheels; a
PyInstaller analysis pass over it is a new, unproven
surface, while (a) reuses the W16-proven bundle unchanged
apart from the interpreter. (W16 also recorded the spec as
companion-only, banning the server runtime.)

## Interpreter source (network download, proven)

```sh
curl -fsSL https://api.github.com/repos/astral-sh/\
python-build-standalone/releases/latest   # tag 20261026
curl -fsSL -o /tmp/w21-frozen/dl/py313.tar.gz \
  https://github.com/astral-sh/python-build-standalone/\
releases/download/20261026/\
cpython-3.13.18%2B20261026-x86_64-unknown-linux-gnu-\
install_only.tar.gz
```

76,935,188 bytes, sha256
`126343c54daff4068efc1ac269518d0cc202d57857794948103dd1454e8881be`.
Extracted prefix (`python/`, 263,535,697 bytes) is Python
3.13.18; every symlink inside it is relative (verified with
`find -type l`/`readlink`). No fallback to a locally copied
interpreter was needed.

## Build command (verbatim)

```sh
cd /home/joe/Projects/airunner
python3 -m projects.uwuchat.local_node.packaging_build \
    --client-dist /tmp/w16/client-dist \
    --site-packages /tmp/w16/deps/site-packages \
    --site-packages /tmp/w16/deps/ext-deps \
    --requirements-frozen /tmp/w16/requirements-frozen.txt \
    --vendored-python /tmp/w21-frozen/dl/prefix/python \
    --out-dir /tmp/w21-frozen/uwuchat-local-node-0.1.0-linux-x86_64
# exit 0; prints: bundle: /tmp/w21-frozen/uwuchat-local-node-0.1.0-linux-x86_64
```

Deps and client are the W16 staged inputs, reused as-is
(the W16 gaps on their provenance still apply). One failed
invocation preceded this: a `time`-prefixed variant died
with `time: not found` before running the builder; the
command above is the one that produced the artifact.

## Clean-room proof (the point of the slice)

The bundle was copied to a different path (relocation is
part of the proof), then run with an empty environment and
a `PATH` that resolves nothing:

```sh
cp -a /tmp/w21-frozen/uwuchat-local-node-0.1.0-linux-x86_64 \
    /tmp/w21-cleanroom/bundle
setsid -f env -i PATH=/nonexistent HOME=/tmp/w21-home \
    /tmp/w21-cleanroom/bundle/uwuchat-node \
    --port 18199 --no-browser
```

The frozen launcher uses no external commands at all (no
`dirname`, no `command -v python3`, no host version check;
`${0%/*}` + `cd`/`pwd` builtins only), so `PATH=/nonexistent`
cannot starve it. Observed, verbatim:

```
Starting UwUChat...
UwUChat is ready: http://127.0.0.1:18199/  (keep this window open; Ctrl+C stops it)
Your chats are saved in /tmp/w21-home/.local/share/uwuchat/data
```

Process: `/tmp/w21-cleanroom/bundle/python/bin/python3.13
-m projects.uwuchat.local_node ...`; `readlink
/proc/<pid>/exe` = `/tmp/w21-cleanroom/bundle/python/bin/
python3.13`. Interpreter identity under the same scrubbed
env (probe run by absolute path, `/tmp/w21_probe.py`):

```
sys.executable /tmp/w21-cleanroom/bundle/python/bin/python3.13
module /tmp/w21-cleanroom/bundle/app/projects/uwuchat/local_node/__init__.py
dep /tmp/w21-cleanroom/bundle/python/lib/python3.13/site-packages/websockets/__init__.py
probe-interpreter /tmp/w21-cleanroom/bundle/python/bin/python3.13
probe-prefix /tmp/w21-cleanroom/bundle/python
health 200 PASS
register 201 PASS
login 200 PASS
static-index 200 PASS
static-asset /assets/index-aogchYpV.js 200 PASS
```

So: `GET /health` 200 healthy; `POST /api/v1/auth/register`
201; login 200; `/` + hashed asset 200 — all against an
interpreter, app, and deps inside the relocated bundle.
Data landed under the fresh `HOME` (dir 0700, `airunner.db`
and `jwt-secret` 0600). Clean stop: `SIGINT` printed
`UwUChat has stopped...`, the process exited, and the port
no longer answers (`URLError`). One probe artifact was
mine, not the bundle's: a bare `-c "import projects..."`
without the launcher's `PYTHONPATH` raised
`ModuleNotFoundError` after printing `sys.executable`; with
the launcher's `PYTHONPATH` the same check passes (above).

Not exercised: WS bootstrap / chat turn (W16 proved those
against the same deps with Ollama; no new claim here), and
`smoke.sh` (it shells to `curl`/`seq`/`mktemp`, so it is a
host-tool script by design, unchanged from W16).

## Sizes

| Item | Bytes |
|---|---|
| Frozen bundle, unpacked | 5,252,715,199 |
| `python/` subtree (interpreter + deps) | 5,205,892,279 |
| — of which `site-packages` (pinned deps) | 4,941,480,768 |
| — standalone CPython 3.13.18 prefix alone | 263,535,697 |
| `app/` (source + built client) | 33,642,819 |
| Manifest file count | 66,618 (`signed: false`) |
| Download tarball (`install_only.tar.gz`) | 76,935,188 |

The frozen interpreter costs 263,535,697 bytes over the W16
host-python bundle (4.8G / 63,601 files there). No
`.tar.zst` was produced this slice; the W16 tar command
applies unchanged to this directory shape.

## Files changed in the repo (uncommitted)

- `local_node/packaging_python.py` (new, 62 lines) —
  `vendor_python()`, `frozen_site_packages()`, the relative
  `venv/` shim.
- `local_node/packaging_build.py` (225 lines) —
  `--vendored-python` flag, `_stage_python()` dispatch,
  frozen texts + `check_bundle(..., frozen=...)`. Default
  path (flag absent) is the W16 venv build, unchanged.
- `local_node/packaging_content.py` (175 lines) —
  `FROZEN_LAUNCHER_TEXT` (in-bundle interpreter only, no
  PATH lookups); `start_here_html(frozen=...)` swaps the
  "add Python 3.13" section for "carries its own Python
  3.13". Default page/launcher unchanged.
- `local_node/packaging_layout.py` (203 lines) —
  `PYTHON_BIN`; `check_bundle()` gains `frozen:` requiring
  the vendored binary and rejecting absolute symlinks in
  `venv/bin`/`python/bin` (the W16 host-symlink defect);
  banned-file and repo-path gates now exempt the vendored
  `python/` tree like `venv/` (stdlib ships `secrets.py`).
- `server/tests/test_local_node_frozen.py` (new, 141
  lines) — 8 tests: frozen pass, missing-vendored fail,
  plain check unaffected, absolute-symlink fail, shim
  resolution, bad-prefix fail, launcher host-freedom, start
  page wording.
- This file. No runtime code, port, or hosted default
  changed.

## Tests (pinned docker pytest + ruff)

```sh
docker compose exec -T server python -m pytest \
  projects/uwuchat/server/tests/test_local_node_frozen.py \
  projects/uwuchat/server/tests/test_local_node_packaging.py \
  projects/uwuchat/server/tests/test_local_node_start_here.py \
  projects/uwuchat/server/tests/test_local_node_boot.py \
  projects/uwuchat/server/tests/test_local_node_config.py -q
# 62 passed, 1 skipped, 4 warnings in 42.95s

UWUCHAT_NODE_BUNDLE_DIR=/tmp/w21-cleanroom/bundle \
PYTHONPATH=server/src:. \
  /tmp/w21-cleanroom/bundle/venv/bin/python -m pytest \
  projects/uwuchat/server/tests/test_local_node_packaging.py \
  projects/uwuchat/server/tests/test_local_node_frozen.py -q
# 23 passed in 5.98s (run by the bundle's own interpreter)

docker compose exec -T server python -m ruff check \
  projects/uwuchat/local_node/packaging_{build,content,layout,python}.py \
  projects/uwuchat/server/tests/test_local_node_frozen.py
# All checks passed! (after one I001 import-sort fix)
```

First run of the new suite was `1 failed, 31 passed`:
`test_plain_check_needs_no_vendored_python` asserted a
fully clean plain check after deleting the vendored binary,
but that also breaks the `venv/bin/python` shim
(`missing: venv/bin/python`). The test now asserts only
that no vendored path is required. Standards: every touched
file ≤250 lines, lines ≤79, function spans ≤20 (AST
checked), full type hints, no suppressions.

## Unresolved (verbatim gaps)

- **Signing/notarization: none.** Manifest still
  `signed: false`; no Authenticode/Developer ID (owner
  gated, W16/PKG §8, unchanged).
- **Other OS: Linux x86_64 only.** The vendored prefix is
  `x86_64-unknown-linux-gnu`. Windows/macOS standalone
  prefixes exist upstream but no frozen bundle was built
  or proven for them; `.deb`/AppImage/`.dmg`/installer
  wrappers remain W16/PKG gaps. The AppImage `AppRun` still
  needs its own frozen-interpreter check before it can wrap
  this layout.
- **glibc floor unproven.** The standalone interpreter and
  the manylinux deps ran on this host; the minimum target
  glibc/distro was not tested in a container or VM.
- **Interpreter patch drift.** Deps were staged from a
  CPython 3.13.5 image and now run on 3.13.18 (same minor,
  `cpython-313` ABI — proven by the boot/probe above).
  A future 3.14 vendor would need a full deps restage.
- **Deps provenance unchanged from W16**: staged from the
  pinned docker image's site-packages, not installed from
  `requirements-frozen.txt` into the vendored interpreter;
  `nvidia`/`triton` pruned (no CUDA proof); e5 weights,
  `llama-server` sidecar, WS/chat re-proof outstanding.
- **No `.tar.zst` artifact or hash this slice**; the bundle
  directory at `/tmp/w21-frozen/uwuchat-local-node-0.1.0-
  linux-x86_64` is the artifact, and it is unsigned.
