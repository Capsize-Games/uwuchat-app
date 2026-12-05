# UwUchat desktop Phase 1 release acceptance

Scope: the API-only desktop companion. No local models, no AI-art
generation, no auto-updater. This document separates automated
checks (run by `uwuchat-packaging.yml` or an equivalent local run)
from manual clean-OS checks. A check is passed only with the
evidence named in its row. Nothing here is a guess: open decisions
are listed as open.

## Proposed OS baselines

These are the matrix columns. Owner confirmation is still open
(see below); until confirmed, treat them as proposed.

- Linux x86_64: Ubuntu 24.04 (the `.deb` Depends target)
- Windows x64: Windows 10 1809+ / Windows 11 (the `.iss`
  `MinVersion=10.0` floor; Qt 6.9 requires 10 1809+)

## Automated checks

Run by CI for matching packaging/API-client pull requests and pushes to
`master`, published GitHub Releases whose tag starts with `uwuchat-`, or
manual dispatch.

| Check | Runner | Status | Evidence |
|---|---|---|---|
| Current master API-only contract tests | GitHub-hosted Linux | Passed 2026-11-01 | `contract`, run [41316348829](https://github.com/Capsize-Games/airunnerweb/actions/runs/41316348829), source SHA `74f5d174fbc46d0c1ef5c976f46e7b171db521ea` |
| Current master Linux bundle, installers, verification, and clean-install smoke test | GitHub-hosted Linux | Passed 2026-11-01 | `linux`, run [41316348829](https://github.com/Capsize-Games/airunnerweb/actions/runs/41316348829); `uwuchat-linux` artifact uploaded; release attachment skipped |
| Current master Windows installer, verification, self-test, and silent install/uninstall smoke test | GitHub-hosted Windows | Passed 2026-11-01 | `windows`, run [41316348829](https://github.com/Capsize-Games/airunnerweb/actions/runs/41316348829); `uwuchat-windows` artifact uploaded; release attachment skipped |
| API-only contract tests (api-client suite + art-tools boundary) | GitHub-hosted Linux | Passed 2026-10-06 | 39 + 2 unittest cases, CI job `contract`, run 37549668067 |
| Onedir bundle build + closure gate | Linux container | Passed 2026-10-06 | `shared-library closure: PASS`, 586.4 MB; CI job `linux`, run 37549668067 |
| Bundle verify incl. net-off self-test | Linux | Passed 2026-10-06 | `VERIFY PASS`; CI job `linux`, run 37549668067 |
| Server/model/MCP exclusion scan | Linux | Passed 2026-10-06 | `no server/model/MCP runtime in bundle or pins: PASS`; CI job `linux`, run 37549668067 |
| `.deb` + AppImage build and verify | Linux | Passed 2026-10-06 | `INSTALLERS VERIFY PASS` (structure, self-test from both trees, self-test through AppRun); CI job `linux`, run 37549668067 |
| Clean-install smoke test (`.deb` + AppImage payload, Ubuntu 24.04 container) | Linux container | Passed 2026-10-06 | `ii uwuchat 0.1.0`; `SELFTEST PASS` via `/opt`, `/usr/bin`, and AppRun under Xvfb; CI job `linux`, run 37549668067 |
| Windows bundle freeze + Setup.exe build | Windows (GitHub-hosted) | Passed 2026-10-06 | `UwUchat-Setup-0.1.0-x64.exe` (140 MB); CI job `windows`, run 37549668067 |
| Windows bundle/installer verification | Windows | Passed 2026-10-06 | `verify_windows.py` policy + payload + binary checks; CI job `windows`, run 37549668067 |
| Windows frozen self-test (exit code) | Windows | Passed 2026-10-06 | Exit 0 on the runner's software GL; CI job `windows`, run 37549668067 |
| Windows silent install/uninstall smoke test | Windows | Passed 2026-10-06 | Per-user silent install, installed `--self-test`, silent uninstall, exe gone; CI job `windows`, run 37549668067 |

## Manual clean-OS matrix

One column per OS baseline above. Record each cell as
passed/failed/not run with the OS build, date, and tester.
Do not copy a result from one installer to another.

| Check | Ubuntu 24.04 `.deb` | Ubuntu 24.04 AppImage | Windows 10/11 Setup.exe |
|---|---|---|---|
| First install | Not run | Not run | Not run |
| Install over existing version | Not run | Not run | Not run |
| Launch from shortcut | Not run | Not run | Not run |
| API password sign-in and recovery | Not run | Not run | Not run |
| OIDC sign-in, link, and unlink | Not run | Not run | Not run |
| Encrypted-history unlock | Not run | Not run | Not run |
| Chat streaming, cancel, history deletion | Not run | Not run | Not run |
| Transcript math and assets | Not run | Not run | Not run |
| Remembered password in OS key storage | Not run | Not run | Not run |
| Tray, background, single-instance | Not run | Not run | Not run |
| Uninstall keeps data by default | Not run | Not run | Not run |
| Uninstall data-removal prompt | Not run | Not applicable (no uninstaller; delete the file) | Not run |

## Owner-selected unsigned release path (2026-11-01)

The selected desktop release scope is Linux x86_64 (`.deb` and AppImage)
plus Windows x64 (per-user Setup.exe). The installers and AppImage remain
unsigned. Publish a single detached GPG signature for a SHA-256 manifest
covering the exact release files; that signature authenticates the manifest,
not the installers. Windows may still show an unknown-publisher warning.

The current workflow does not implement that release path yet. The Linux and
Windows jobs each create a plain `SHA256SUMS.txt`, and a published release
would attach both files with the same name. Neither file has a GPG signature.
Before publication, collect the final `.deb`, AppImage, and Setup.exe in one
staging directory, create one manifest, sign it with the owner-controlled
release key, and verify the detached signature. For example, after the key is
provisioned and its public fingerprint has been distributed through a trusted
channel:

```sh
sha256sum uwuchat_*_amd64.deb UwUchat-*-x86_64.AppImage \
  UwUchat-Setup-*-x64.exe > SHA256SUMS.txt
gpg --armor --detach-sign --output SHA256SUMS.txt.asc SHA256SUMS.txt
gpg --verify SHA256SUMS.txt.asc SHA256SUMS.txt
```

Do not publish until the release key and fingerprint distribution are in
place. No key was created or used for this work. The local `packaging/dist/`
directory currently contains only `uwuchat_0.1.0_amd64.deb`; it does not
contain a matching AppImage or Windows installer. The latest automated
evidence is the 2026-11-01 master run above, not a build from this working
tree. Its source SHA is an ancestor of current `origin/master`; the 12 later
master commits and the one local branch commit change no desktop companion
source or packaging workflow. The uploaded CI artifacts are temporary: the
Linux artifact is 441,546,050 bytes and expires 2026-11-02 14:36 UTC; the
Windows artifact is 140,044,667 bytes and expires 2026-11-02 14:34 UTC.
Release-attachment steps were skipped. The W16/W19/W21 evidence concerns the
separate Local Node bundle and does not validate these desktop companion
installers.

## Open decisions

Release remains blocked until these open inputs are resolved.
No assumed values are used anywhere in the packaging.

- Official API origin: no default production origin is baked in.
  Builds default to loopback; a release origin needs an explicit
  owner value.
- OIDC registration: client registration and issuer are
  unresolved; sign-in cannot be release-verified without them.
- OS baseline confirmation: the proposed baselines above need
  owner sign-off.
- Code signing: owner selected unsigned Linux and Windows artifacts.
  No Authenticode certificate or embedded AppImage signature is planned.
  The detached GPG signature for the consolidated checksum manifest is
  still unimplemented; the owner-controlled key and trusted fingerprint
  distribution remain required before publication.
- Update channel: Phase 1 has no auto-updater by design; the
  release update story (manual download or a later channel) is
  undecided.

## Recording results

Append the date, OS build, artifact checksum, and tester to the
row, for example: `Passed 2026-10-08, Ubuntu 24.04.3,
deb e9a7c7d5, J. Doe`. Failed rows must link the issue that
tracks the failure. Automated rows change only when CI or an
equivalent local run reproduces the result.
