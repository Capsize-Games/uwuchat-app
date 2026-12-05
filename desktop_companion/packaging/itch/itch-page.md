# UwUchat (desktop)

A native desktop companion for UwUchat: sign in, pick a character,
and chat in a compact messenger window with Markdown, code, and
math rendering.

DRAFT — do not paste until every `[TBD: ...]` below is resolved.
Truthfulness rule: each claim must trace to `RELEASE_ACCEPTANCE.md`
or a natively tested release build.

## What you can do

- Sign in with your UwUchat account and unlock encrypted history.
- Chat with your characters with streaming replies and cancel.
- Read Markdown replies: lists, tables, code blocks, math.
- Collapse to tray / the floating ghost; single instance.
- [TBD: backend route] Connect to [TBD: hosted service or local
  backend + setup burden].

## This release

Version 0.1.0. Early development build of the API-only companion:
no local models, no image generation, no auto-updater. Update by
downloading the next release [TBD: confirm manual-update story].

Supported platforms: Linux x86_64 and Windows x64 [TBD: owner
confirms baselines; macOS is not offered].

Requirements:

- Linux: Ubuntu 24.04 x86_64 for the `.deb` (AppImage is
  distribution-agnostic); ~600 MB disk; a display server
  (X11 or XWayland; Wayland always-on-top may be limited).
- Windows: 10 1809+ / 11 x64; ~150 MB download.
- [TBD: backend route] A reachable UwUchat backend at [TBD:
  production origin] plus [TBD: account / API-key needs].
- Builds are unsigned [TBD: unless signing is added]: expect an
  OS publisher warning on first launch.

Known limitations: this build has not yet completed the manual
clean-OS test matrix (`RELEASE_ACCEPTANCE.md`); OIDC sign-in is
unresolved [TBD]; no macOS build; transcript rendering verified
headless only, not yet on a real display.

## Installation

- Linux `.deb`: install the package, then launch "UwUchat" from
  the app menu (`/opt/uwuchat/uwuchat`, launcher `uwuchat`).
- Linux AppImage: mark executable, double-click or run
  `./UwUchat-*-x86_64.AppImage`.
- Windows: run `UwUchat-Setup-*-x64.exe` (per-user install),
  then launch UwUchat from the Start menu.
- On first launch, [TBD: sign-in / backend steps].

## License, source, and support

License: [TBD: owner license decision — tree is MIT, see
`THIRD_PARTY_NOTICES.md` for bundled components].

Source: [TBD: public repo URL or proprietary notice].

Documentation: [TBD].

Support/community: [TBD].
