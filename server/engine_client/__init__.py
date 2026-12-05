"""Typed web-side client over engine contract v1.

Framework/product code calls the engine only through this
package (see ``docs/02-target-architecture.md`` §2): no
imports of engine internals (``airunner_engine``,
``airunner_services``) are allowed here — only stdlib plus
``httpx`` over the versioned HTTP/WS surface published in
engine ``docs/api/openapi-contract-v1.md``.

Slice 1: LLM completion (DIALOGUE) plus local embeddings,
gated by probed capabilities. Slice 2: STT transcription and
model list, TTS synthesis and voice list, art job
start/status/result/cancel plus installed-model list, and
the read-only LLM model catalog (load/unload stay explicit
client methods, never auto-wired). Wave 2 adds the
cheap-stage tool loop, single-turn dialogue, full-param
art generate plus PNG validate, and the RAG backfill
service. Wave 3 adds checkpointer persistence, the per-turn
bridge, and tool classification. The forked engine
internals stay untouched until
contract CI is green: web-server modules still import
``airunner_engine`` (among them dialogue routing, tool
execution, image routes, and embedding recovery), so no
fork file is fully replaced yet.
"""

from __future__ import annotations

from projects.uwuchat.server.engine_client.art import (
    engine_art_status,
    engine_generate_png,
    engine_validate_png,
    start_engine_art_job,
    start_engine_art_job_full,
)
from projects.uwuchat.server.engine_client.capabilities import (
    EngineCapabilities,
    is_compatible_contract,
    supports_art,
    supports_art_validation,
    supports_backfill,
    supports_checkpoint,
    supports_dialogue,
    supports_local_embeddings,
    supports_model_management,
    supports_stream_pii,
    supports_stt,
    supports_tool_classification,
    supports_tool_execution,
    supports_tts,
    supports_turn_bridge,
    supports_world_tick,
)
from projects.uwuchat.server.engine_client.checkpoint import (
    try_engine_checkpoint_delete,
    try_engine_checkpoint_list,
    try_engine_checkpoint_load,
    try_engine_checkpoint_messages_deserialize,
    try_engine_checkpoint_messages_serialize,
    try_engine_checkpoint_save,
    try_engine_checkpoint_versions,
)
from projects.uwuchat.server.engine_client.classifier import (
    try_engine_classify,
    try_engine_classifier_evaluate,
    try_engine_classifier_score,
    try_engine_classifier_train,
)
from projects.uwuchat.server.engine_client.client import (
    EngineClient,
)
from projects.uwuchat.server.engine_client.dialogue import (
    engine_dialogue_enabled,
    try_engine_completion,
    try_engine_dialogue,
)
from projects.uwuchat.server.engine_client.embeddings import (
    EngineEmbeddingProvider,
    fetch_engine_vectors,
    resolve_embedding_provider,
    trigger_engine_backfill,
)
from projects.uwuchat.server.engine_client.models import (
    list_engine_llm_models,
)
from projects.uwuchat.server.engine_client.stt import (
    list_engine_stt_models,
    try_engine_transcription,
)
from projects.uwuchat.server.engine_client.tool import (
    list_engine_tool_categories,
    try_engine_tool_execute,
)
from projects.uwuchat.server.engine_client.tts import (
    list_engine_tts_voices,
    try_engine_synthesis,
)
from projects.uwuchat.server.engine_client.turn_bridge import (
    try_engine_turn_accumulate,
    try_engine_turn_retrieve,
)
from projects.uwuchat.server.engine_client.stream_pii import (
    try_engine_stream_pii,
)
from projects.uwuchat.server.engine_client.world import (
    try_engine_world_schedule,
    try_engine_world_status,
    try_engine_world_tick,
)

__all__ = [
    "EngineCapabilities",
    "EngineClient",
    "EngineEmbeddingProvider",
    "engine_art_status",
    "fetch_engine_vectors",
    "engine_dialogue_enabled",
    "engine_generate_png",
    "engine_validate_png",
    "is_compatible_contract",
    "list_engine_llm_models",
    "list_engine_stt_models",
    "list_engine_tool_categories",
    "list_engine_tts_voices",
    "resolve_embedding_provider",
    "start_engine_art_job",
    "start_engine_art_job_full",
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
    "supports_world_tick",
    "trigger_engine_backfill",
    "try_engine_checkpoint_delete",
    "try_engine_checkpoint_list",
    "try_engine_checkpoint_load",
    "try_engine_checkpoint_messages_deserialize",
    "try_engine_checkpoint_messages_serialize",
    "try_engine_checkpoint_save",
    "try_engine_checkpoint_versions",
    "try_engine_classify",
    "try_engine_classifier_evaluate",
    "try_engine_classifier_score",
    "try_engine_classifier_train",
    "try_engine_completion",
    "try_engine_dialogue",
    "try_engine_synthesis",
    "try_engine_tool_execute",
    "try_engine_transcription",
    "try_engine_turn_accumulate",
    "try_engine_turn_retrieve",
    "try_engine_stream_pii",
    "try_engine_world_schedule",
    "try_engine_world_status",
    "try_engine_world_tick",
]
