# UwUChat Local Node architecture

Decision record, owner-approved direction 2026-10-31. This file is the
contract for the launch work tracked on the local board under project
`uwuchat-local-launch`.

## Product decision

UwUChat is local software, not a hosted chat service.

- Free of charge. No subscriptions, tiers, quotas for sale, credits, or
  paid features. Operations are funded by crypto donations.
- Open source. Apache-2.0 is the license for the whole
  stack (owner decision 2026-11-29: local-first product, adoption over
  hosted-copyleft; the subtree is 100% owner-authored so no third-party
  consent was needed). Landed; no counsel gate remains.
- The user's computer runs the product. Capsize does not run the user's
  AI model and does not pay for the user's cloud inference.

## Shapes

Local Node is one install. It serves the browser UI and API on loopback,
stores data locally, holds keys locally, runs the model router and the
integration workers.

Desktop is the same node in the native shell, plus local GGUF inference
and an offline queue.

uwuchat.com is the public site only: what it is, download, security,
privacy, docs, donations, changelog. It does not host chat.

Capsize-hosted services are optional: identity issuer, username
directory, signed update manifests, optional Nostr relay and
ActivityPub bridge. The node works without any of them.

## Trust boundaries

Browser/desktop -> local node (loopback, user-owned) -> local model or
user-keyed OpenRouter (outside boundary, user-chosen) -> integration
workers (user tokens, local) -> relays and federation peers
(untrusted, signatures verified). Capsize identity, if used, sees
account and login metadata only. It never receives prompts, chats, or
OpenRouter keys.

## Identity

Capsize Identity (OIDC code + PKCE) is the optional account. Canonical
identity is (issuer, subject) with per-service audiences and scopes.
Local account mode needs no Capsize account. A Nostr key can be linked
to either mode; the private key never leaves the user's device.

Login identity and encryption keys are separate secrets. Losing both
the local unlock secret and the recovery key means losing encrypted
history. The UI says this plainly.

## Encryption and privacy defaults

- Keys are derived and unwrapped on the user's device only. No server
  DEK cache outside the user's own node. No global-key or plaintext
  fallback writes.
- Local model: only the user's machine sees the conversation.
  OpenRouter: the provider sees the conversation. The UI states this
  at the toggle. No silent local-to-cloud fallback.
- No telemetry, no phone-home, no prompt retention for observability.
  Every network destination is inventoried by test.
- Email ingestion, if kept, is opt-in and local only.
- Person-to-person encrypted rooms, if shipped, use Matrix/Megolm.
  No custom cryptography.

## Social and free speech

Social is built on user-held Nostr keys and user-chosen relays,
including the user's own relay. Public posts are signed events.
The feed is chronological. There is no ranking algorithm, no central
takedown of local data, and no account kill switch. Moderation is
client-side: block, mute, filters, local reports. Everything exports.

Discord and Mattermost connections are per-user workers in the local
node, not operator bots. ActivityPub publish/inbox is Phase 2, built
on identity ActorKeys. Vox Dei stays an operator tool, not product.

## Models

One router is the only routing authority. Local GGUF is the default
where hardware allows. OpenRouter is bring-your-own-key, stored in the
OS keyring on the node. Embeddings are local by default for private
data.

## Release

Merge -> tests and adversarial agent review -> security, dependency,
and license scans -> signed artifacts with SBOM -> staging node smoke
-> canary update channel -> automatic promotion or rollback. No human
approval after merge. No public claim ships ahead of its evidence.
