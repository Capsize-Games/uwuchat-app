# S0 Substrate Spike — Embedded Postgres+pgvector vs SQLite Port

Status: READ-ONLY spike. No repo edited. Decision evidence for
[LOCAL_NODE_PACKAGING.md](/home/joe/Projects/airunner/projects/uwuchat/LOCAL_NODE_PACKAGING.md)
§1.1 / S0 (line 653) and §6 acceptance test.
Repos: **AR**=`/home/joe/Projects/airunner`,
**ARD**=`/home/joe/Projects/airunnerdesktop`.
Scope counted: AR `server/src` (engine), AR `projects/uwuchat/server`,
AR `extensions/` (auth in the local login path), ARD
`services/src/airunner_services`. Tests, `dist/`, `.worktrees/`,
vendored `vendor/` dictionaries excluded from counts unless stated.
Every count below is from opened bodies or a stated `rg` count over
that scope on 2026-10-31. Anything not in a repo body is labelled
**[UNKNOWN]** — no web sources were used.

## Verdict (summary; evidence follows)

**Recommend: SQLite port for the one-install Local Node,
single-tenant only. Do not embed Postgres.**

The premise behind "embedded Postgres is the smaller slice"
(LOCAL_NODE_PACKAGING §1.1:174-181) no longer holds in the current
tree:

1. The FHE migration already removed 3 of the 4 pgvector columns.
   Exactly **one live `Vector` column** remains
   (`document_chunks.embedding`), with **one live cosine query**.
2. All FHE embeddings are already DB-agnostic: serialized CKKS
   ciphertext in `LargeBinary`, scored **in-process**, capped at
   100 candidates. They port for free.
3. `JSONB` is 7 columns with **zero JSON-operator queries** in
   runtime code. `ARRAY`: 0. `TSVECTOR`/full-text: 0.
4. There is **no embedded-Postgres machinery anywhere** in either
   repo (0 hits for `initdb`/`pg_ctl` outside this spike's input
   doc), and the existing sidecar staging only stages **single
   files**. Postgres+pgvector is a per-OS binary *tree* plus a
   per-major-version data-dir upgrade problem — all of it to
   serve one replaceable cosine query.
5. The services daemon already runs this exact shape in
   production packaging: SQLite + WAL, Alembic, pre-migration
   snapshot/rollback, a durable in-process job table (no
   Celery/Redis), and numpy brute-force vector indexes persisted
   as files. The port reuses proven machinery; embedded Postgres
   invents new machinery on 3 OSes.

The real SQLite cost is not column types. It is (a) the
114-revision Alembic chain, and (b) schema-per-tenant
(`search_path`) machinery. Both are avoided, not ported: fresh
Local Nodes get a **squashed SQLite baseline** (create from ORM
metadata, stamp head), and the Local Node runs the **existing
`AIRUNNER_DB_TENANCY=single` mode**, which already bypasses all
tenant-schema SQL. Hosted/compose Postgres stays untouched via
SQLAlchemy type variants. Slices in §5.

---

## 1. Inventory — Postgres-only surface in the UwUChat runtime path

### 1.1 "Postgres-only" claims vs enforcement

| Claim | Body | Reality |
|---|---|---|
| "PostgreSQL only" | `server/src/airunner_engine/database/session.py:1`; `database/db/engine.py:4` "PostgreSQL only (web-only deployment)" | Docstrings. `create_configured_engine` (`db/engine.py:14-16`) is a pass-through to `create_engine(db_url)` — dialect-neutral. |
| `AIRUNNER_REQUIRE_POSTGRES=1` fail-fast | Set in `docker-compose.yml:100,238,283,326`; documented `extensions/auth/SETUP.md:29`, `ARCHITECTURE.md:127,172` | **No enforcement code found**: 0 hits for `REQUIRE_POSTGRES` in any `.py` under `server/src`, `projects/uwuchat/server`, `extensions/`. Setting it today changes nothing in-process [searched scope]. |
| Default URL is Postgres | `conf/__init__.py:167-177` `_build_db_url()` builds `postgresql+psycopg://…` when no explicit URL | An explicit URL is returned as-is (`:168-170`, only `postgresql://`→`+psycopg` normalisation `:156-165`). A `sqlite:///` explicit URL passes through unchanged. |
| Tenancy requires Postgres | `session.py:41-55` `_is_postgres()`, `is_multitenant()` | Only gates *multi*tenant. Default `DB_TENANCY_MODE="single"` (`conf/default_settings.py:43`); compose overrides to `multi` (`docker-compose.yml:99`). In single mode `session_scope()` (`session.py:325-374`) executes **no** PG SQL: no `CREATE SCHEMA`, no `SET LOCAL search_path`. |
| Deps | `server/src/airunner_engine.egg-info/requires.txt:8-9` `psycopg[binary]>=3.2.0`, `pgvector>=0.3.6`; `[all]` `celery[redis]`, `redis` | `pgvector` Python pkg is only needed for the one `Vector` type + historical migrations (see 1.2). |

### 1.2 pgvector / Vector — the headline number is 1

Live (non-migration, non-test) sites:

| # | Site | What |
|---|---|---|
| 1 | `database/models/document_chunk.py:3` `from pgvector.sqlalchemy import Vector`; `:42` `embedding = Column(Vector(EMBEDDING_DIM), nullable=False)` (`EMBEDDING_DIM=1024`, e5-large, `:15-16`) | **The only live Vector column** in 94 engine model files (recursive count) + 16 UwUChat project model files + auth models. |
| 2 | `llm/managers/agent/pgvector_store.py:159-166` `DocumentChunk.embedding.cosine_distance(...).order_by(distance).limit(k)` | **The only live pgvector query.** Callers: `pgvector_store.py:180-189`, `llm/managers/agent/retriever.py:24,75`, `llm/managers/agent/mixins/rag_search_mixin.py:117`. Writes: `pgvector_store.py:109-147` (delete-by-doc then `add_all`). |
| 3 | `llm/managers/prompt_builder/per_turn_bridge_semantic.py:61-71` `ConversationTurn.embedding.cosine_distance(...)` + `.embedding.isnot(None)` | **Dead code.** `ConversationTurn` has no `embedding` attribute any more (`database/models/conversation_turn.py:48` is `embedding_enc LargeBinary`; column dropped by migration `f2b3c13e6a1p`). Attribute access raises, swallowed by `except Exception: pass` (`:103-104`). Semantic bridge silently no-ops **on Postgres today too**. Adjacent bug — file a ticket; do not count it as a port cost, count it as a pre-existing defect either substrate inherits. |

