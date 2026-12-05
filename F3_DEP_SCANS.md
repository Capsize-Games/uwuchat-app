# F3 — Dependency vulnerability scan (read-only)

Date: 2026-10-31. Scope: `/home/joe/Projects/airunner` (this checkout is
**airunnerweb** — `origin` is `Capsize-Games/airunnerweb`, HEAD `8de72a19f`),
`airunnerdesktop` (HEAD `00b0ad95f`), `capsize-platform` (HEAD `b4b730b`),
`capsize-social` (HEAD `3e4472e`), `socialmedia` (HEAD `f502597`).

Rules followed: no repo file was edited (lockfiles included), nothing was
installed, no `uv sync` / `uv lock` was run. All exports, freezes, and
scanner JSON went to `/tmp/f3_*`. Verified after the scans:
`git status --porcelain -- "*lock*" package.json pyproject.toml …` is empty
in all five repos. (Several repos have unrelated pre-existing/concurrent
source-file changes in their working trees; none of them are scanner or
lockfile changes from this card.)

## Scanner availability (checked, nothing installed)

| Tool | Available? | Evidence |
|---|---|---|
| Trivy | **No** (not on PATH) | `command -v trivy` → exit 127. Used only in CI (`aquasecurity/trivy-action`, airunner `container-scan-on-push.yml`, severity HIGH,CRITICAL, with `.trivyignore`). No local container/OS scan was possible. |
| Grype | **No** (not on PATH) | `command -v grype` → exit 127. Not referenced in any of the five repos' `.github/`. |
| pip-audit (global / uv tool) | **No** | `command -v pip-audit` → 127; `uv tool list` shows only `mcp-for-blender`, `pre-commit`. |
| pip-audit (repo venv) | **Only airunnerdesktop** | `airunnerdesktop/venv/bin/pip-audit` and `.venv-ci/bin/pip-audit`, both 2.10.1. Absent from `airunner/venv`, `airunnerdesktop/.venv`, `capsize-platform/.venv`, `capsize-social/.venv`, `socialmedia/.venv`. |
| npm audit | Yes | npm 10.9.9 (system). Only `airunner` has JS manifests (`package-lock.json` at root, `client/`, `packages/art-panel/`). The other four repos have no `package.json` outside `node_modules`/worktrees. pnpm 12.4.2 exists but no `pnpm-lock.yaml` exists in scope. |

For the four repos without a repo-local pip-audit, results below marked
**(borrowed)** were produced by running airunnerdesktop's existing
pip-audit 2.10.1 binary against requirement files exported to `/tmp`
(venv freeze or `uv export --locked`). That installs nothing, but it does
not change the finding: **4 of 5 repos cannot scan themselves locally.**

### Counting caveats (apply to every Python number below)

- pip-audit's JSON (`id`, `fix_versions`, `aliases`, `description`) carries
  **no severity score**, so Python counts by severity are *not available*
  from this tool. Only npm results have severity counts.
- pip-audit sometimes lists the same advisory ID more than once for one
  package. Both the raw count (what the tool prints) and a per-package
  de-duplicated-by-ID count are given.
- `pip-audit -r <file>` dry-run-resolves the file with pip, so editable
  (`-e …`), `git+…`, and local-wheel lines had to be stripped into
  `/tmp/f3_*_clean.txt` copies. Stripped lines are listed per repo; those
  local/private packages are **unscanned**, not clean.
- A venv freeze reflects whatever was installed when the venv was built,
  which may be **older than the current manifest pins**. Where the manifest
  already pins a fixed version, the finding is labelled *stale venv* —
  still a real exposure for anything running from that venv, but the fix
  is an environment rebuild, not a pin bump.

---

## 1. airunner (= airunnerweb)

### Python (borrowed) — stale-venv findings; manifests already fixed

