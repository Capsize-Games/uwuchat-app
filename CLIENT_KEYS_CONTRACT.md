# Client keys contract (card A3)

Status: server-side opaque wrapped-DEK envelope API implemented under
`/api/v1/auth/capsize/client-keys/{status,migrate,rewrap,recover}` on the
shared `server/` and Local Node route surface (`server/routes/client_keys_routes.py`).
This document states what any client or server implementation must uphold.

## Terms

- **DEK** — per-user Data Encryption Key. Random key that
  encrypts stored user content (today: `UserEncryptedText`
  columns).
- **KEK** — Key Encryption Key derived from a secret the user
  knows. A KEK only wraps (encrypts) the DEK; it never encrypts
  content directly.
- **Unlock secret** — passphrase the user enters on their own
  device to unwrap the DEK. Chosen by the user for this purpose.
- **Login credential** — whatever authenticates the user to
  Capsize Identity (OIDC) or to a local account. Proves who the
  user is; unlocks nothing.
- **Recovery key** — high-entropy secret generated on the
  user's device, shown once, kept by the user offline. Unwraps
  a second copy of the DEK when the unlock secret is lost.
- **Local node** — the UwUChat install on the user's machine.
  The only place plaintext keys may exist.

## 1. Non-negotiable properties

1. Key derivation and DEK unwrapping happen on the user's
   device only. No Capsize-operated server derives a KEK,
   unwraps a DEK, or caches a DEK.
2. The unlock secret is separate from the login credential:
   different secret, different salt, different verifier (if any).
   Compromising or resetting one must not yield the other.
3. Writes fail closed while locked. There is no global-key,
   edge-key, or plaintext fallback write for account data in
   the A3 design.
4. Losing both the unlock secret and the recovery key means
   losing the encrypted history. No support flow, admin tool,
   or server copy can restore it. The UI says this plainly
   before the user relies on it.
5. No custom cryptography. Derivation uses Argon2id; wrapping
   and content encryption use the existing Fernet construction
   unless a later, separately reviewed contract replaces it.

## 2. Key derivation on device

- On account setup (or migration, §7) the client generates a
  fresh random DEK on device.
- The client derives an **unlock KEK** from the unlock secret
  with Argon2id and a fresh random salt, then stores only the
  wrapped DEK, the salt, and the KDF parameters.
- KDF parameters are stored per account next to the wrapped
  DEK so they can be raised later without invalidating older
  wraps. (Current state: `user_envelope.DEFAULT_KDF_PARAMS` —
  time_cost 3, memory_cost 65536, parallelism 4, 16-byte salt.
  A3 keeps the stored-per-account shape; values are an
  implementation-time decision, re-measured on target hardware.)
- The client derives a second, independent **recovery KEK**
  from the recovery key (§4) and stores a second wrapped copy
  of the same DEK with its own salt and parameters.
- Unlock flow: user enters the unlock secret locally → client
  derives the unlock KEK → unwraps the DEK → holds the DEK in
  local-node process memory only (§5). A wrong secret fails
  the unwrap and unlocks nothing; there is no server round
  trip to rate-limit, so the KDF cost is the throttle.

## 3. Unlock secret is not the login credential

- Login (Capsize Identity OIDC, or local-account mode with no
  Capsize account at all) establishes identity only. A login
  password reset, an identity-provider compromise, or a leaked
  login token must not decrypt stored content.
- The products must not derive the unlock KEK from the login
  password, must not default the two secrets to the same
  value, and must not offer a "use my login password" shortcut
  that silently couples them. A user may still *choose* the
  same string; the design cannot prevent that and does not
  claim to.
- Changing the unlock secret re-wraps the DEK under a KEK
  from the new secret (new salt). The DEK and all ciphertext
  stay unchanged; no content re-encryption is needed.
- Changing the login credential touches identity only. No
  re-wrap, no key rotation.
- Current state, for contrast: today the KEK is derived from
  the login password (`user_envelope.derive_kek`) and the DEK
  is unwrapped and cached in the server process at login
  (`dek_cache`, 15-minute sliding TTL). A3 exists to replace
  exactly that coupling; §7 covers getting existing accounts
  from there to here.

## 4. Recovery key

- Generated on device at setup/migration from a CSPRNG with
  enough entropy to resist offline guessing without relying
  on KDF cost alone (format — e.g. grouped encoding with a
  checksum — is an implementation-time decision; the contract
  requires: unambiguous characters, a transcription checksum,
  and a typed-confirmation step before setup completes).
- Shown once, with a forced save/confirm step. The node never
  stores the recovery key itself — only the DEK copy wrapped
  under the recovery KEK (§2), its salt, and its KDF params.
- Recovery flow: enter recovery key on device → derive the
  recovery KEK → unwrap the DEK → user sets a new unlock
  secret → DEK is re-wrapped under the new unlock KEK. The
  recovery-wrapped copy stays valid unless the user rotates
  it.
- Rotating the recovery key (suspected exposure) re-wraps the
  DEK under a fresh recovery key and deletes the old wrapped
  copy. Note the limit: anyone who already used an exposed
  recovery key has the DEK itself, so rotation after actual
  misuse also requires DEK rotation and content
  re-encryption — a separate, explicitly confirmed operation,
  not part of routine recovery.
- No escrow: Capsize does not hold a copy, a share, or a
  reset path for the recovery key. Support can reset login;
  support cannot recover encrypted history.

## 5. What the local node stores

Persisted on the user's machine only:

| Stored | Why |
|---|---|
| DEK wrapped under the unlock KEK | Routine unlock (§2) |
| DEK wrapped under the recovery KEK | Recovery (§4) |
| Salt + KDF params per wrapped copy | Re-derive each KEK |
| Content ciphertext (encrypted columns) | The data itself |
| User-supplied provider API keys | OS keyring (see `LOCAL_ARCHITECTURE.md`) |

