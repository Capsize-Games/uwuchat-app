"""UwUchat AI pipeline configuration.

This is the single place to change models, providers, and task behaviour
for the UwUchat deployment.  Only keys (and sub-keys) listed here
override the framework defaults in
``airunner_engine.llm.pipeline_defaults.PIPELINE_DEFAULTS``.

PII masking
-----------
Text sent to the LLM provider is masked by the
``airunner_engine.llm.pii`` package (see
``plans/uwuchat-pii-masking-before-llm.md`` for architecture).
Personally identifiable information (names, emails, phone numbers,
etc.) is replaced with placeholders before egress and restored
server-side before the response reaches the client.

Provider note
-------------
``provider`` is always ``"openrouter"`` for UwUchat (cloud-only).
The ``openrouter_provider`` field selects a specific upstream host (e.g.
``"Google AI Studio"``); leave ``None`` to let OpenRouter auto-route.
``openrouter_provider_category`` controls routing mode:
  - ``"balanced"``  price + speed trade-off (default)
  - ``"nitro"``     lowest latency
  - ``"exacto"``    fixed provider (requires openrouter_provider set)

OpenRouter model strings: https://openrouter.ai/models

Model note (switched 2026-10-04 by explicit owner direction)
------------------------------------------------------------
Every text-generation pipeline below uses
meta/muse-spark-1.3-contributor via OpenRouter, pinned to Meta's
native endpoint (the model's only endpoint — see
_provider_order_for_model in cloud/llm/model_builders.py).
EMBEDDING is unaffected — it's a different model category
(qwen3-embedding-8b) and was never a candidate.

Account gate: OpenRouter requires 18+ age confirmation on the
account before this model serves (403 otherwise) — confirm at
openrouter.ai/settings/preferences before expecting replies.

To swap any model, change its ``"model"`` value here and restart.

Env-driven provider/model (LAN stacks)
--------------------------------------
``AIRUNNER_LLM_PROVIDER`` and ``AIRUNNER_LLM_MODEL`` override the
provider and model for every *text-generation* pipeline below
(defaulting to ``MODEL_PROVIDER`` / ``MUSE_SPARK_CONTRIBUTOR_MODEL``
when unset, so cloud behavior is byte-identical).  The ``EMBEDDING``
entry
is deliberately excluded — embeddings never go through the
ChatModelFactory; ``embedding_provider.py`` reads that entry for the
model name only.  The *runtime* embedding backend defaults to
in-process e5-large (1024-dim, no cloud calls; conf pin
``AIRUNNER_EMBEDDING_PROVIDER="local"``); the OpenRouter embedding
endpoint (decision D2 of ``plans/lan-shared-edge-inference.md``) is
reached only when a deployment explicitly sets
``AIRUNNER_EMBEDDING_PROVIDER=openrouter``, while this entry stays
cloud-pinned for that opt-in path.
"""

import os

from airunner_engine.api.routes.llm_runtime import (
    DEFAULT_MAX_OUTPUT_TOKENS,
)
from airunner_engine.conf.model_settings import (
    MODEL_PROVIDER,
    MUSE_SPARK_CONTRIBUTOR_MODEL,
    QWEN_EMBEDDING_MODEL,
)

PROVIDER = os.getenv("AIRUNNER_LLM_PROVIDER", MODEL_PROVIDER)
DIALOGUE_MODEL = os.getenv(
    "AIRUNNER_LLM_MODEL", MUSE_SPARK_CONTRIBUTOR_MODEL
)