- Repo-local scanner: **none** (`venv/bin/pip-audit` absent). CI does run
  pip-audit inside a throwaway container (`.github/workflows/dependency-scan.yml` →
  `scripts/ci-python-production-audit.sh` + `scripts/ci-python-dependency-audit.sh`),
  resolving fresh from `server/package_metadata.py` pins — that CI result,
  not this local venv, is the repo's authoritative Python posture.
- Commands run (read-only):
  - `venv/bin/python -m pip freeze > /tmp/f3_airunner_freeze.txt` (153 lines)
  - `/home/joe/Projects/airunnerdesktop/venv/bin/pip-audit -r /tmp/f3_airunner_clean.txt --format json`
  - The raw freeze fails as-is (`airunner-services` editable from a CI-runner
    path is yanked/unavailable); 2 lines stripped: that editable and
    `facehuggershield @ https://…tar.gz`.
- Result: **148 raw / 118 de-duplicated vulnerabilities in 10 of 152 packages.**
  Severity: not reported by pip-audit.
- Every direct hit is already fixed by the current pins in
  `server/package_metadata.py`, i.e. the venv predates pin bumps
  (its editable path even points at a CI runner checkout):

  | Package | In venv | Vulns (dedup) | Fixed in | Current pin (`server/package_metadata.py`) |
  |---|---|---|---|---|
  | pillow | 12.3.0 | 39 | 13.0.0 | `pillow==13.0.0` (line 19) |
  | nltk | 3.9.4 | 31 | 3.10.0/3.10.1/3.10.3 | `nltk>=3.10.4` (line 24) |
  | pyjwt | 2.13.0 | 15 | 2.14.0/2.15.0 | `pyjwt>=2.15.1` (line 54) |
  | cryptography | 48.0.1 | 3 | 49.0.0/50.0.0 | `cryptography==50.0.2` (line 143) |
  | anyio | 4.14.0 | 3 | 4.14.2 | `anyio>=4.14.2` (line 20) |
  | black | 26.5.1 | 1 (`CVE-2026-114134`) | 26.10.1 | `black>=26.10.1` (line 287) |
  | multidict | 6.9.0 | 1 (`PYSEC-2026-4244`) | 6.9.1 | `multidict>=6.9.1` (line 55) |
  | setuptools | 83.0.0 | 1 (`GHSA-xmj3-9gf7-h52w`) | 84.1.0 | `setuptools>=83.0.0` (line 58) — floor *allows* fix, does not force it |
  | filelock | 3.29.4 | 9 | 4.0.9/4.2.1 | transitive (not a direct pin) — fresh-resolve behaviour unverified locally |
  | virtualenv | 21.5.0 | 15 | 21.7.11…21.14.9 | dev/transitive (not a direct pin) — same caveat |

### JavaScript (repo-local tool: npm audit)

Commands: `npm audit --json` in repo root, `client/`, `packages/art-panel/`
(no `--fix`; repo stayed clean).

| Tree | Deps | info/low/**moderate**/high/critical | Total |
|---|---|---|---|---|
| root (`airunner-qa`, playwright devDep) | 3 | 0/0/0/0/0 | **0** |
| `client/` (`@airunner/client`) | 514 (201 prod, 314 dev) | 0/0/**12**/0/0 | **12 moderate** |
| `packages/art-panel/` | 152 (dev) | 0/0/0/0/0 | **0** |

All 12 client findings are one dev-only lint chain, rooted in a single
advisory: **minimatch 10.2.5 < 11.0.1** (`GHSA-g3hv-75wg-m249`, moderate,
"potential denial of service via globparts amplification"). npm reports it
through `eslint@10.4.1`, `@eslint/js@10.0.1`, `@eslint/config-array`,
`@eslint-community/eslint-utils`, `typescript-eslint@8.60.1` and its
`@typescript-eslint/*` parts, and `eslint-plugin-react-refresh@0.5.2`
(no fix listed for that last one; it is affected only *via* eslint).
Caution: npm's suggested `fixAvailable` is a **downgrade** to
`@eslint/js@9.39.5` (`isSemVerMajor: true`) — do not apply it blindly;
see slice F3-8. CI gate context: `scripts/ci-node-dependency-audit.sh`
runs `npm audit --audit-level=high` on `client/`, so these 12 moderates
currently **pass** CI.