Held in memory only, never written to disk:

- The plaintext DEK, and only while unlocked. Locking (manual
  lock, logout, or the inactivity TTL an implementation sets)
  evicts it; locked writes fail closed (§1.3) and locked
  reads return a locked state, never ciphertext as content.
- KEKs exist only for the duration of a wrap/unwrap call.

The single-tenant persistent edge key in current code
(`data_encryption.get_edge_keyring`) is a framework-desktop
mechanism for installs with no account and no DEK source. It
is not part of the A3 account design: an A3 account's content
is never written under it.

## 6. What no Capsize server ever receives (API surface)

HTTP endpoints (`/api/v1/auth/capsize/client-keys/{status,migrate,rewrap,recover}`)
accept and return **only** opaque wrapped-DEK blobs, KDF salts, and KDF
metadata (`wrapped_dek`, `kdf_salt`, `kdf_params`). Request schemas forbid
extra fields (`extra="forbid"`), rejecting any payload containing plaintext
`unlock_secret`, `recovery_secret`, `current_password`, KEKs, or plaintext DEKs.

Under this contract, no Capsize-operated service (identity
issuer, username directory, update server, relay, bridge, or
support tooling) ever receives:

- the unlock secret, the recovery key, any KEK, or the
  plaintext DEK;
- plaintext message content, memory text, or other
  DEK-encrypted fields for storage, indexing, support, or
  observability (no prompt retention, per
  `LOCAL_ARCHITECTURE.md`);
- a wrapped DEK *together with* anything that unwraps it. (A
  future multi-device design may sync wrapped copies plus
  salts/params — opaque blobs without the secrets. That sync
  is out of scope here and needs its own contract update
  before it ships.)

Boundaries that still exist and must be stated in product
copy, not buried: Capsize Identity sees login/account
metadata (never keys or content); a user-chosen cloud model
provider (e.g. OpenRouter with the user's own key) sees the
conversation sent to it — that is the user's provider, not a
Capsize storage server, and the UI states it at the toggle;
relays/federation peers see the signed public events the user
publishes.

## 7. Migration from current envelope accounts

Current state: each account has a DEK wrapped under a KEK
derived from the login password (Argon2id, per-account salt
and params); the wrapped DEK sits in the database and the
server unwraps it at login into a process-local cache. Some
older rows may still be readable only through the logged
legacy global-key read path.

Migration is a one-time, on-device, per-account flow:

1. The user logs in (identity) and starts migration on their
   device. The client fetches the wrapped DEK, its salt, and
   its KDF params — opaque without the password.
2. The user enters the *current* account password locally.
   The client derives the old KEK on device and unwraps the
   existing DEK. The DEK itself does not change, so no
   content re-encryption is required for DEK-encrypted rows.
3. The user chooses a new unlock secret (guided to differ
   from the login password, §3). The client wraps the same
   DEK under the new unlock KEK, generates the recovery key,
   wraps a second copy (§4), and requires the user to
   confirm they saved the recovery key.
4. The client verifies both new wraps by unwrapping them
   locally. Only after verification does it store the new
   wrapped copies in the local node and mark the account
   migrated. The old password-wrapped copy is then deleted;
   until deletion, aborting leaves the old state untouched.
5. Legacy global-key rows, where they still exist, keep
   using the existing logged legacy-read path during the
   migration period and are re-encrypted under the DEK on
   next write. Migration does not silently bulk-decrypt them
   anywhere but the unlocked local node.
6. After migration the server-side DEK cache is never
   populated for that account again: login no longer carries
   the password to any Capsize key path, because there is
   none. Hosted/transition deployments must treat an
   unmigrated account as the old design (with its weaker
   §3 properties stated honestly), not as A3.

Failure rules: wrong old password → unwrap fails, nothing
changes, retry is safe. Interruption before step 4 completes
→ old wrap still authoritative. Migration is idempotent: a
migrated account re-running the flow only re-wraps.

Multi-device enrollment after migration (design requirement,
mechanism to be specified before shipping): a new device
obtains the DEK either via the recovery key (§4) or by an
explicit wrap approved from an already-unlocked device. It
never obtains it from a Capsize server.

## 8. Out of scope / not claimed

- A compromised, unlocked device: malware with the user's
  privileges can read memory and files. This contract does
  not defend against it.
- Search over encrypted content, FHE embeddings, and
  person-to-person room encryption (Matrix/Megolm per
  `LOCAL_ARCHITECTURE.md`) are separate systems with their
  own keys; this contract covers the account DEK only.
- Backup/export format. An export that includes wrapped DEKs
  plus ciphertext is consistent with §6; an export feature
  still needs its own spec (what is included, how the user
  re-imports with the unlock secret or recovery key).

## 9. Acceptance criteria for an implementation

- Tests prove: unlock/recovery derivation runs client-side;
  locked writes fail closed; wrong unlock secret and wrong
  recovery key fail without side effects; unlock-secret
  change re-wraps without changing the DEK or ciphertext;
  login-password change touches no wraps.
- An egress/log audit proves no unlock secret, recovery key,
  KEK, plaintext DEK, or DEK-encrypted plaintext is sent to
  or logged by any Capsize service (counts/IDs/states only).
- Migration tests cover: success, wrong old password, abort
  before verification, interrupted migration, re-run on a
  migrated account, and legacy-row reads staying on the
  logged legacy path until re-written.
- User-facing copy states the §1.4 loss condition and the
  §6 provider boundary at setup, not only in docs.

Open decisions for the owner at implementation time: recovery
key encoding/length, unlocked-session TTL and lock triggers,
OS-keychain storage of an unlock helper (if any), and the
multi-device enrollment mechanism in §7.