Everything else matching `pgvector|Vector(|cosine_distance`
(82 non-test hits total) is comments/docstrings about the removed
columns, the duck-typed embed helpers in `pgvector_store.py:63-94`
(dialect-neutral: prefix + call embedder), or Alembic history:

- Historical `Vector` in migrations: `f2b3c13e6a1h:12,126`
  (email), `f2b3c13e6a1i:12,42` (entities), `f2b3c13e6a1n:18,58`,
  `be9c1a2d3e83` (conversation turns) — each later dropped:
  facts `f2b3c13e6a1o`, turns `f2b3c13e6a1p`, email chunks
  `f2b3c13e6a1q`, entity `f2b3c13e6a23`.
- `CREATE EXTENSION IF NOT EXISTS vector`: exactly **1**,
  `alembic/versions/be9c1a2d3e4f_initial_schema.py:105`.
- HNSW: created in `be9c1a2d3e83:46-50`, `f2b3c13e6a0w:55-63`,
  `f2b3c13e6a1n:89-91`; the fact/turn/email ones are dropped by
  the FHE migrations above. Only `ix_dc_embedding_hnsw`
  (`f2b3c13e6a0w:61-63`, on `document_chunks`) is still live.
- FHE replacement columns (all `LargeBinary`, dialect-neutral):
  `knowledge_fact.py:57`, `conversation_turn.py:48`,
  `email_body_chunk.py:42` (`embedding_enc`), plus
  `fhe_key_material.py:38,43`. Search is in-process:
  `knowledge_rag/_fhe.py:52-57,81-95` (SQL pre-filter on plaintext
  columns only → cap → score), `utils/crypto/fhe_search.py:25`
  `FHE_CANDIDATE_CAP=100`, ciphertext form
  `utils/crypto/fhe_helpers.py:171-175` (`CKKSVector.serialize()`).

### 1.3 JSONB / JSON / arrays / full-text

| Feature | Count (live models) | Sites |
|---|---|---|
| `JSONB` columns | **7** | `chat_session.py:44` key_topics; `conversation_event.py:52` payload; `document_chunk.py:41` chunk_metadata; `email_stats.py:28` top_contacts; `openrouter_model.py:38` providers_json; `pipeline_config.py:26-31` overrides; `post.py:23` context_snapshot. Imports: 7 files `from sqlalchemy.dialects.postgresql import JSONB`. |
| Generic `JSON` columns | 28 `Column(JSON…` hits in engine models (e.g. `chatbot.py:107-133` ×9, `user.py:24`, `conversation.py:63`) | Already portable (SQLAlchemy `JSON` = TEXT-backed on SQLite). |
| JSON operators in runtime queries (`->>`, `@>`, `jsonb_*`, `.contains` on JSONB) | **0** found filtering on any JSONB column; only `jsonb_build_object` inside one migration (`be9c1a2d3e62:31`). Values are read/written whole as Python dicts/lists (e.g. `pgvector_store.py:97-102,214-227`). | — |
| `postgresql.ARRAY` / `ARRAY(` | **0** | — |
| `TSVECTOR`, `to_tsvector`, tsquery | **0** | Fact search is in-memory TF-IDF over decrypted rows (`knowledge_search.py:47-75,186-198`; `knowledge_rag/_tfidf.py:15-90`) precisely because ciphertext can't be SQL-searched. No FTS to replace. |
| PG `UUID(as_uuid=True)` | **1** | `conversation_event.py:16,32-37` (Python `uuid.uuid4` default; no DB-side generation at runtime). |
| `gen_random_uuid()`, `'[]'::jsonb`, `::text` casts | Migrations only: `f2b3c13e6a0f:27`, `be9c1a2d3e65:27`, `f2b3c13e6a0l:77,138`, `postgresql_using=…::text/::jsonb` ×7 total | Baseline-squash (§2.3) makes these moot for fresh nodes. |

### 1.4 Other PG-specific SQL / dialect behaviour (runtime, non-migration)

| Feature | Count | Sites (file:line) |
|---|---|---|
| Tenant schemas: `CREATE SCHEMA`, `SET LOCAL search_path`, `-csearch_path=` URL option | engine `session.py:79,195,356,363`; auth `extensions/auth/server/routes.py:484,512`, `routes_admin.py:429` (`DROP SCHEMA … CASCADE`); URL builders `session.py:70-89`, `setup_migrations.py:460-480` | All reachable **only** in multi mode / tenant provisioning. Single mode: `_tenant_key()` returns `"default"` (`session.py:58-60`), `_ensure_tenant_ready` returns immediately (`:176-177`). Auth provisioning (`routes.py:469-497 _provision_tenant`) is the exception — see §2.4. |
| `public` schema qualification | `pipeline_config.py:19` `__table_args__={"schema":"public"}` + `__public_schema__=True`; UwUChat `models/discord_gateway_server.py:29`, `discord_gateway_channel.py:20`, `discord_gateway_message_log.py:29`, `code_credit_transaction.py:27` (all `{"schema":"public"}`); auth `Account` `extensions/auth/server/models.py:36-37,49` + `__public_schema__` models (promotion/waitlist/stripe/password-reset) | SQLite has no `public` schema. `public_session_scope()` itself is just a second engine on the same URL (`session.py:302-322,380-392`) — portable once schema qualifiers are variant-gated. |
| `INSERT … ON CONFLICT … RETURNING` (PG insert) | **2 statements** | `projects/uwuchat/server/email/contacts.py:14` `pg_insert`, `:98-114` `on_conflict_do_update(...).returning(...)`; `.returning` also `projects/uwuchat/server/code_credits_service.py:93`. (Plus `ON CONFLICT DO NOTHING` for alembic_version in `setup_migrations.py:524`.) |
| `SELECT … FOR UPDATE` (`with_for_update()`) | **8** | `capsize_identity/persona_identity.py:90,95`, `unlock_service.py:38`, `identity_service.py:33`; auth `stripe_event_dedup.py:88`, `recovery_service.py:63,166`, `waitlist_service.py:111`. |
| ILIKE | 8 live query sites (+ comments explaining non-use on ciphertext) | `knowledge_search.py:183,241`; `tools/calendar_tools/{delete.py:27,update.py:33,list.py:77}`; `productivity_snapshot.py:154`; `extensions/conversation_inspector/server/routes.py:299-300`. SQLAlchemy renders `.ilike()` per-dialect; SQLite behaviour must be **verified by test** (§5 S1b) — not asserted here. |
| Raw `text()` / `exec_driver_sql` in DB layer | `session.py:195,356,363` (multi only); `setup_migrations.py:96,287,323,412-436,511-524`; `setup_shared/setup_public` schema extraction | Setup/repair path only — see 1.5. |
| Advisory locks / `SKIP LOCKED` / `DISTINCT ON` / `string_agg` in runtime | **0** (one `array_agg` over `pg_catalog` inside migration `f2b3c13e6a1s:85,109`) | Conversation write-locking is already in-process striped `threading.Lock` (`database/conversation_locks.py:24-40`) — the single-process assumption is already in the codebase. |
| Connection pooling tuned for PG | `session.py:210-236` pool 20+40, `prepare_threshold=None` (multi only) | ARD services passes the **same** pool kwargs on SQLite (`airunnerdesktop/services/.../database/session.py:188-213`) — evidence this block is portable; SQLite needs `check_same_thread` + pragmas instead (§2.5). |