---

## 2. airunnerdesktop — largest real exposure

### Python (repo-local, in-place environment audit)

- Command: `/home/joe/Projects/airunnerdesktop/venv/bin/pip-audit --format json`
  (audits the `venv` environment itself; pip-audit 2.10.1).
- Result: **104 raw / 92 de-duplicated vulnerabilities in 17 of 426 packages.**
  Severity: not reported by pip-audit. 8 packages skipped by the tool
  (not on PyPI / local builds): `diffusers`, `en-core-web-sm`, `mslk`,
  `sageattention`, `torch`, `torchaudio`, `torchcodec`, `torchvision`.
- Supplementary (borrowed, failed): `.venv` (233-line uv freeze) has no
  pip-audit of its own, and `-r` auditing its freeze fails twice — first on
  `torch==2.13.0+cu129` (local CUDA version, not installable in the dry-run),
  then on a dependency conflict after stripping torch lines. **`.venv` is
  therefore unaudited**; it is visibly newer than `venv` in places
  (e.g. fsspec 2026.6.0). Which of `venv/` vs `.venv/` is canonical is
  itself unclear from the repo layout.
- Like airunner, part of the headline is a stale venv: `pillow==12.3.0`
  (39 vulns) is installed in `venv` while `services/setup.py:71` already
  pins `pillow==13.0.0`. The rest below are **manifest-confirmed** —
  the pin in `services/setup.py` equals the vulnerable version or blocks
  the fix:

  | Package | Installed/pinned | Vulns (dedup) | Fixed versions (tool) | Pin evidence |
  |---|---|---|---|---|
  | cryptography | 46.0.7 | 4 | 48.0.1, 49.0.0, 50.0.0 | `cryptography==46.0.7` (`setup.py:175`) |
  | starlette | 0.38.6 | 7 | 0.40.0, 0.47.2, 1.0.1, 1.1.0, 1.3.0/1.3.1 | `starlette<0.39.0,>=0.37.2` + `fastapi==0.115.0` (`setup.py:86-92`) — cap blocks every fix |
  | datasets | 4.0.0 | 1 | 5.0.1 | `datasets==4.0.0` (`setup.py:140`) |
  | scrapy | 2.14.2 | 2 | 2.17.0 (for `PYSEC-2026-3918`; `PYSEC-2017-83` lists no fix) | `scrapy==2.14.2` (`setup.py:250`) |
  | black | 26.3.1 | 1 (`CVE-2026-114134`) | 26.10.1 | `black==26.3.1` (`setup.py:58`) |
  | accelerate | 1.14.0 | 1 (`PYSEC-2026-3804`, checkpoint path traversal) | **none** | `accelerate==1.14.0` (`setup.py:122`) |
  | langgraph-sdk | 0.3.15 | 1 | 0.4.4 | capped by `langgraph==1.0.8` (`setup.py:191`); airunnerweb's metadata notes sdk ≥0.4.6 needs langgraph 1.2 |

  Remaining hits are transitive or floor-pinned (fresh resolve may already
  fix them; unverified without a resolve): pillow 12.3.0→13.0.0 (39,
  pin already fixed — venv refresh only), filelock 3.29.0→4.2.1 (9),
  twisted 25.5.0→26.4.0 (1 of 9; the other 8 list only `26.10.0rc1`
  pre-release), pypdf 6.21.2→6.21.4 (7, `pypdf>=5.6.0` allows it),
  pyasn1 0.6.4→0.6.5 (4), tornado 6.5.9→6.6 (3), diskcache 5.6.3 (1,
  **no fix** — same `PYSEC-2026-2447` airunnerweb accepts with an
  `--ignore-vuln` in its ML profile), fsspec 2025.3.0→2026.6.0 (1),
  msgpack 1.2.1→1.2.3 (1), setuptools 84.0.0→84.1.0 (1).

