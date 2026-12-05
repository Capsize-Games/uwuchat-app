"""Engine contract v1 capabilities (web side copy).

Parsed from ``GET /api/v1/health`` (``contract_version``)
plus the runtime registry (``GET /api/v1/daemon/runtimes``).
This mirrors the engine versioning policy
(``openapi-contract-v1.md``: same major agrees, major bump
refuses at connection time) without importing it — the
engine owns the policy; this module only refuses an
obviously incompatible major so a mismatched engine fails
at connection time instead of mid-conversation.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EngineCapabilities:
    """Declared abilities of one reachable engine."""

    contract_version: str = ""
    llm_completion: bool = False
    local_embeddings: bool = False
    stt: bool = False
    tts: bool = False
    art: bool = False
    model_management: bool = False


def _major(version: str) -> str:
    """Return the major of a ``vN[.M]`` version, or ``""``."""
    text = version.strip().lstrip("v")
    return text.split(".")[0] if text else ""


def is_compatible_contract(version: str) -> bool:
    """Return whether *version* agrees with contract v1."""
    return _major(version) == "1"


def from_health(payload: object) -> EngineCapabilities:
    """Build capabilities from a ``/health`` payload."""
    if not isinstance(payload, dict):
        return EngineCapabilities()
    version = str(payload.get("contract_version", ""))
    if not is_compatible_contract(version):
        return EngineCapabilities(contract_version=version)
    caps = payload.get("capabilities", {})
    if not isinstance(caps, dict):
        caps = {}
    return EngineCapabilities(
        contract_version=version,
        llm_completion=bool(caps.get("llm", True)),
        local_embeddings=bool(caps.get("embeddings_local", True)),
        stt=bool(caps.get("stt", False)),
        tts=bool(caps.get("tts", False)),
        art=bool(caps.get("art", False)),
        model_management=bool(caps.get("models", False)),
    )


def supports_dialogue(caps: EngineCapabilities) -> bool:
    """Return whether DIALOGUE may route via the engine."""
    return bool(caps.llm_completion) and is_compatible_contract(
        caps.contract_version
    )


def supports_local_embeddings(
    caps: EngineCapabilities,
) -> bool:
    """Return whether embeddings may route via the engine."""
    return bool(caps.local_embeddings) and is_compatible_contract(
        caps.contract_version
    )


def supports_stt(caps: EngineCapabilities) -> bool:
    """Return whether STT may route via the engine."""
    return bool(caps.stt) and is_compatible_contract(
        caps.contract_version
    )


def supports_tts(caps: EngineCapabilities) -> bool:
    """Return whether TTS may route via the engine."""
    return bool(caps.tts) and is_compatible_contract(
        caps.contract_version
    )


def supports_art(caps: EngineCapabilities) -> bool:
    """Return whether art jobs may route via the engine."""
    return bool(caps.art) and is_compatible_contract(
        caps.contract_version
    )


def supports_model_management(caps: EngineCapabilities) -> bool:
    """Return whether model catalog calls may use the engine."""
    return bool(caps.model_management) and is_compatible_contract(
        caps.contract_version
    )


def supports_tool_execution(caps: EngineCapabilities) -> bool:
    """Return whether the cheap-stage tool loop may use engine."""
    return bool(caps.llm_completion) and is_compatible_contract(
        caps.contract_version
    )


def supports_art_validation(caps: EngineCapabilities) -> bool:
    """Return whether PNG validation may use the engine."""
    return bool(caps.art) and is_compatible_contract(
        caps.contract_version
    )


def supports_backfill(caps: EngineCapabilities) -> bool:
    """Return whether the RAG backfill service may use engine."""
    return bool(caps.local_embeddings) and is_compatible_contract(
        caps.contract_version
    )


def supports_checkpoint(caps: EngineCapabilities) -> bool:
    """Return whether checkpointer persistence may use engine."""
    return bool(caps.llm_completion) and is_compatible_contract(
        caps.contract_version
    )


def supports_turn_bridge(caps: EngineCapabilities) -> bool:
    """Return whether the per-turn bridge may use engine."""
    return bool(caps.llm_completion) and is_compatible_contract(
        caps.contract_version
    )


def supports_world_tick(caps: EngineCapabilities) -> bool:
    """Return whether world-tick scheduling may use engine."""
    return bool(caps.llm_completion) and is_compatible_contract(
        caps.contract_version
    )


def supports_tool_classification(caps: EngineCapabilities) -> bool:
    """Return whether tool classification may use engine."""
    return bool(caps.llm_completion) and is_compatible_contract(
        caps.contract_version
    )


def supports_stream_pii(caps: EngineCapabilities) -> bool:
    """Return whether streaming PII restore may use engine."""
    return bool(caps.llm_completion) and is_compatible_contract(
        caps.contract_version
    )


__all__ = [
    "EngineCapabilities",
    "from_health",
    "is_compatible_contract",
    "supports_art",
    "supports_art_validation",
    "supports_backfill",
    "supports_checkpoint",
    "supports_dialogue",
    "supports_local_embeddings",
    "supports_model_management",
    "supports_stream_pii",
    "supports_stt",
    "supports_tool_classification",
    "supports_tool_execution",
    "supports_tts",
    "supports_turn_bridge",
]
