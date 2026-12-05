# W17 — Launch readiness ledger (2026-11-01)

Owner decisions were taken by multiple choice on 2026-11-01 and
are recorded in agent memory (`uwuchat-launch-decisions.md`).
This file is the repo-side ledger: what is proven, what code
remains, what only the owner can supply. Discord/Mattermost
were dropped by the owner and appear nowhere below.

## Decisions applied

- License AGPL-3.0-only now, counsel later. Landed: this
  subtree (`ec66d1586`, see LICENSING.md), capsize-social
  `8d48548`, capsize-platform `b0b5289`. airunnerdesktop stays
  GPL-3.0-only; repo-root airunner stays MIT (external
  contributors in both).
- License Apache-2.0 (owner decision 2026-11-29, counsel check
  dropped): supersedes the AGPL line above. Subtree verified
  100% owner-authored; LICENSE swapped to canonical Apache-2.0
  text, LICENSING.md rewritten, client package + UI strings
  updated. Engine (`airunnerdesktop`) is Apache-2.0; framework
  root stays MIT pending its own decision.
- Launch scope: everything first (no phased v1).
- Hosted uwuchat.com: restart now. DONE (below).
- Identity: deploy before launch. Container restarted
  (below); public route confirmation remains.
- Signing: unsigned Linux first, certificates in parallel.
- PyPI: publishing non-yanked airunner-common /
  airunner-tts-vendor authorized (not yet executed).
- Defaults accepted: port 8188; email verification off for
  local accounts; first admin via `grant-admin`; framework
  billing code left in place.
- Donations: ETH only. Address value still needed (see
  Owner inputs).
- Announcements: owner approval gate kept. Nothing posts
  without the owner seeing exact text/design first.

## Proven (parent-verified unless noted)

- Local Node boots one loopback origin, SQLite 0600, JWT
  register/login across restart, operator grant-admin /
  backup / restore (Waves 12–15).
- Real chat: node WebSocket streamed a reply from host
  Ollama `qwen3-vl:4b` (Wave 15) and from the packaged
  bundle (`pong`, Wave 16).
- Packaged node: unsigned Linux `.tar.zst` (2.0G) built and
  clean-room proven 3x — scrubbed env, module `__file__`
  inside bundle, health/register/login/static PASS.
  Builder landed `f6bc532cd`. Limits: host Python 3.13
  required, deps docker-staged, artifact in /tmp only.
- Desktop companion packaging (pre-existing, owner pointed
  to it): PyInstaller onedir + AppImage/.deb/Windows
  builders under `desktop_companion/packaging/`. Installed
  copy `/opt/uwuchat` verified 2026-11-01:
  `verify_bundle.py --net-off` → `VERIFY PASS` (frozen
  `--help`, headless self-test). The repo `dist-linux/`
  tree is missing its top-level executable; a rebuild via
  `build_onedir.py` is the release path.
- Desktop services: full managed-daemon boot x2, history
  round trip, offline default (W16 census, landed).
  Generation payload defect fixed (`555b3dd7e` + test);
  real GGUF generation re-probe still pending.
- Egress scanner (capsize-social): hardening stack landed
  `50b5112` with the value-reference rule
  (`tests/egress_values.py`). 411 tests pass, ruff/mypy
  clean. Independent attacker re-probe in flight at time
  of writing; claim nothing stronger until it reports.
- Hosted stack restarted 2026-11-01 (hand recovery, see
  Incident): `uwuchat-db-1` healthy, `uwuchat-server-1`
  healthy, public `GET /api/v1/health` → 200 healthy.
- Identity on Hetzner restarted (`/opt/capsize-identity`),
  container healthy, internal `GET /health` 200. SQLite
  backup dated 2026-10-26 exists on the box.

## Incident: hosted data loss (pre-existing)

The hosted Postgres volume `uwuchat_pgdata` and its db
container were removed around the 2026-10-25 maintenance;
no dump exists on the box. The restarted service runs on a
fresh empty database (schema created by migrations). All
hosted accounts/data from before are gone from the box.
Only possible recovery: Hetzner snapshots/backups in the
owner's console. During recovery, one pinned db image was
lost to an image prune; the db now uses
`pgvector/pgvector:pg16` (box compose edited, backup kept
at `docker-compose.uwuchat-api.yml.bak-pre-recovery-20261101`).
Root filesystem on the box is 97% full (1.4G free); Docker
itself has 39G free on its volume.

## Remaining code

- Client-held encryption keys: implementation (contract
  only today). No E2EE claim until this lands and is
  proven.
- Nostr social completion: feed/keys/relays per E1/E2/B3
  cards; client-side moderation + export.
- Companion ↔ local node: point the verified companion at
  a local node and prove login + chat end to end; rebuild
  onedir from current source; node-into-installer story
  (AppImage/.deb/Windows/macOS wrappers, frozen
  interpreter, `legal/` in bundle, update transport).
- Splash/landing redesign: implement approved design
  (D3, in Review) + public site, SEO, ETH donations page
  (D4).
- Identity: confirm public issuer hostname/TLS and
  per-service audiences (B2); wire the local node to it;
  email ports (verification is OFF for local accounts per
  owner defaults; hosted identity email needs SMTP).
- Desktop: real GGUF token-generation re-probe; daemon
  graceful-shutdown fix (board BUG card d21992a1);
  catalog_bootstrap 404; ConversationData.summarize
  AttributeError; publish non-yanked PyPI packages so
  clean installs work.
- Hosted: set `AIRUNNER_ALLOWED_ORIGINS` (server warns at
  boot); decide egress env flags before next deploy;
  client bundle on the box predates current master
  (deploy via `deploy-client.yml` pipeline, not by hand).
- Egress gateway proposal (board F1d, owner evaluating):
  in-app choke point + activity log + rare prompts for
  unconfigured hosts; container firewall for hosted
  social. Not yet approved; scanner above is the current
  enforcement at CI time.
- CI/CD adversarial review per H1; critical-path test
  card G1.

## Owner inputs still needed

- ETH donation address (chains decided: ETH only).
  Owner confirmed 2026-11-01:
  `0x4897273460cbE91Fc0a843c53AAf7737b5f5Fa29` — rendered
  on the landing page get-it section. The hosted server
  startup banner prints a different AI Runner support
  address; that is not the UwUChat donation address.
- Scanner/gateway direction: the value-reference fix is
  landed; whether to also build the F1d gateway is the
  owner's call after the attacker verdict.
- Hetzner snapshot check for the deleted hosted database.
- PyPI account/token arrangement for the authorized
  publish.
- Signing accounts (Apple/Microsoft) when the parallel
  cert track starts.
- Splash and announcement approvals (gate kept).