### JavaScript / containers

No `package.json`/`package-lock.json` in the repo (nothing for npm audit —
stated explicitly per instructions). No local Trivy/Grype (see inventory);
a `Dockerfile` exists but no local image scan was possible.

---

## 3. capsize-platform

- Repo-local scanner: **none** (`.venv/bin/pip-audit` absent; no
  dependabot config; `.github/workflows/` has `ci.yml`,
  `release-capsize-api.yml` only). No JS manifests.
- Commands (borrowed, read-only):
  - `uv export --project /home/joe/Projects/capsize-platform --locked --no-hashes --format requirements-txt -o /tmp/f3_capsize-platform_reqs.txt`
    — succeeded, so `uv.lock` is in sync with the manifests.
  - `pip-audit -r /tmp/f3_capsize-platform_clean.txt --format json`
    (50 pinned lines kept; 9 stripped: 7 editable workspace packages +
    `capsize-activitypub`, `capsize-auth` git deps — those two git deps are
    **unscanned**).
- Result: **2 raw / 1 de-duplicated vulnerability in 1 package**, confirmed
  in the committed lockfile (and identically in the `.venv` freeze):
  **`certifi==2026.7.22` → fixed in `2026.10.18`** (`PYSEC-2026-4320`).
  certifi is transitive (via `httpx`/`httpcore`); no direct pin to edit —
  this is a lockfile-only bump. Severity: not reported by pip-audit.
  Everything else in the locked set is notably current (e.g.
  `cryptography==50.0.2`, `starlette==1.6.0`, `pyjwt==2.15.1`).

## 4. capsize-social

- Repo-local scanner: **none** (`.venv/bin/pip-audit` absent; no
  dependabot config; CI is `ci.yml` only). No JS manifests.
- **Lockfile drift finding (independent of vulnerabilities):**
  `uv export --project … --locked …` fails with
  *"The lockfile at `uv.lock` needs to be updated, but `--locked` was
  provided."* The committed `uv.lock` no longer matches `pyproject.toml`,
  so a locked install/CI export cannot be reproduced as-is. (Not fixed
  here — `uv lock` was out of bounds for this card.)
- Fallback commands (borrowed): `uv pip freeze --python .venv/bin/python`
  (54 lines) → 50 pinned lines kept, 4 stripped (editable
  `capsize-bluesky`, `capsize-commons`, the repo itself, and a local-wheel
  `pip` line — the local packages are unscanned) →
  `pip-audit -r /tmp/f3_capsize-social_clean.txt --format json`.
- Result: **no known vulnerabilities in 49 audited packages.** Caveat:
  because the lockfile is stale, this audits the *installed venv*, not a
  reproducible locked set; re-audit after the relock in slice F3-6.

## 5. socialmedia

- Repo-local scanner: **none**, and no CI at all — there is no `.github/`
  directory (no workflows, no dependabot). `.venv` has no pip-audit and
  not even pip (`.venv/bin/python -m pip freeze` → "No module named pip");
  the freeze was taken with `uv pip freeze --python …`.
- Commands (borrowed): `pip-audit -r` on three inputs, all agreeing —
  `requirements.lock` (committed, uv-compiled with hashes), the 17-package
  venv freeze, and `requirements.txt`.
- Result: **no known vulnerabilities in 17 packages.** The set is small and
  current (`requests==2.34.2`, `urllib3==2.8.0`, `cryptography==50.0.2`,
  `certifi==2026.10.23`, `websockets==15.0.1`, …). Note: `requirements.lock`
  (10 pkgs) is slightly behind the venv (17 pkgs — dev tools like
  `playwright==1.64.1` live in `requirements-dev.txt`/`-r` include), and
  **pytest is pinned nowhere** despite `tests/` existing, so the test env
  is not reproducible from the committed files.

