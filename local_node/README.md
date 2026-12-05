# UwUChat Local Node

Single-tenant, SQLite-backed, offline-first UwUChat node that
serves the built client and the API on one loopback origin.

Run it from the repository root:

```sh
python -m projects.uwuchat.local_node
# options: --data-dir DIR  --host 127.0.0.1  --port 8188
#          --static-dir DIR
```

Defaults: data in the per-user application data directory
(`$XDG_DATA_HOME/uwuchat/data` on Linux, `%LOCALAPPDATA%\UwUChat\data`
on Windows, `~/Library/Application Support/UwUChat/data` on macOS),
listening on `http://127.0.0.1:8188/`. The port is a parameter
(D1 D-01 undecided); 8188 is the shipped client build's own
fallback origin port. Non-loopback hosts are refused.

Boot is process-local: importing the package changes nothing.
Booting sets, for this process only, the offline master gate
(`AIRUNNER_OFFLINE_MODE=1`), the in-process task runner
(`AIRUNNER_TASK_RUNNER=inprocess`), a SQLite
`AIRUNNER_DATABASE_URL` under the data directory, and single
tenancy. A JWT secret is generated once into the data
directory (`jwt-secret`, owner-only) unless the environment
already supplies one. Hosted deployments are unaffected:
every value is behind this entry point and is restored on
shutdown when the node is embedded.

## Chat backends (bring your own model)

Capsize runs no inference for the node and ships no key.
Without a backend below, chat and the character generators
answer the typed `LLM runtime unavailable` error (bounded,
never a hang). The usual way to choose is in the app:
Settings → AI model (runs on this computer with Ollama, or
online with your own OpenRouter key). That choice is saved
in `model-settings.json` (owner-only, mode 0600) inside the
data directory and applies at once. The environment below
still works and wins when set:

```sh
# (a) Your own OpenAI-compatible server — Ollama or
#     llama-server — loopback or LAN, used exactly as typed:
UWUCHAT_LOCAL_NODE_LLM_BASE_URL=http://127.0.0.1:11434/v1
UWUCHAT_LOCAL_NODE_LLM_MODEL=llama3.2
# UWUCHAT_LOCAL_NODE_LLM_API_KEY=...   # only if it wants one

# (b) Your own OpenRouter key (your key, your dime; the
#     provider sees your conversations):
UWUCHAT_LOCAL_NODE_OPENROUTER_API_KEY=sk-or-...
UWUCHAT_LOCAL_NODE_OPENROUTER_MODEL=meta/muse-spark-1.3-contributor

# (c) Your own Ollama-protocol endpoint (native /api/chat):
UWUCHAT_LOCAL_NODE_OLLAMA_BASE_URL=http://127.0.0.1:11434
UWUCHAT_LOCAL_NODE_OLLAMA_MODEL=llama3.2
```

Precedence when several are set: (a), then (b), then (c).
`UWUCHAT_LOCAL_NODE_OPENROUTER_BASE_URL` overrides the
OpenRouter endpoint (for tests against a stub speaking the
same protocol; leave unset in normal use). Keys from the
environment are never logged and never written to disk by
the node. A key pasted in Settings is saved only in the
owner-only `model-settings.json` above, is never logged,
and is never sent back to the browser (the app only learns
whether one is saved). The persisted per-account
`LLMGeneratorSettings` `api_key`/`api_base_url` values (the
framework's existing encrypted settings row) are honored as
fallbacks by the same code path the cloud worker uses.

Offline gate semantics for these endpoints
(`downloads/policy.llm_endpoint_allowed`, the layer that
already decides service consent): while
`AIRUNNER_OFFLINE_MODE=1`, loopback endpoints are always
allowed; private/LAN endpoints are allowed because a
non-loopback base URL can only arrive via the explicit
configuration above (every built-in default is loopback);
a public endpoint is allowed only with your own API key.
Everything else stays blocked — this is not a blanket
allowlist, and every other egress surface remains off.

One bound to know: on the node each streamed token and each
non-streaming call waits at most 30 s (Wave 14). A healthy
local server that needs longer than that for its first
token (cold model load) gets the typed timeout error
instead of a reply; warm the model up first. The bound is
deliberately not raised silently here.