PIPELINE_CONFIG: dict = {
    # ------------------------------------------------------------------ #
    #  Main dialogue flow                                                  #
    # ------------------------------------------------------------------ #
    # DIALOGUE uses meta/muse-spark-1.3-contributor via OpenRouter,
    # pinned to Meta's native upstream provider (see
    # _provider_order_for_model in cloud/llm/model_builders.py).
    # Uses the existing OPENROUTER_API_KEY.
    # DIALOGUE max_tokens is the fallback used when a request arrives
    # without one — the per-tier ceiling in api/routes/llm_runtime.py
    # (MAX_OUTPUT_TOKENS, at the 2048 reasoning-model floor) bounds the
    # WS path and wins whenever it applies.  It is pinned to
    # DEFAULT_MAX_OUTPUT_TOKENS so the fallback tracks the ceiling.
    #
    # Note this must be stated explicitly: deleting the key silently
    # inherits PIPELINE_DEFAULTS["DIALOGUE"] instead of tracking the
    # ceiling this file pins.
    "DIALOGUE": {
        "provider": PROVIDER,
        "model": DIALOGUE_MODEL,
        "max_tokens": DEFAULT_MAX_OUTPUT_TOKENS,
        "tiers": [
            {
                "name": "minimal",
                "max_complexity": 0.20,
                "model": DIALOGUE_MODEL,
                "description": "Short social responses, acknowledgements",
            },
            {
                "name": "standard",
                "max_complexity": 0.55,
                "model": DIALOGUE_MODEL,
                "description": "Normal conversational exchanges",
            },
            {
                "name": "complex",
                "max_complexity": 1.0,
                "model": DIALOGUE_MODEL,
                "description": "Multi-part questions, tech topics, analysis",
            },
        ],
    },
    # Prompt-rewrite stage: runs BEFORE TOOL_CLASSIFICATION on the
    # same cheap-tier model.  Detects prompts that will collide with
    # pipeline limits (e.g. asking for dozens of independently-sourced
    # items) and rewrites them internally before tooling decides which
    # categories apply.  Must not add meaningful cost — one small
    # classification call per turn.
    "PROMPT_REWRITE": {
        "provider": PROVIDER,
        "model": DIALOGUE_MODEL,
        "max_tokens": 256,
        "temperature": 0.0,
    },
    "TOOL_CLASSIFICATION": {
        "provider": PROVIDER,
        "model": DIALOGUE_MODEL,
    },
    # Cheap-model tool-execution stage: runs between TOOL_CLASSIFICATION
    # and DIALOGUE to execute system/math/research/search tool calls on a
    # cheap model, reserving Haiku purely for in-character reply narration.
    "TOOL_EXECUTION": {
        "provider": PROVIDER,
        "model": DIALOGUE_MODEL,
        "max_tokens": 1024,
    },
    "SUMMARIZATION": {
        "provider": PROVIDER,
        "model": DIALOGUE_MODEL,
        "enabled": False,
    },
    "STATELESS": {
        "provider": PROVIDER,
        "model": DIALOGUE_MODEL,
    },
    # Character name/personality/backstory/greeting generation
    # (POST /api/v1/llm/generate-character and
    # /api/v1/llm/generate-uwu-identity).  The LLM call itself is
    # served by the STATELESS pipeline's model (stateless one-shot
    # completion), so keep "model" in sync with STATELESS — this key
    # exists to attribute the spend in pipeline_token_usage.
    "CHARACTER_CREATION": {
        "provider": PROVIDER,
        "model": DIALOGUE_MODEL,
    },
    # Knowledge extraction (save_fact/check_similar_facts/retract_fact).
    # Uses DIALOGUE_MODEL (muse-spark since 2026-10-04). IMPORTANT:
    # this pipeline was previously moved *away* from a cheap model
    # (Gemini) specifically because its fact-extraction/dedup judgment
    # was noticeably worse than Haiku's (see the note retained below).
    # Verify actual extracted-fact accuracy and duplicate handling on
    # the new model, not just conversational quality.
    #
    # Switched to Haiku 2026-07: the save_fact batching fix (one call per
    # turn instead of one per fact) cut per-turn token volume enough that
    # Haiku's higher per-token price no longer dominates, and its fact
    # extraction/dedup judgment is noticeably better than gemini-2.5-flash.
    "KNOWLEDGE": {
        "provider": PROVIDER,
        "model": DIALOGUE_MODEL,
    },

    # ------------------------------------------------------------------ #
    #  Embeddings (cloud-only — replaces local e5-large)                  #
    # ------------------------------------------------------------------ #
    # Uses OpenRouter's OpenAI-compatible /v1/embeddings endpoint.
    # Pinned to DeepInfra specifically (zero data retention, lower
    # cost) in embedding_provider.py's request-level provider routing
    # — openai/text-embedding-3-large was blocked outright by this
    # account's OpenAI Zero-Data-Retention privacy setting, which has
    # no compatible OpenRouter-routed endpoint for that model.
    "EMBEDDING": {
        "provider": MODEL_PROVIDER,
        "model": QWEN_EMBEDDING_MODEL,
    },

    # ------------------------------------------------------------------ #
    #  Background tasks                                                    #
    # ------------------------------------------------------------------ #

    # Updates the chatbot's mood from the full session arc at
    # session-end.  More meaningful than per-5-turns snapshots.
    "INTRA_SESSION_MOOD": {
        "provider": PROVIDER,
        "model": DIALOGUE_MODEL,
        "enabled": True,
        "trigger": "session_end",
        "temperature": 0.8,
    },

    # Compresses the cold session's messages into a rolling summary.
    # Fires during session rotation (4h+ gap).  Uses a cheap LLM.
    "ROLLING_COMPRESSOR": {
        "provider": PROVIDER,
        "model": DIALOGUE_MODEL,
        "enabled": True,
        "trigger": "session_end",
        "keep_recent": 8,
    },

    # Writes a narrative memory entry when a session ends (4h gap).
    # Fires as a background asyncio task during session rotation — not a
    # timer/cron.  The LLM call is separate from the main DIALOGUE stream.
    "EPISODIC_SUMMARIZER": {
        "provider": PROVIDER,
        "model": DIALOGUE_MODEL,
        "trigger": "session_end",
    },

    # Blends the new episode into the chatbot's long-term AgentMemory.
    # Cascaded from EPISODIC_SUMMARIZER after the summary is persisted.
    "MEMORY_UPDATER": {
        "provider": PROVIDER,
        "model": DIALOGUE_MODEL,
        "trigger": "session_end",
    },

    # DISABLED — post-turn interjections ("oh wait, one more thing…")
    # are inherently mid-conversation and don't make sense at session-end.
    "INTERJECTION": {
        "enabled": False,
    },

    # REMOVED — world simulation was an abandoned prototype.
    # "WORLD_TICK" is no longer configured.

    # Validates tool output; regenerates if response violates constraints.
    "NODE_VALIDATOR": {
        "provider": PROVIDER,
        "model": DIALOGUE_MODEL,
    },

    # Runs at session-end to identify one knowledge gap / curiosity
    # question seeded from the full session arc.  Injected as a
    # welcome-back question on the next turn.
    "CURIOSITY_ENGINE": {
        "provider": PROVIDER,
        "model": DIALOGUE_MODEL,
        "enabled": True,
        "trigger": "session_end",
    },

    # Writes a first-person journal entry from the day's conversation
    # when the UwU decides the moment is right (mid-conversation tool
    # call).  Uses the cheap summarization model.
    "JOURNAL_SUMMARIZER": {
        "provider": PROVIDER,
        "model": DIALOGUE_MODEL,
        "enabled": True,
        "max_tokens": 500,
    },

    # ------------------------------------------------------------------ #
    #  Tool availability                                                    #
    # ------------------------------------------------------------------ #

    # UwUchat has no user-facing "conversations" concept — sessions
    # auto-rotate on a 4h gap and render as one continuous append-only
    # thread (see CLAUDE.md). The framework's conversation-management
    # tools (clear_chat_history, get_conversation_summary,
    # load_conversation) assume a conventional multi-conversation chat
    # UI that doesn't exist here, so the UwU must never be able to call
    # them. Hard-disabled here rather than relying on the tool
    # classifier simply never selecting "conversation".
    #
    # Image generation is available through the local AIRunner Desktop
    # daemon and is selected only for image-generation requests.
    "TOOL_CATEGORIES": {
        "disabled": ["conversation"],
    },
}