---

## Cross-check: GitHub Dependabot (airunnerweb, 13 = 5 high / 7 moderate / 1 low)

The 13-alert figure was supplied as already-observed at last push; this
card had no GitHub API access, so the alert list itself could not be
re-fetched. Against local evidence it **does not reconcile 1:1, for
identifiable reasons**:

1. **Different unit of counting.** Dependabot alerts count distinct
   (package, advisory) pairs in the dependency graph of *committed
   manifests*. pip-audit counts advisories per *installed* package
   (with duplicates), and npm audit counts per *installed node*.
2. **Python: local findings are a stale venv, Dependabot reads manifests.**
   The 10 vulnerable venv packages are all already fixed by
   `server/package_metadata.py` pins (table in §1), so a manifest-based
   scanner at current HEAD should show few or none of them — consistent
   with Dependabot showing 13 total across ecosystems rather than 100+.
   The residual local uncertainty is the two transitive/dev packages
   (`filelock` 3.x→4.x, `virtualenv`) and the `setuptools>=83` floor,
   where only a fresh resolve (the repo's own CI audit scripts) settles it.
3. **JS: same ecosystem, different severity profile.** Local
   `client/` audit = 12 moderate / 0 high / 0 low (single minimatch
   advisory × 12 nodes). Dependabot's "5 high" cannot come from the
   current client lockfile state as installed here; plausible sources at
   *last push* are (a) advisories whose severity Dependabot rates higher
   than npm's, (b) manifests this audit did not cover (Dependabot's
   dependency graph also ingests Dockerfiles, GitHub Actions workflow
   pins, and manifests under `projects/`, `extensions/`, `packages/`
   beyond the three trees audited here), or (c) lockfile drift between
   last push and this checkout's installed `node_modules`
   (local `git status` is clean, but `npm audit` was run against the
   present tree, not a fresh `npm ci`). **Mark “5 high” as unverified
   locally** — resolving it needs the Dependabot alert list from GitHub,
   then a targeted re-check (slice F3-7).
4. **Dependabot *version updates* are misconfigured in both repos that
   have them:** `airunner/.github/dependabot.yml` and
   `airunnerdesktop/.github/dependabot.yml` are identical boilerplate
   covering only `pip` at directory `/` weekly — **npm (`client/`) is not
   covered at all**, and neither are Docker/Actions ecosystems.
   capsize-platform, capsize-social, and socialmedia have no dependabot
   config (alerts, if enabled server-side, would still be manifest-based).

---

## Prioritized fix list (board-card-ready slices)

Ordered by (manifest-confirmed + runtime-reachable) first. "Test gate"
names an existing command/workflow in that repo; nothing here was run or
pre-applied by this card.

### F3-1 — airunnerdesktop: uncap Starlette/FastAPI (coupled, biggest reachable set)
- Packages: `fastapi==0.115.0` → current 0.1xx/1.x line that admits
  Starlette ≥1.3.1; `starlette 0.38.6` (`<0.39` cap) → **1.3.1+**
  (7 dedup vulns; intermediate fixes 0.40.0/0.47.2 close only some).
- Bump type: **major** (Starlette 0.x→1.x; FastAPI minor-but-coupled).
- Where: `services/setup.py:86-92` (the cap is deliberate — recheck the
  P02 comment there when lifting it).
- Test gate: `pytest services/tests` (repo `testpaths`), plus the HTTP
  surface/TestClient tests named at `services/setup.py:54`.

### F3-2 — airunnerdesktop: cryptography exact pin
- Packages: `cryptography==46.0.7` → **50.0.2** (match airunnerweb's pin;
  tool fixes: 48.0.1/49.0.0/50.0.0 across 4 dedup vulns).
- Bump type: **major** (46→50; usually ABI/API-compatible, verify).
- Where: `services/setup.py:175`.
- Test gate: `pytest services/tests`; auth/JWT-touching tests specifically.

