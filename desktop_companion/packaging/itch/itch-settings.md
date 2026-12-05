# itch.io project settings — UwUchat (desktop)

DRAFT — nothing here has been applied to any storefront. Deploy
is shelved; this packet is preparation only.

- Title: `UwUchat`
- Project URL: `[TBD: slug — owner creates the draft page]`
- Butler target: `[TBD: USER/PROJECT from the draft page]`
- Classification: `Tool`
- Kind: `Downloadable`
- Release status: `[TBD: suggest `Prototype`]`
- Pricing: free, minimum price `$0`
- Platforms: `[TBD: check only after native validation —
  expect Windows + Linux, not macOS]`
- Tags: `[TBD: suggest `ai`, `chatbot`, `desktop`]`
- Visibility before validation: `Draft`
- Visibility after review: `[TBD: authorization required]`
- Cover image: `[TBD: needs a real screenshot — existing
  preview-*.png files are design mockups, not captures]`
- Product image(s): `[TBD: same — capture from a release
  build on a clean OS, scrub private data]`

## Version source of truth

`projects/uwuchat/desktop_companion/pyproject.toml`
(`version = "0.1.0"`). Artifact names embed it:
`uwuchat_0.1.0_amd64.deb`, `UwUchat-0.1.0-x86_64.AppImage`,
`UwUchat-Setup-0.1.0-x64.exe`. Release from a `uwuchat-` tag;
CI attaches artifacts via `gh release upload`.

## Butler channels

- `linux-x64` → directory with `uwuchat_*_amd64.deb`,
  `UwUchat-*-x86_64.AppImage`, `SHA256SUMS.txt`
- `windows-x64` → `UwUchat-Setup-*-x64.exe`
  (+ `SHA256SUMS.txt` alongside)

Upload shape (dry run; `--execute` only after the owner
authorizes publication):

```sh
python3 scripts/publish_itch.py --target USER/PROJECT \
  --version 0.1.0 \
  --channel linux-x64=path/to/linux-dist/ \
  --channel windows-x64=path/to/UwUchat-Setup-0.1.0-x64.exe
```

Preflight already done: Butler v15.26.1 installed, local
credentials valid (`butler login`, 2026-10-08). Target status
still needs `butler status USER/PROJECT` once the page exists.

## Evidence for this packet

- Automated packaging matrix green in CI run 37549668067
  (2026-10-06); see `RELEASE_ACCEPTANCE.md`.
- CI artifacts expire ~14 days after the run (~2026-10-20);
  re-run the workflow or cut a `uwuchat-` tag for fresh ones.
- Local `packaging/dist/` holds a dev-machine `.deb` only —
  not a release artifact; publish from CI tag builds.
- Manual clean-OS matrix: all "Not run" — required before
  any platform checkbox is ticked.

## Manual storefront checklist

- Resolve every `[TBD: ...]` in this file and `itch-page.md`.
- Paste and preview the description.
- Confirm pricing, platform checkboxes, classification, maturity.
- Upload verified cover/product images (real captures only).
- Confirm downloads map to the intended Butler channels.
- Review as a logged-out visitor before going public.
