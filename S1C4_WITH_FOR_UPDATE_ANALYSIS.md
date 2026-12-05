# S1c-4 — `with_for_update()` under single-writer WAL: per-site re-argument

Deferred from S0 §1.4/§2.3 ("each site's race must be re-argued
as serialized writer in S1c review, not waved through").
Scope: the 8 production `with_for_update()` call sites. This is
analysis only — no site was changed in S1c-4.

## The mechanism, stated precisely

On SQLite, SQLAlchemy renders `FOR UPDATE` as nothing: the
`SELECT` takes **no lock at all**. WAL + `busy_timeout=5000`
(the Local Node engine pragmas) serialize *writers*: the first
write statement in a transaction takes the write lock, and a
second writer waits up to the timeout instead of erroring.

What that does **not** do is make a read–check–write sequence
atomic. Two transactions can both `SELECT` the same row, both
pass the same Python-side check, and then write one after the
other — the second writer merely waits its turn and then
writes based on its now-stale read. `busy_timeout` converts a
would-be `SQLITE_BUSY` into a wait; it never re-reads or
re-validates. None of the sessions below use `BEGIN IMMEDIATE`
(which would take the write lock up front and reproduce the
PG serialization).

So "single-writer WAL preserves it" holds only where something
else closes the window:

- a **unique constraint** turns the losing write into an
  `IntegrityError` (data stays correct; the *error shape*
  changes from the site's deliberate 409 to a 500), or
- the write is a **conditional UPDATE** (`WHERE <guard state>`)
  whose `rowcount` is checked (the pattern `job_queue`
  claiming uses; none of the 8 sites do this).

Verdicts: **PRESERVED** = same outcome incl. error shape;
**SAFE-DATA/WRONG-SHAPE** = constraint prevents corruption but
the loser sees `IntegrityError` instead of the intended 409;
**NOT PRESERVED** = the PG guarantee is actually lost.

## Site by site

### 1. `capsize_identity/persona_identity.py:90` — persona-name lookup

Race on PG: two admins link the same `discord_persona_name`
to different accounts/chatbots; the lock makes the second see
the first's row and take the deliberate `409 "Discord persona
is already linked"` branch.
On SQLite: both can miss the row and both insert, but
`discord_persona_name` is `unique=True`
(`models/companion_persona_link.py`), so the loser fails with
`IntegrityError`. No duplicate link can persist.
**Verdict: SAFE-DATA/WRONG-SHAPE** (409 becomes 500 under a
true concurrent double-submit).

### 2. `capsize_identity/persona_identity.py:95` — (account, chatbot) lookup

Race on PG: two links for the same (account, chatbot) with
different persona names; loser takes `409 "Chatbot already
has a Discord persona"`.
On SQLite: `UniqueConstraint("account_id", "chatbot_id")`
backstops the insert exactly as in site 1.
**Verdict: SAFE-DATA/WRONG-SHAPE.**

### 3. `capsize_identity/unlock_service.py:38` — account lock for DEK unlock

Race on PG: password/envelope rotation cannot interleave
between "verify password + envelope present" and "unwrap DEK
+ mint `dek_unlocked` tokens" (all inside the one locked
session). This site writes nothing itself.
On SQLite: the read takes no lock, so a rotation can commit
mid-sequence. The DEK *value* is invariant under rewrap, so
the unwrapped key stays correct; what can go stale is the
`token_version` snapshot the new tokens are minted from. If
the interleaved rotation bumps `token_version`, the fresh
tokens are born invalid (fail-closed, user retries); if some
rotation path does not bump it, a session survives a rotation
that was meant to kill it.
**Verdict: NOT PRESERVED** — bounded impact, fail-closed in
the common path, but the atomicity PG gave is gone. Fix when
touched: re-read `token_version` at mint time or wrap the
sequence in a write transaction.

### 4. `capsize_identity/identity_service.py:33` — account lock for identity link

Race on PG: the *account* row lock serializes link attempts
for one account, so the subsequent check-then-insert on
`CapsizeAccountIdentity` (`_save_identity`: by-subject and
by-owner lookups, then insert) cannot double-link. (Note the
PG lock never covered two *different* accounts racing for the
same subject — only the constraints below ever did.)
On SQLite: `UniqueConstraint("issuer", "subject")` and
`UniqueConstraint("account_id", "issuer")`
(`models/capsize_account_identity.py`) make duplicates
unrepresentable in both directions.
**Verdict: SAFE-DATA/WRONG-SHAPE** (deliberate 409s become
`IntegrityError` 500s under concurrency).

### 5. `extensions/auth/server/stripe_event_dedup.py:88` — event reclaim

Race on PG: two deliveries of the same event both hit
`_reclaim_existing` after the unique-insert claim; the lock
serializes check-status-then-set-`pending`, so exactly one
returns `True` (dispatch) and the other sees fresh `pending`
and returns `False`.
On SQLite: the unique `stripe_event_id` only guards the
*first* insert. In reclaim, both transactions can read
`failed` (or stale `pending`), both set `pending`, both
return `True` — **the same Stripe event is dispatched
twice**. The second writer waits politely under
`busy_timeout`, then overwrites with its stale decision.
**Verdict: NOT PRESERVED.** Fix: conditional
`UPDATE ... WHERE status=<observed> AND claimed_at=<observed>`
with a `rowcount` check (portable to PG too). Node relevance
is low (no Stripe on a local node), but the guarantee is lost
wherever this runs on SQLite.

### 6. `extensions/auth/server/recovery_service.py:63` — `_locked_account` (create/rotate/revoke recovery key)

Race on PG: `_check_key_state` ("already exists" vs "none")
plus storing the new wrapper is atomic, so the recovery key
returned to the caller is always the one whose wrapper is
stored.
On SQLite: two concurrent creates both see "no key", both
store a wrapper, last writer wins — **the first caller is
handed a recovery key that no longer unwraps anything**, and
nothing tells them. There is no constraint or conditional
write to catch it; `busy_timeout` only orders the two writes.
**Verdict: NOT PRESERVED — highest-severity of the eight**,
because the returned secret is shown once and the failure is
silent. A double-click/double-submit by the single node
owner is enough; multi-tenancy is not required.

### 7. `extensions/auth/server/recovery_service.py:166` — `_account_for_recovery` (password recovery)

Race on PG: recovery unwraps the DEK with the presented key,
then rewraps under a new password *and rotates the recovery
secret*, all under the account lock — so one recovery key
works exactly once, and the replacement key returned is the
live one.
On SQLite: two concurrent recoveries with the same key both
unwrap successfully against the pre-rotation wrapper, both
persist, second overwrites first. The old key is effectively
usable twice in the race window, and the first caller's
replacement key is dead on arrival.
**Verdict: NOT PRESERVED** (same lost-update shape as site
6, plus a one-time-credential reuse window).

### 8. `extensions/auth/server/waitlist_service.py:111` — invite-token redeem

Race on PG (the docstring states it): two registrations with
the same token; the second blocks on the row lock until the
first commits `converted_account_id`, then sees it and
returns `None`. The in-transaction caller
(`extensions/auth/server/routes.py:420`) marks the entry
converted in the same transaction as account creation.
On SQLite: both read `converted_account_id IS NULL`, both
create accounts, both set `converted_account_id` (second
overwrites first). `token_hash unique=True` does not help —
both writers update the *same* row. **One invite token mints
two accounts.**
**Verdict: NOT PRESERVED.**

## Summary

| # | Site | Verdict |
|---|---|---|
| 1 | `persona_identity.py:90` | SAFE-DATA/WRONG-SHAPE (unique name) |
| 2 | `persona_identity.py:95` | SAFE-DATA/WRONG-SHAPE (unique pair) |
| 3 | `unlock_service.py:38` | NOT PRESERVED (stale token snapshot; mostly fail-closed) |
| 4 | `identity_service.py:33` | SAFE-DATA/WRONG-SHAPE (two uniques) |
| 5 | `stripe_event_dedup.py:88` | NOT PRESERVED (double dispatch) |
| 6 | `recovery_service.py:63` | NOT PRESERVED (dead recovery key returned) |
| 7 | `recovery_service.py:166` | NOT PRESERVED (key reuse + dead replacement) |
| 8 | `waitlist_service.py:111` | NOT PRESERVED (one token, two accounts) |

Single-writer WAL + `busy_timeout` alone preserves **none**
of the eight; unique constraints rescue three of them at the
cost of the error shape. The general portable fix, when each
site is next touched (tracked as follow-up, not S1c-4): make
the guarding write conditional (`UPDATE ... WHERE <checked
state>`, verify `rowcount == 1`), or take the write lock
before the read on SQLite (`BEGIN IMMEDIATE`), and map
`IntegrityError` to the site's existing 409 where a unique
constraint is the backstop. The job queue added in S1c-4
(`tasks/job_queue.py`) already uses the conditional-UPDATE
pattern for claiming, and
`server/tests/test_sqlite_job_runner.py::
test_claim_has_single_winner_across_threads` proves the
single-winner property on a WAL file database.