### F3-3 — airunnerdesktop: exact-pin majors/minors (Scrapy, Datasets, langgraph chain)
- Packages: `scrapy==2.14.2` → 2.17.0 (**minor**; 1 vuln fixed, note
  `PYSEC-2017-83` has no listed fix — review reachability);
  `datasets==4.0.0` → 5.0.1 (**major**);
  `langgraph==1.0.8` → 1.2.14 + `langgraph-prebuilt` to match
  (**minor**, mirrors airunnerweb) to uncap `langgraph-sdk 0.3.15` → 0.4.4+.
- Where: `services/setup.py:140,191-192,250`.
- Test gate: `pytest services/tests`; dataset/crawler and
  langgraph runtime smoke tests if present in that tree.

### F3-4 — airunnerdesktop: patch/minor sweep + rebuild both venvs
- Packages: `black==26.3.1`→26.10.1 (minor), msgpack→1.2.3 (patch),
  pyasn1→0.6.5 (patch), pypdf→6.21.4 (patch, floor already allows),
  tornado→6.6 (minor), setuptools→84.1.0 (minor),
  `filelock`→4.2.1 and `fsspec`→2026.6.0 (**major**, transitive — check
  what constrains them), twisted→26.4.0 (minor; 8 of 9 vulns only have a
  `26.10.0rc1` pre-release fix — take 26.4.0 and track the rc).
- Also in this slice: rebuild `venv/` from current pins (clears the 39
  stale-pillow vulns; pin is already `pillow==13.0.0`), decide whether
  `venv/` or `.venv/` is canonical, delete/refresh the other, and add
  pip-audit to whichever survives so §2 can be re-run in one command.
- Test gate: `pytest services/tests`, then re-run
  `venv/bin/pip-audit --format json` and attach the delta.

### F3-5 — airunnerdesktop: no-fix advisories (accelerate, diskcache)
- `accelerate==1.14.0` (`PYSEC-2026-3804`, checkpoint `weight_map` path
  traversal) and `diskcache==5.6.3` (`PYSEC-2026-2447`) have **no fixed
  release**. Slice is a reachability review, not a bump: confirm no
  untrusted checkpoint indexes are loaded; for diskcache, either document
  an `--ignore-vuln` exception like airunnerweb's ML profile or show the
  slim/production profile excludes it.
- Test gate: `pytest services/tests` + written exception note (or
  removal) reviewed with the change.

### F3-6 — capsize-platform + capsize-social: lockfile-only fixes
- capsize-platform: `certifi 2026.7.22` → **2026.10.18** in `uv.lock`
  (calver patch-level, transitive; e.g. `uv lock --upgrade-package certifi`
  in the fix card — not run here).
  Test gate: `just ci` (lint, typecheck, test, build, published-consumer).
- capsize-social: relock (`uv.lock` currently fails `--locked`), confirm
  the diff is the expected capsize-commons pin change only, then re-audit
  the *locked* set (this card could only audit the venv).
  Bump type: lockfile-only (no manifest range change intended).
  Test gate: `just ci` (lint, typecheck, test, build).

### F3-7 — airunner (airunnerweb): verify fresh-resolve Python posture; close the Dependabot gap
- No pin bumps expected (manifest already fixed — §1 table). Slice:
  (a) rebuild the stale `venv/` from `server/package_metadata.py` or
  delete it if the CI container flow makes it redundant;
  (b) run the repo's own `scripts/ci-python-production-audit.sh` +
  `ci-python-dependency-audit.sh` (as `dependency-scan.yml` does) and
  record whether transitive `filelock` (needs 4.x, **major**),
  `virtualenv`, and the `setuptools>=83` floor resolve clean — bump the
  setuptools floor to `>=84.1.0` if the resolve still lands on 83/84.0;
  (c) export the GitHub Dependabot alert list (13: 5H/7M/1L at last push),
  map each alert to a manifest this card did/didn't cover, and file/open
  fix cards for any high that survives — the "5 high" is **unverified**
  until this is done.
