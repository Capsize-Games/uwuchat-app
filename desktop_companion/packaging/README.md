# UwUchat desktop packaging

Onedir bundle (this issue), Linux installers (#318), and the Windows
installer (#319) all start from the bundle built here.

## Build

Prerequisites: Python 3.11+ with `venv` and `pip`, plus `binutils`
(`objdump`) on Linux. The script creates an isolated build venv,
installs pinned inputs, freezes them for audit, and runs PyInstaller
with deterministic flags (`--noconfirm --clean`, `PYTHONHASHSEED=0`,
no UPX, no strip):

```sh
python projects/uwuchat/desktop_companion/packaging/build_onedir.py
```

Outputs land in `packaging/dist/`:

- `uwuchat/` — the onedir bundle (`uwuchat` or `uwuchat.exe` plus
  `_internal`-style support files and the `uwuchat_companion/` data dir)
- `requirements-frozen.txt` — the exact resolved build environment

The same script runs on Windows runners; only the interpreter path style
changes. For a hermetic local Linux build without touching the host:

```sh
docker build --output packaging/dist-linux -f \
  projects/uwuchat/desktop_companion/packaging/Dockerfile.build .
```

## Verify

```sh
python projects/uwuchat/desktop_companion/packaging/verify_bundle.py \
  --bundle-dir packaging/dist/uwuchat --net-off
```

Expected result: layout check, no-uvicorn check, frozen `--help`, then the
headless self-test (`SELFTEST PASS`), ending with `VERIFY PASS`. `--net-off`
re-runs the self-test in a network namespace when `unshare -rn` is
available; otherwise it reports that isolation was unavailable and runs
normally (CI always isolates). Headless Linux runs need `Xvfb` installed:
verify starts its own server on `:99` when the current `DISPLAY` answers
nothing, because QtWebEngine software rendering is unreliable on the
offscreen platform.

The runtime check needs the Qt/X system libraries. When the host lacks
them, run verification inside the test image (which has them) against a
container-owned copy of the bundle (a network namespace cannot execute
host-owned bind mounts):

```sh
docker build -f projects/uwuchat/desktop_companion/Dockerfile.test \
  -t uwuchat-desktop-test .
docker run --privileged --rm \
  -v "$PWD/packaging/dist-linux:/bundle:ro" \
  -v "$PWD/projects/uwuchat/desktop_companion/packaging:/packaging:ro" \
  uwuchat-desktop-test sh -c \
  'cp -r /bundle /tmp/b && python /packaging/verify_bundle.py \
    --bundle-dir /tmp/b/uwuchat --net-off'
```

`--privileged` is only needed for the `--net-off` namespace proof; without
it, verify reports that isolation was unavailable and runs normally.

## What ships in the bundle

- Entry `uwuchat_companion.__main__` (windowed: no console on Windows)
- `uwuchat_companion/transcript/` (offline renderer + licenses),
  `uwuchat-ghost.png`, `uwuchat-icon.svg`,
  `TRANSCRIPT_THIRD_PARTY_NOTICES.txt`
- `keyring` backends plus distribution metadata so the OS credential
  store resolves (Secret Service on Linux, Credential Manager on
  Windows); `SecretStorage`/`jeepney` on Linux, `pywin32-ctypes` on
  Windows
- PySide6 Essentials/Addons with the QtWebEngine process, resources,
  and locales collected by PyInstaller's hooks
- Deliberately absent: no `uvicorn` or any local HTTP server — the
  transcript talks to Qt over QWebChannel only

## Source tree vs frozen differences

- Resource lookup goes through `uwuchat_companion.resources`, which
  resolves `sys._MEIPASS` when frozen and the package directory
  otherwise; anything reading `__file__` directly would break frozen
- The frozen exe sets no `sys.path` entries outside the bundle, so the
  app cannot see a development checkout or its own source tree
- First launch may take a few seconds while Chromium warms its
  in-memory profile; no window appears until the transcript document
  loads, same as source runs
- Windows has no console window (`console=False`); diagnostics go to
  `--self-test` output and the log file instead of a terminal

## Windows notes (verified in CI, #320)

- Build on a Windows runner with the same script; the bundle is
  `packaging/dist/uwuchat/uwuchat.exe`
- Confirm no console window appears on launch and `--self-test` exits 0
- Confirm sign-in opens the system browser and the loopback callback on
  127.0.0.1 completes (manual: needs a live Capsize issuer)
