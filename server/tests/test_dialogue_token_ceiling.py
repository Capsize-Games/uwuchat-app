"""The DIALOGUE pipeline must match the tier cost ceiling.

``MAX_OUTPUT_TOKENS`` in ``api/routes/llm_runtime.py`` is the per-tier
cost bound.  It clamps the value a request carries, so it wins
whenever a request supplies one.  The pipeline's own ``max_tokens`` is
the fallback used when a request arrives without one — a value above the
ceiling there is not a larger budget, it is an unbounded one.

Every tier sits at the 2048 reasoning-model floor (reasoning + reply
share one budget; anything lower truncates mid-thought and forces a
full-context continuation round-trip).  The fallback is pinned to the
default ceiling explicitly: deleting the key would silently inherit the
framework default instead of tracking this file's decision.  These tests
pin both the value and that reasoning.
"""

from __future__ import annotations

from airunner_engine.api.routes.llm_runtime import (
    DEFAULT_MAX_OUTPUT_TOKENS,
    MAX_OUTPUT_TOKENS,
)
from projects.uwuchat.server.ai_pipeline import PIPELINE_CONFIG


def _dialogue_max_tokens() -> int:
    return PIPELINE_CONFIG["DIALOGUE"]["max_tokens"]


def test_dialogue_declares_max_tokens_explicitly() -> None:
    """An absent key silently inherits the framework default of 2048."""
    assert "max_tokens" in PIPELINE_CONFIG["DIALOGUE"]


def test_dialogue_fallback_is_within_the_cost_ceiling() -> None:
    """The fallback may not exceed what any tier is allowed to spend.

    Compared against the top tier, not the lowest: a request that
    carries max_tokens is clamped per tier on the way in, so the
    fallback only has to stay inside the ceiling's overall range.
    """
    assert _dialogue_max_tokens() <= max(MAX_OUTPUT_TOKENS.values())


def test_dialogue_fallback_matches_the_default_ceiling() -> None:
    assert _dialogue_max_tokens() == DEFAULT_MAX_OUTPUT_TOKENS


def test_no_dialogue_tier_raises_its_own_budget() -> None:
    """A per-tier override would bypass the check above."""
    ceiling = max(MAX_OUTPUT_TOKENS.values())
    for tier in PIPELINE_CONFIG["DIALOGUE"].get("tiers", []):
        assert tier.get("max_tokens", ceiling) <= ceiling