- Test gate: `dependency-scan.yml` (or its two audit scripts locally in
  the container wrapper); server `pytest` per `server/pyproject.toml`
  defaults (excludes eval/integration/slow/gpu).

### F3-8 — airunner: client minimatch/eslint chain (dev-only, moderate)
- Packages: root cause `minimatch 10.2.5` → **≥11.0.1** (transitive
  **major**). Vehicle: bump `eslint`/`@eslint/js` within the current
  10.x line and `typescript-eslint` 8.60.1 → latest 8.x (**patch/minor**);
  if the tree still resolves minimatch <11, add an npm `overrides`
  entry — **do not** take npm's suggested downgrade to `@eslint/js@9.39.5`.
  `eslint-plugin-react-refresh` has no direct fix; it clears when eslint does.
- Priority is low (lint-time only, moderate, passes the repo's
  `--audit-level=high` CI gate) — bundle with F3-7 or do standalone.
- Test gate: in `client/`: `npm test` (vitest), `npm run lint`,
  `npm run build` (`tsc -b && vite build`); then `npm audit` shows 0.

### F3-9 — All repos: give every repo a working scanner (the structural finding)
- Only airunnerdesktop can pip-audit locally today; Trivy/Grype are absent
  everywhere locally; capsize-platform/capsize-social/socialmedia have no
  dependabot config; the two dependabot configs that exist ignore npm,
  Docker, and Actions. Slice per repo:
  add `pip-audit` to dev dependencies (capsize-platform, capsize-social,
  socialmedia, airunner desktop `.venv`), add/fix `dependabot.yml`
  (pip + npm where present + docker + github-actions), and for
  socialmedia also create `.github/workflows/` CI (it has none) running
  at least the test suite + a weekly `pip-audit -r requirements.lock`,
  and pin pytest in `requirements-dev.txt`.
- Test gates: airunner `dependency-scan.yml` (extend, don't replace);
  capsize-platform `just ci`; capsize-social `just ci`;
  socialmedia `pytest tests/` (new workflow must prove it runs);
  airunnerdesktop `pytest services/tests`.
- Note: socialmedia + capsize-social need **no dependency bumps**
  (0 findings); this slice is guardrails only.

## Unresolved / not covered

- GitHub Dependabot alert details (no API access here) — esp. airunnerweb's
  "5 high" (F3-7c). Whether Dependabot *alerts* are even enabled for
  capsize-platform / capsize-social / socialmedia is unknown server-side.
- pip-audit severities for Python findings (tool doesn't emit them);
  reachability/exploitability was not assessed beyond pin/manifest checks.
- airunnerdesktop `.venv` environment (no in-place scanner; `-r` audit
  fails on torch `+cu129` local versions and a resolver conflict).
- Local/private packages stripped from `-r` audits (workspace editables,
  `capsize-activitypub`, `capsize-auth`, `capsize-bluesky`,
  `capsize-commons`, `facehuggershield`, CUDA torch builds, and the 8
  pip-audit-skipped desktop packages) — unscanned, not cleared.
- Container/OS packages (no local Trivy/Grype; airunner's Trivy coverage
  is CI-only), GitHub Actions action pins, and Dockerfiles in
  airunnerdesktop / capsize-social — outside local scanner reach.
- Fresh-resolve results for floor-pinned/transitive packages
  (would require the installs this card forbade).

## Artifacts (all under /tmp, no repo writes)

`/tmp/f3_airunnerdesktop_pipaudit.json` (primary), `/tmp/f3_*_clean.json`,
`/tmp/f3_*_clean.txt`, `/tmp/f3_*_npm.json`, `/tmp/f3_*_freeze.txt`,
`/tmp/f3_*_reqs.txt`, plus matching `.err` files with tool stderr / count lines.