### 1.5 Migrations & setup machinery — the actual port cost

- **114** engine Alembic revisions
  (`database/alembic/versions/*.py`) + **17** auth-extension
  revisions. 25 files use `op.execute(` (74 calls); 25 files
  mention PG types (`JSONB|Vector|postgresql`); `postgresql_using`
  ×7; `batch_alter_table` **0**; `dialect.name` guards **0**.
  Raw DDL embeds `JSONB`, `UUID DEFAULT gen_random_uuid()`,
  HNSW, `to_regclass()` probes. **Replaying this chain on SQLite
  will fail early and often. Do not port revision-by-revision.**
- Runtime setup is PG-shaped beyond Alembic:
  `setup_database.py:51-92` → `setup_migrations.py` stamp-and-skip
  fast path (`:34-66`), `_ensure_alembic_version_table` with
  schema-qualified DDL (`:82-103`), `_materialize_missing_columns`
  hardcodes the PG dialect for type compilation (`:236-238`
  `from sqlalchemy.dialects.postgresql import dialect`) and
  `information_schema.columns` probes (`:264-288,420-443`),
  `_repair_email_message_column_types` uses
  `ALTER COLUMN … TYPE TEXT USING col::text` (`:411-417`).
- But note the escape hatch already in use for tenants:
  `_repair_application_schema` **creates missing tables from ORM
  metadata** (`Base.metadata.create_all`, `:200-213,354-369`)
  and stamps heads without replaying DDL (`:483+`). A SQLite
  baseline built the same way is consistent with existing
  practice, not a new invention.
- Alembic `env.py` is dialect-neutral (`engine_from_config`,
  `compare_type=False`) — future SQLite revisions can run
  through the same env once models are variant-typed.

---

## 2. What a SQLite port must replace

Design rule: **one codebase, two dialects.** Hosted/compose keeps
Postgres+pgvector exactly as today; the Local Node sets
`AIRUNNER_DATABASE_URL=sqlite:///<data>/airunner.db` +
`AIRUNNER_DB_TENANCY=single`. Every replacement below is a
`with_variant` / dialect-branch at the existing site — no forked
models.

### 2.1 Vectors (the only real design choice)

Replace `document_chunks.embedding Vector(1024)` +
`cosine_distance` (sites §1.2 #1-2) with one of:

| Option | Shape | Evidence / cost |
|---|---|---|
| **(Recommended v1) BLOB + in-process numpy** | `embedding` becomes `LargeBinary` holding `float32[1024]` bytes (`ndarray.tobytes()`), PG variant keeps `Vector`. `similarity_search_by_vector` loads candidate rows (already filtered by `doc_id` when given), `np.frombuffer` → normalize → `scores = matrix @ q` → top-k. | This is **exactly** ARD's shipping pattern, twice: `DocumentVectorIndex` (`airunnerdesktop/services/.../llm/managers/agent/vector_index.py:85-110,146-160` — normalize rows, `subset @ normalized_query`, argsort; persists `embeddings.npy`+`documents.json`) and `CompanionEmbeddingIndex` (`llm/companion/embeddings.py:107-199` — same scoring `:164-186`, plus model-identity guard `:55-77` worth copying: refuse mixed embedding spaces). FHE search in the engine already accepts brute-force-with-cap (`FHE_CANDIDATE_CAP=100`). For a single user's KB this is honest v1 scope; add an explicit candidate cap + "index too large" surface rather than silent slowness. No new native dependency on any OS. |
| sqlite-vec (`vec0` virtual table) | Loadable SQLite extension (`.so/.dll/.dylib` per OS/arch), `CREATE VIRTUAL TABLE … USING vec0(embedding float[1024])`, KNN in SQL. | **0 presence in either repo** (searched `sqlite-vec|sqlite_vec|vec0`). It is *one* native file per OS — stageable like `llama-server` (§3) — but it is a new supply-chain artifact (source, pin, license, signing) to solve a problem v1 may not have. Defer behind a measured chunk-count/latency threshold (owner decision D2, §6). Design the BLOB layout so a later `vec0` table can be backfilled from it without re-embedding. |
| Keep pgvector semantics via embedded PG | §3 | Rejected: whole-DB cost for one query. |

Also required, either way:
- Delete or re-point the dead `per_turn_bridge_semantic.py:61-71`
  query at the FHE path (or remove the feature claim). It must
  not be "ported" — it does not work today.
- `DocumentChunk` docstring/`knowledge.py:1,36` "PostgreSQL +
  pgvector" wording becomes dialect-aware.

### 2.2 FHE embeddings — nothing to replace

Storage form (already portable): serialized TenSEAL `CKKSVector`
bytes in `LargeBinary` (`fhe_helpers.py:153-175`), per-account
key material likewise (`fhe_key_material.py:38,43`). Scoring is
in-process dot products after SQL pre-filter on plaintext
columns (`knowledge_rag/_fhe.py:81-95,144-155`,
`fhe_search.py:29-104`). SQLite stores the same bytes; the same
code runs. **Packaging unknown, not DB unknown:** whether a
`tenseal` wheel/native build exists for each target OS/Python in
the frozen bundle is **[UNKNOWN]** from local evidence
(`fhe_helpers.py:290-304` only proves a Docker-image expectation).
Whoever builds S5 must prove `import tenseal` in the frozen
bundle per OS or scope FHE features off with an explicit UI
state (D5, §6). This risk is identical under embedded Postgres.

### 2.3 Types, DDL, migrations

| Item | Replacement |
|---|---|
| 7× `JSONB` (§1.3) | `JSON().with_variant(JSONB(), "postgresql")` per column (or a shared `JSONVariant` type in `database/db/` next to `column.py`). No query changes: no JSON operators in use. SQLite `JSON` stores TEXT; Python-side dict/list behaviour unchanged via SQLAlchemy. |
| 1× PG `UUID` (`conversation_event.py:32`) | `Uuid` (SQLAlchemy generic) or `String(36)` with variant; default already Python-side `uuid.uuid4`. |
| 114+17 revisions | **Squash for SQLite only:** new baseline revision (or `setup_database` branch) that `create_all`s from variant-typed metadata in dependency order, creates the HNSW-replacement = nothing (no vector index), then stamps all heads. Precedent: tenant stamp-and-materialize (`setup_migrations.py:57-66,200-213,483+`). PG chain untouched for hosted. All *future* migrations must be written dialect-portable (`batch_alter_table` for ALTERs — currently 0 uses — and no raw PG DDL without a `dialect.name` branch). Add a CI lint/grep gate for new `postgresql_using`/`op.execute` DDL. |
| `setup_migrations.py` repair path | Branch the three PG-only helpers: dialect for `_materialize_missing_columns` from `engine.dialect` not hardcoded PG (`:236`); `information_schema` probes → inspector (services' `_repair_application_schema` uses `inspect(engine).get_table_names()` on SQLite, ARD `setup_database.py` repair section); `_repair_email_message_column_types` `USING ::text` → SQLite column type affinity makes it a no-op (skip when not PG). |
| `ON CONFLICT … RETURNING` (2 stmt), `.returning` (1 more) | Use dialect insert: `sqlalchemy.dialects.sqlite.insert` vs `postgresql.insert` chosen by bind dialect (both support `on_conflict_do_update` in SQLAlchemy 2.0, pinned `sqlalchemy==2.0.38`). RETURNING support depends on the bundled SQLite library version — **[UNKNOWN]** until proven in the frozen runtime; fallback = `session.flush()` + re-query by unique key in `contacts.py` / read-back in `code_credits_service.py`. Gate with a test, not an assumption. |
| `with_for_update()` ×8 | On SQLite SQLAlchemy silently ignores `FOR UPDATE` (renders nothing) — semantics change from row-lock to DB-write-lock. For a single-user node behind WAL + one writer thread (§4) that is acceptable, but each site's race (waitlist/recovery/dedup) must be re-argued as "serialized writer" in S1c review, not waved through. |
| ILIKE ×8 | Prove per-site with tests on SQLite (case-insensitivity for ASCII vs Unicode e.g. calendar titles). If a site needs Unicode-insensitive match, do it Python-side like TF-IDF fact search already does. |
| Boolean/DateTime server defaults (`sa.func.now()` ×~30 in migrations, `sa.text("true")` etc.) | Baseline-only concern: model `default=` (Python-side) already covers most (`base.py` created/updated/deleted). Audit baseline diff vs PG schema with an inspector-based schema-parity test. |

### 2.4 Tenancy & the `public` schema — constrain, don't port

Local Node = `AIRUNNER_DB_TENANCY=single` (already the code
default, `default_settings.py:43`). Required work:

- `{"schema":"public"}` qualifiers (5 models, §1.4) and
  `__public_schema__` handling: on SQLite, translate to *no
  schema* (single file holds both "public" and "tenant"
  tables). `public_session_scope()` already opens the same URL
  (`session.py:317-321`) so it degrades to a second session on
  the same file — correct for single-tenant.
- Auth tenant provisioning `extensions/auth/server/routes.py:469-512`
  (`CREATE SCHEMA` + per-tenant `setup_database` + seed) and
  `routes_admin.py:403-431` (`DROP SCHEMA CASCADE`): in single
  mode these must short-circuit to "account row + seed in the
  one schema; delete = delete account's rows". The account's
  `tenant_schema` string (`models.py:49`) stays as an opaque
  key. **This is the sharpest edge in the port**: multi-account
  isolation on one Local Node would then rely on app-level
  tenant filtering, not schema isolation. Owner must confirm
  the Local Node account model (D4, §6): one household account
  (recommended v1 claim) vs multiple local accounts sharing
  tables.
- JWT `tenant` claim / middleware mapping
  (`extensions/auth/server/middleware.py:124-130`) is string
  plumbing — unchanged.

### 2.5 SQLite runtime configuration (copy ARD, verbatim where possible)

- Engine connect event: `PRAGMA journal_mode=WAL`,
  `PRAGMA busy_timeout=5000` — ARD
  `database/db/engine.py:11-36`. Add `PRAGMA foreign_keys=ON`
  (ARD `database/db/foreign_key.py:25` shows dialect-aware FK
  handling exists there; engine models rely on
  `ondelete="CASCADE"` e.g. `document_chunk.py:33` — SQLite
  ignores FK cascades unless the pragma is on: **must-fix**).
- `check_same_thread=False` + a bounded pool for the file DB;
  single writer discipline via the job runner (§4).
- Parent-dir creation + `0600` file perms: ARD
  `setup_database.py:55-74` (`_ensure_sqlite_parent_dir`,
  `_restrict_sqlite_file_permissions`), `session.py:123-129`.
- Pre-migration snapshot + restore-only-at-same-heads: ARD
  `database/upgrade_backup.py:1-6,49-55,108-120`
  (`VACUUM INTO` snapshot, sha256 manifest). This *is* the
  LOCAL_NODE_PACKAGING §1.5/§3 backup contract, already built
  for SQLite and **only** for SQLite (`:54` raises otherwise).
- Default URL: services resolves `sqlite:///<base>/data/airunner.db`
  (`airunnerdesktop/README.md:423`; `debian/vendor/airunner_common/settings.py:514-522`).
  Local Node should set the explicit URL in its installer-owned
  env (data dir per LOCAL_NODE_PACKAGING §3), not change the
  engine's PG default for hosted.

---

## 3. Embedded-Postgres option — what the repo evidence actually supports

### 3.1 Binary distribution shape, from existing machinery

What exists (all ARD services packaging, the template
LOCAL_NODE_PACKAGING §0.3/§1.2 adopts):

- PyInstaller `onedir` bundle spec
  (`packaging/linux/services-bundle-spec.toml:41` `mode="onedir"`),
  native sidecars declared at `:352-369` (`llama-server`,
  `whisper-server`) resolved as `$AIRUNNER_BUNDLE_ROOT/bin/<name>`
  (`runtimes/bundled_runtime_paths.py:14-58`: env override →
  bundle `bin/` → next-to-Python → PATH; Windows `.exe` suffix
  handled `:90-94` in the copy opened).
- Staging: `packaging/linux/stage-sidecars.sh` — extracts a
  pinned tarball, `find -name <name>` for **one file per
  sidecar**, `install -m755` into `bin/`, then atomically
  extends `bundle-manifest.json` with each file's sha256
  (fail-closed on missing/duplicate). Proven artifacts on this
  machine: `build/runtime-sidecars/linux/bin/llama-server`
  (17M), `whisper-server` (3.0M) — single static-ish binaries.
- Per-user install/upgrade/uninstall with `versions/<ver>` +
  `current` symlink swap and data outside `versions/`
  (LOCAL_NODE_PACKAGING §0.3 summary of `install.sh`/`upgrade.sh`).
- Companion installers: AppImage + .deb (Linux), Inno per-user
  (Windows), **macOS: nothing** (LOCAL_NODE_PACKAGING §0.2).

What Postgres+pgvector would need, measured against that shape:

| Requirement | Fit with existing machinery |
|---|---|
| Not one binary: `postgres`, `initdb`, `pg_ctl` (+ `pg_dump`/`pg_restore` for backup/upgrade), `share/` tree (timezone data, `*.control`/`*.sql` for the `vector` extension), `lib/` with the pgvector shared library, locale data. Relocatability depends on the build being made relocatable. | **Does not fit** `stage-sidecars.sh` as written (single-file `find`/`install`). Needs a new tree-staging variant: stage a directory, manifest every file, verify tree at bundle-verify time. Doable, but it is new machinery, not reuse. |
| One build per OS×arch: Linux x86_64 (glibc floor of the build host becomes the support floor), Windows x64, macOS arm64 (+ later Intel). pgvector must be compiled per Postgres **major** version per OS. | No build/source for any of these exists in either repo: 0 hits for `initdb|pg_ctl|embedded-postgres` in AR+ARD outside the design doc and one unrelated test string (`airunnerdesktop/services/tests/test_release_f13_port_owner.py:91`). Where binaries would come from (build in CI vs redistribute a third-party build), their license terms for redistribution, and their sizes are all **[UNKNOWN]** — no local source to cite. The compose image `pgvector/pgvector:pg16` (`docker-compose.yml:64-66`) proves availability *as a Docker image on Linux*, nothing about bare per-OS binaries. |
| First run: `initdb` a cluster in the data dir (encoding/locale choices), create DB/role, `CREATE EXTENSION vector`, run 114+17 migrations, then supervise `postgres` as a child (ephemeral loopback port or Unix socket; Windows has no Unix sockets in this shape — loopback port + password file). | Supervisor design (LOCAL_NODE_PACKAGING §1.1) already budgets for child supervision, but Postgres adds: refuses to run as root (breaks the .deb/`/opt` system shape if ever run via a system service; per-user is fine), stale `postmaster.pid` after crash/kill-9, WAL crash-recovery time on next start, and a second log stream. Cold-start ≤40s budget (§6) must absorb initdb (first run) / recovery (later runs) — **[UNKNOWN]** until measured on target hardware; no local numbers exist. |
| Code signing | Every `.exe/.dll` (Windows) and every binary/dylib in the `.app` (macOS notarization) must be signed. Companion is unsigned today and macOS packaging doesn't exist (LOCAL_NODE_PACKAGING §8.1-8.2 [HUMAN]). Postgres multiplies the unsigned-binary count from ~2 sidecars to dozens of files — same owner decisions, larger blast radius. |

### 3.2 Size / startup / upgrade risks

- **Size:** **[UNKNOWN]** locally. Reference points in-repo are
  only the two sidecars (17M + 3M). A Postgres+pgvector tree
  must be measured from the actual chosen build per OS before
  any installer-size claim. It is certainly the largest single
  addition to the bundle after models (which are never bundled).
- **Startup:** extra supervised process + ready-wait before the
  engine can even open sessions, vs SQLite = open a file in-
  process. The engine's `_get_engine` pool (20+40,
  `session.py:211-213`) against a per-user embedded cluster
  also needs `max_connections` headroom across
  server+job-runner processes.
- **Upgrade (the decisive risk):** a Postgres data directory is
  **major-version-locked**. Moving pg16→pg17 means `pg_dump`/
  restore or `pg_upgrade` with *both* majors' binaries present,
  orchestrated by our upgrade script, with a failure mode that
  strands a non-technical user between majors. The adopted
  upgrade contract — stage `versions/<ver>`, snapshot DB,
  migrate on first boot, roll back by re-pointing `current`
  "never downgrades a migrated DB" (LOCAL_NODE_PACKAGING
  §1.5) — is implemented today **only for SQLite**
  (`upgrade_backup.py:1-6,54`: snapshot via `VACUUM INTO`,
  restore gated on identical Alembic heads). For Postgres that
  contract needs a second implementation (dump/restore +
  major-upgrade dance), tested per OS. SQLite file format, by
  contrast, is opened by the library inside the shipped Python
  runtime; there is no server major to upgrade.
- **Backup:** "copy the data folder while stopped" works for a
  SQLite file (+`VACUUM INTO` while running). For Postgres it
  needs the server stopped *cleanly* or `pg_dump` orchestration
  (LOCAL_NODE_PACKAGING §3 already flags the dump variant as
  GAP S7 work).

Net: embedded Postgres keeps §1.5's 114 migrations and §1.2's
one query exactly as-is, and in exchange adds a per-OS native
tree, a supervised DB lifecycle, and a major-upgrade problem —
forever, for every release. That trade only made sense when
pgvector looked load-bearing across the schema. After the FHE
migration it is one column.

---

## 4. Redis / Celery disposition (same answer under either DB)

### 4.1 What actually uses them (local path)

Celery (`server/src/airunner_engine/tasks/celery_app.py:18-26,86-124`:
broker `redis/0`, backend `redis/1`, `acks_late`, prefetch 1,
queues `default,downloads,sync`; compose runs 3 processes:
worker, worker-sync, beat — `docker-compose.yml:226-352`):

- **19 `@app.task` definitions**: engine 7
  (`download_tasks.py:19,43`; `rag_tasks.py:19,44`;
  `knowledge_tasks.py:23,121,183`) + UwUChat 12
  (`email_tasks.py:47,217,448,543`;
  `email_indexing_tasks.py:135`; `periodic_tasks.py:84`;
  `headlesscode_tasks.py:125`; `headlesscode_poll_tasks.py:38,79`;
  `gpu_inference_tasks.py:28`; `random_chatbot_tasks.py:33`;
  `personal_knowledge_sync.py:207`).
- **12 `apply_async` call sites** (email sync/index fan-out:
  `email/sync_engine.py:109,174`, `email_tasks.py:191,199,506,747`,
  `periodic_tasks.py:186`; knowledge/interjection:
  `llm/knowledge_extractor.py:103`, `llm/interjection_engine.py:103`;
  headlesscode: `tools/code_tools/launch_session.py:214`,
  `headlesscode_poll_tasks.py:217`; GPU switch:
  `code_mode_service.py:120`). No Celery `chord/group/chain`
  primitives in use (fan-out is manual `apply_async` + a
  callback task, `email_tasks.py:448+`).
- **Beat schedules: 3** (`periodic_tasks.py:39-81`): email 4h
  crontab (per `connected` account), headlesscode poll every
  **2s**, personal-knowledge 900s (opt-in env only).
- `task_always_eager`: **0 hits** — eager mode is untested here;
  "just set eager" is not evidence-based.

Redis (`tasks/redis_client.py:1-15` DB map) beyond broker/backend:

| Use | Body | Why it's cross-process today |
|---|---|---|
| DEK relay (DB2, 600s TTL, read-once) | `redis_client.py:65-138`; wrap/unwrap `tasks/task_helpers.py:23-80`; store at enqueue `email/sync_engine.py:98-109` | API process holds the user's DEK; worker process needs it. **Exists only because tasks are in another process.** |
| Distributed OpenRouter limiter (sorted-set semaphore + Lua) | `cloud/distributed_limiter.py:1-26` (lanes live/bulk, per-tenant caps) | Multi-worker/multi-tenant cloud fairness. Local node default is offline/local-model (EGRESS F-3); limiter is on the *cloud* path only. |
| Job progress hashes + tenant job index (DB3) | `redis_client.py:149-230`; read by `routes/admin_jobs_routes.py:68-229`; per-sync store `email/sync_progress_store.py:49-153` | Worker writes, API reads. |
| Mailbox lock (SET NX + Lua compare-del) | `email/sync_mailbox_lock.py:22-58` | Guards Celery redelivery double-execution. Its docstring names the cause: broker visibility timeout. No broker ⇒ no redelivery duplicate. |
| Sync cancellation flag, launch-confirmation marker, embedding-recovery cooldown, headlesscode/creation event stores | `email/sync_cancellation.py:32-49`; `tools/code_tools/launch_confirmation.py:45-70`; `embedding_recovery.py:32-60`; `headlesscode_event_store.py:33-45`; `uwu_creation_event_store.py:34-46` | All are short-TTL flags/counters shared API↔worker. |

### 4.2 Disposition: replace both, under either DB choice

Do **not** ship Redis as a sidecar: it would be a third per-OS
native binary family (availability/build per OS **[UNKNOWN]**
locally) whose every local use above is an artifact of the
multi-process shape. Single-user node = one server process +
bounded in-process job runner:

- **Job runner:** DB-backed queue copied from ARD's
  `DurableCompanionScheduler`
  (`llm/companion/jobs.py:1-17` "No Celery, no Redis — one
  table plus this module"; model
  `database/models/companion_job.py`: idempotency unique key,
  `leased`+expiry, `attempts/max_attempts=3`, `run_after` for
  delay/retry; scheduler contract `llm/companion/scheduler.py`).
  Runner = 1-2 worker *threads* claiming due jobs (lease
  recovery after crash = requeue, same as services). Long jobs
  (download, RAG index, email sync, LLM knowledge extraction)
  must never run on the event loop; thread pool + the existing
  `conversation_write_lock` discipline covers write contention.
- **Task porting:** the 19 task bodies are plain functions with
  `@app.task` wrappers — register the same callables as job
  handlers keyed by their Celery names; replace 12 `apply_async`
  with `enqueue(name, args, idempotency_key, run_after)`.
  Fan-out/callback (email mailboxes) = handler enqueues
  follow-up jobs (services pattern: "one job enqueuing the
  next", `scheduler.py` MEMORY_BLEND note). Retries: lease
  `max_attempts` + backoff replaces `max_retries/default_retry_delay`.
- **Beat → in-process timers:** email 4h and knowledge 900s
  become `run_after` self-rescheduling jobs, registered **only
  when the user opts in** (F-7/F-8 defaults). Headlesscode 2s
  poll becomes a supervisor timer that's only armed while a
  session is `running` — strictly cheaper than Beat waking a
  broker every 2s forever.
- **DEK relay: delete, don't port.** In-process, enqueue captures
  the wrapped DEK in the job payload *in memory only* — better:
  handler re-enters DEK scope from the live session context
  (`task_helpers.task_dek_scope` logic without Redis). Jobs
  that arrive after logout keep today's Tier-2 skip-and-defer
  semantics. This removes a wrapped-DEK-at-rest-in-Redis
  surface entirely. (If any job must persist across restart
  *with* DEK, store the existing KEK-wrapped form in the job
  row — same crypto, DB instead of Redis.)
- **Progress/locks/flags:** job-progress → columns on the job
  row (`status/current/total/label/error`, same fields as
  `redis_client.py:159-192`); admin routes read the table.
  Mailbox lock → job idempotency key per (account, mailbox)
  makes duplicates unrepresentable. Cancellation/confirmation/
  cooldown → in-process dict with TTL (single process = the
  "cross-process" comments in `sync_cancellation.py:14-19` no
  longer apply) or job-row flags where durability matters.
- **Distributed limiter:** bypass when provider is local; for
  BYOK cloud, an in-process semaphore with the same lane caps
  (one user = per-tenant fraction is 1). Keep the Redis
  implementation for hosted behind the same interface.
- **Result backend:** nothing in the local path reads Celery
  results (progress comes from the hashes above) — drop it.

Under embedded Postgres the disposition is identical (Postgres
could even host the job table with `SKIP LOCKED`, unused today);
the DB choice does not rescue Celery/Redis, and keeping them
would add their binaries to §3's problem. **Redis/Celery
removal is therefore S1 work under both options and must not be
counted as a SQLite-port cost.**

---

## 5. Recommendation & slices (S1a…S1n)

**Decision: SQLite (single-tenant) + BLOB/numpy vectors +
in-DB job runner. No embedded Postgres, no Redis, no Celery in
the Local Node. Hosted/compose Postgres unchanged.**

Effort = card size (S ≤ ~1 day, M = few days, L = ~1-2 weeks
of focused work incl. tests). Order is dependency-first.
Each slice leaves compose/Postgres green.

| Slice | Effort | Repo + files | Done when |
|---|---|---|---|
| **S1a Dialect-variant types** | M | AR: `server/src/airunner_engine/database/models/{document_chunk,chat_session,conversation_event,email_stats,openrouter_model,pipeline_config,post}.py` (7 JSONB, 1 UUID, 1 Vector→variant); shared type in `database/db/column.py`; `database/session.py` (SQLite connect args/pragmas via `db/engine.py` — copy ARD `database/db/engine.py:18-36` + `foreign_keys=ON`); `conf/__init__.py` (no change — explicit URL already passes) | Engine imports + `create_all` on in-memory SQLite in a unit test; PG `create_all` diff empty. |
| **S1b Vector store port** | M | AR: `llm/managers/agent/pgvector_store.py` (rename-in-place to dialect-neutral store; keep `embed_*` helpers), `database/models/document_chunk.py` (BLOB float32 on SQLite variant), `llm/managers/prompt_builder/per_turn_bridge_semantic.py` (remove dead query / re-point to FHE), callers `retriever.py`, `rag_search_mixin.py` (interface unchanged). Reference: ARD `vector_index.py:146-160`, `companion/embeddings.py:164-186` | RAG index+search tests pass on SQLite (brute force, capped) and PG (pgvector); scores match within float tolerance on a fixture corpus; embedding-space identity guard rejects dim/model mismatch. |
| **S1c Query-site portability** | M | AR: `projects/uwuchat/server/email/contacts.py` (dialect insert), `code_credits_service.py` (returning fallback), 8× `with_for_update` sites (§1.4 — serial-writer argument per site in review), 8× ILIKE sites (tests), `setup_migrations.py:236,264-288,411-417` dialect branches | Targeted tests for contacts upsert, credits, calendar ILIKE pass on both dialects (test-DB guard `projects/uwuchat/server/tests/test_test_database_guard.py` extended, not bypassed). |
| **S1d SQLite baseline + setup** | L | AR: `database/setup_database.py`, `setup_migrations.py`, `setup_public.py`, `setup_shared.py` (SQLite branch: create_all baseline + stamp heads + startup rows); new squashed baseline under `database/alembic/` (SQLite-only, PG chain untouched); schema-parity test (inspector diff SQLite-baseline vs PG-head: tables/columns/indexes/uniques); port ARD `database/upgrade_backup.py` snapshot-before-migrate | Fresh `sqlite:///` data dir → `setup_database()` → full schema; parity test green; re-run is a no-op; pre-migration snapshot written on version bump. |
| **S1e Single-tenant auth** | M | AR: `extensions/auth/server/routes.py:469-512` (provision short-circuit in single mode), `routes_admin.py:403-431` (delete = row purge, no DROP SCHEMA), `storage.py` public/tenant session collapse check, `database/session.py` public-scope on same file; 5× `{"schema":"public"}` models (§1.4) variant-gated | Register→login→logout→delete-account on SQLite single mode; compose multi-tenant auth tests still green. Account-model claim per D4 documented in code/UI. |
| **S1f In-process job runner** | L | AR new: `server/src/airunner_engine/tasks/job_runner.py` (+ model e.g. `database/models/background_job.py`) ported from ARD `llm/companion/jobs.py` + `companion_job.py`; port 19 task bodies (`tasks/*.py`, `projects/uwuchat/server/tasks/*.py`) to handlers; replace 12 `apply_async`; timers replace Beat (`periodic_tasks.py` schedules gated off by default) | All 19 jobs run in-process in tests (enqueue→claim→succeed/fail/retry/lease-recovery); no `celery` import required when `AIRUNNER_TASK_RUNNER=inprocess`; compose Celery path still selectable. |
| **S1g Redis-surface removal (local mode)** | M | AR: `tasks/redis_client.py` + `task_helpers.py` (DEK via in-memory/job-row), `cloud/distributed_limiter.py` (in-process semaphore variant), `projects/uwuchat/server/email/{sync_mailbox_lock,sync_cancellation,sync_progress_store}.py`, `embedding_recovery.py`, `headlesscode_event_store.py`, `uwu_creation_event_store.py`, `tools/code_tools/launch_confirmation.py`, `routes/admin_jobs_routes.py` (read job table) | Local-mode boot with Redis env unset and port 6379 blocked: email sync (mock JMAP), downloads, knowledge extraction, headlesscode poll all function; no `import redis` executed in local mode (asserted). |
| **S1h Supervisor + node boot** (= packaging S1 proper) | L | AR new: `projects/uwuchat/local_node/` (supervisor: start server+sidecars, loopback bind, `node.json`, logs, health-wait); `projects/uwuchat/lifecycle.py` (no Discord/Beat by default); installer env sets `AIRUNNER_DATABASE_URL=sqlite:///<data>/airunner.db`, `AIRUNNER_DB_TENANCY=single`, `AIRUNNER_REQUIRE_POSTGRES` **unset** (it is inert anyway, §1.1 — remove from local docs), `AIRUNNER_TASK_RUNNER=inprocess`, §2 F-flag env from LOCAL_NODE_PACKAGING | `uwuchat-node` from clean data dir → `/health` 200 → register/login/chat vs local llama-server; restart preserves decrypted history; compose stack untouched/green. |
| **S1i Migration-guard CI** | S | AR: test/lint in `server/tests` (or existing check home) — new Alembic revisions must not add unguarded `postgresql_using`/raw PG DDL/`JSONB(`/`Vector(`; SQLite baseline-parity test from S1d runs in CI | A synthetic PG-only revision fails CI with a named message. |
| **S1j (conditional) sqlite-vec accelerator** | M | Only if D2 measurement triggers it. AR: `pgvector_store` successor gains optional `vec0` backend; packaging stages one extension file per OS via a `stage-sidecars`-style step (ARD reference) | KNN via `vec0` matches brute-force results on fixture; absent extension ⇒ brute-force fallback, never failure. |

Slices S1a-S1e are the substrate decision made real; S1f-S1g
are required under *either* DB (§4.2); S1h is packaging S1.
Total substrate-specific work ≈ S1a+b+c+d+e — all of it
one-time, after which per-release cost is "write portable
migrations" (S1i). The embedded-Postgres alternative swaps
S1a-e for: per-OS PG+pgvector binary sourcing/build (unknown,
§3), tree staging, cluster lifecycle in the supervisor, and a
PG-major upgrade implementation — recurring per OS per PG
major, forever.

### Acceptance test (substrate-specific; extends LOCAL_NODE_PACKAGING §6)

Fresh install, **no Docker, no system Postgres, no Redis**,
network denied (harness per §6.1). In addition to §6.2 steps
1-10, all must hold:

1. **Substrate proof:** data dir contains exactly one DB
   artifact (`airunner.db` + `-wal/-shm` while running); no
   process listens on 5432/6379 (assert via socket list);
   `AIRUNNER_DATABASE_URL` in node env is `sqlite:///` under
   the data dir; grep of process list shows no
   `postgres|redis|celery`.
2. **Core flows on SQLite:** register (S1e path) → login →
   create chatbot → two-turn local-GGUF chat → restart node →
   history decrypts (FHE `embedding_enc` rows written for
   facts/turns if tenseal present, else explicit degraded
   state per D5) → KB upload small doc → index job completes
   via in-process runner → RAG answer cites it (S1b search) →
   export portable bundle → delete account purges rows.
3. **Jobs without broker:** knowledge-extraction and download
   jobs show progress from the job table (admin jobs API);
   kill -9 the node mid-job → restart → lease expires → job
   requeues once, no duplicate side effects (idempotency key);
   no periodic email/headlesscode job exists until opt-in.
4. **Concurrency honesty:** two overlapping conversation
   appends + one RAG index running ⇒ no `database is locked`
   surfaced to the user (WAL+busy_timeout+writer discipline);
   any lock failure is a FAIL, not a retry-hidden pass —
   record counts.
5. **Upgrade/rollback:** install vN → create data → install
   vN+1 (with a test migration) → pre-migration snapshot
   exists in `backups/` with manifest → data intact → roll
   back `current` to vN: node refuses to blind-downgrade a
   migrated DB and offers snapshot restore (ARD
   `upgrade_backup` semantics), never corrupts.
6. **Cold start:** launch→`/health` 200 ≤40s on the reference
   VM (§6 floor) with DB open included; record actuals per OS.
   This number, measured here, is also the D2 trigger input
   (vector brute-force latency vs chunk count: record
   search latency at 1k/10k/50k chunks in the same run).

Failing cases land as xfail citing slice id, per §6 rule —
never as skips, never by quietly starting Docker/Postgres.

---

## 6. Decisions only the owner can make

| # | Decision | Why it's the owner's | Recommendation if unanswered |
|---|---|---|---|
| D1 | Accept permanent dual-dialect maintenance (PG hosted + SQLite local, S1i gate) vs eventually converging hosted onto one DB. | Product/ops strategy; affects every future migration author. | Ship dual; revisit only with hosted-scale evidence. |
| D2 | RAG scale promise for v1: brute-force cap (measured in acceptance step 6) vs fund sqlite-vec (S1j) now. | Performance claim users will hold us to; new native dependency + signing surface. | Brute-force with explicit cap + UI state; trigger S1j on measured latency, not speculation. |
| D3 | Local↔hosted data movement: portable bundles only (existing, `PORTABLE_BUNDLES.md`) vs a DB-level SQLite↔PG converter. | SQLite choice means no `pg_dump` path between shapes; converter is real product work. | Bundles only for v1; say so in docs. |
| D4 | Local Node account model: **one** household account (schema-isolation loss is moot) vs multiple local accounts in shared tables (isolation = app-level filtering, S1e). | Privacy claim ("your data stays yours" per person?) + auth scope. | One account for v1; multi-account is a later, separately-reviewed claim. |
| D5 | FHE/TenSEAL in the shipped node: prove per-OS frozen `import tenseal`, or ship with FHE features visibly off (facts/turns still Fernet-encrypted at rest; FHE semantic search degraded to TF-IDF, which already exists `knowledge_search.py:47-75`). | Native-dep availability is **[UNKNOWN]** locally; security-copy claim. | Attempt proof in S5 spike; default to TF-IDF fallback + honest UI copy if any OS fails. |
| D6 | Windows/macOS signing (LOCAL_NODE_PACKAGING §8.1-8.3 [HUMAN]) — unchanged by this spike, but note SQLite **reduces** the unsigned-native count to Python bundle + llama/whisper sidecars (+ tenseal), vs +dozens of PG files. | Money/accounts. | Proceed unsigned-with-honest-copy per existing plan. |
| D7 | If S1d parity test exposes PG-only *behaviour* (not just DDL) that hosted depends on, is changing hosted behaviour acceptable, or must SQLite emulate it? | Risk to the live hosted product. | Default: SQLite emulates or feature is local-degraded; hosted changes need their own review. |

## 7. Evidence index & unresolved

Opened bodies (beyond the two input docs): engine
`database/session.py`, `database/db/engine.py`,
`database/setup_database.py`, `database/setup_migrations.py`,
`database/base.py`, `database/conversation_locks.py`,
`database/models/{document_chunk,knowledge_fact,conversation_turn,email_body_chunk,conversation_event,pipeline_config}.py`,
`conf/__init__.py`, `conf/default_settings.py` (via grep),
`llm/managers/agent/pgvector_store.py`,
`llm/managers/prompt_builder/per_turn_bridge_semantic.py`,
`knowledge_rag/_fhe.py`, `tasks/celery_app.py`,
`tasks/redis_client.py`, `tasks/task_helpers.py`,
`cloud/distributed_limiter.py` (head); UwUChat
`server/tasks/periodic_tasks.py`, `server/email/contacts.py`
(upsert body), `sync_mailbox_lock.py`, `sync_cancellation.py`,
`embedding_recovery.py` (head),
`tools/code_tools/launch_confirmation.py`; auth via grep +
`models.py`/`routes.py` line-cited grep hits (provisioning
bodies were line-cited, not full-file reads — S1e must open
them fully before editing); ARD
`database/session.py`, `database/setup_database.py` (head +
repair), `database/db/engine.py`, `database/upgrade_backup.py`,
`database/models/{document,companion_fact,companion_job}.py`,
`llm/managers/agent/vector_index.py`,
`llm/companion/{embeddings,scheduler}.py`, `llm/companion/jobs.py`
(head), `runtimes/bundled_runtime_paths.py`,
`packaging/linux/{services-bundle-spec.toml (grep),stage-sidecars.sh}`;
`docker-compose.yml`; `LOCAL_NODE_PACKAGING.md` (full).

Unresolved / [UNKNOWN] carried forward:
- Per-OS Postgres+pgvector binary source, size, license,
  startup/initdb timing — no local evidence exists; only
  needed if owner overrides this recommendation.
- Bundled SQLite library version in the frozen Python runtime
  (RETURNING support, §2.3) — prove in S1c/S1h.
- TenSEAL per-OS frozen availability (D5).
- SQLAlchemy `.ilike()` rendering/semantics on SQLite per
  site — prove in S1c tests.
- Whether any *extension* beyond auth (persona/social/
  fastsearch) in the shipped extension set adds PG-only SQL —
  this spike counted engine+UwUChat+auth; S1a must re-run the
  §1 counts over the exact `AIRUNNER_EXTENSIONS` list the
  Local Node ships before freezing the baseline.
- EGRESS §10 unresolved second-hop providers — unaffected by
  substrate; Local Node defaults keep those surfaces off.

Adjacent defect found (not fixed, read-only spike): semantic
bridge queries a dropped column and silently no-ops
(`per_turn_bridge_semantic.py:61-71,103-104`, §1.2 #3). File a
ticket with this citation regardless of substrate choice.
