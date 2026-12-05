"""Consumer contract test for the web typed engine client.

Pins the web client to engine contract v1 (engine
``docs/api/openapi-contract-v1.md``): path constants,
capability parsing, and the fail-closed fallbacks that keep
the legacy path byte-identical while the engine is absent.
No test here touches the network or engine internals; any
route addition must update both this file and the engine
``test_openapi_contract_v1.py`` in the same change.
"""

from __future__ import annotations

from pathlib import Path

from projects.uwuchat.server import engine_client as package
from projects.uwuchat.server.engine_client import art
from projects.uwuchat.server.engine_client import capabilities as caps
from projects.uwuchat.server.engine_client import checkpoint
from projects.uwuchat.server.engine_client import classifier
from projects.uwuchat.server.engine_client import client as mod
from projects.uwuchat.server.engine_client import dialogue as dlg
from projects.uwuchat.server.engine_client import embeddings as emb
from projects.uwuchat.server.engine_client import models
from projects.uwuchat.server.engine_client import shapes
from projects.uwuchat.server.engine_client import stream_pii
from projects.uwuchat.server.engine_client import stt
from projects.uwuchat.server.engine_client import tool
from projects.uwuchat.server.engine_client import tts
from projects.uwuchat.server.engine_client import turn_bridge
from projects.uwuchat.server.engine_client import world

ENGINE_SOURCES = (
    "art.py",
    "capabilities.py",
    "checkpoint.py",
    "classifier.py",
    "client.py",
    "dialogue.py",
    "embeddings.py",
    "models.py",
    "shapes.py",
    "stream_pii.py",
    "stt.py",
    "tool.py",
    "tts.py",
    "turn_bridge.py",
    "world.py",
)


def test_paths_match_contract_v1() -> None:
    """Client paths equal the engine v1 route table entries."""
    assert mod.PATH_HEALTH == "/api/v1/health"
    assert mod.PATH_CHAT == "/api/v1/llm/chat"
    assert mod.PATH_COMPLETION == "/api/v1/llm/completion"
    assert mod.PATH_EMBED == "/api/embed"
    assert mod.PATH_EMBEDDINGS == "/api/embeddings"
    assert mod.PATH_STT == "/api/v1/stt/transcribe"
    assert mod.PATH_STT_MODELS == "/api/v1/stt/models"
    assert mod.PATH_TTS == "/api/v1/tts/synthesize"
    assert mod.PATH_TTS_MODELS == "/api/v1/tts/models"
    assert mod.PATH_TTS_VOICES == "/api/v1/tts/voices"
    assert mod.PATH_ART_GENERATE == "/api/v1/art/generate"
    assert mod.PATH_ART_STATUS == "/api/v1/art/status/{job_id}"
    assert mod.PATH_ART_RESULT == "/api/v1/art/result/{job_id}"
    assert mod.PATH_ART_CANCEL == "/api/v1/art/cancel/{job_id}"
    assert mod.PATH_ART_MODELS == "/api/v1/art/models"
    assert mod.PATH_LLM_MODELS == "/api/v1/llm/models"
    assert mod.PATH_LLM_LOAD == "/api/v1/llm/load"
    assert mod.PATH_LLM_UNLOAD == "/api/v1/llm/unload"
    assert mod.PATH_DIALOGUE == "/api/v1/llm/dialogue"
    assert mod.PATH_TOOLS_EXECUTE == "/api/v1/llm/tools/execute"
    assert mod.PATH_TOOLS_CATEGORIES == "/api/v1/llm/tools/categories"
    assert mod.PATH_ART_VALIDATE == "/api/v1/art/png/validate"
    assert mod.PATH_BACKFILL == "/api/v1/llm/rag/backfill"
    assert mod.PATH_BACKFILL_VECTORS == "/api/v1/llm/rag/backfill/vectors"
    assert mod.PATH_BACKFILL_STATUS == "/api/v1/llm/rag/backfill/status"
    assert mod.PATH_CHECKPOINT_SAVE == "/api/v1/llm/checkpoint/save"
    assert mod.PATH_CHECKPOINT_LOAD == "/api/v1/llm/checkpoint/load"
    assert mod.PATH_CHECKPOINT_CLEAR == "/api/v1/llm/checkpoint/{thread_id}"
    assert mod.PATH_CHECKPOINT_LIST == "/api/v1/llm/checkpoint/list"
    assert (
        mod.PATH_CHECKPOINT_VERSIONS
        == "/api/v1/llm/checkpoint/versions"
    )
    assert (
        mod.PATH_CHECKPOINT_SERDE
        == "/api/v1/llm/checkpoint/messages/serialize"
    )
    assert (
        mod.PATH_CHECKPOINT_DESERDE
        == "/api/v1/llm/checkpoint/messages/deserialize"
    )
    assert mod.PATH_TURNS_ACCUMULATE == "/api/v1/llm/turns/accumulate"
    assert mod.PATH_TURNS_RETRIEVE == "/api/v1/llm/turns/retrieve"
    assert mod.PATH_TOOLS_CLASSIFY == "/api/v1/llm/tools/classify"
    assert (
        mod.PATH_TOOLS_CLASSIFY_TRAIN
        == "/api/v1/llm/tools/classify/train"
    )
    assert (
        mod.PATH_TOOLS_CLASSIFY_EVALUATE
        == "/api/v1/llm/tools/classify/evaluate"
    )
    assert (
        mod.PATH_TOOLS_CLASSIFY_SCORE
        == "/api/v1/llm/tools/classify/score"
    )
    assert mod.PATH_WORLD_TICK == "/api/v1/world/tick"
    assert mod.PATH_WORLD_STATUS == "/api/v1/world/status"
    assert mod.PATH_WORLD_SCHEDULE == "/api/v1/world/schedule"
    assert mod.PATH_STREAM_PII == "/api/v1/stream/pii"
    assert mod.CONTRACT_VERSION == "v1"


def test_contract_major_gate() -> None:
    """Same major agrees; bump or blank refuses (fail closed)."""
    assert caps.is_compatible_contract("v1")
    assert caps.is_compatible_contract("1.4")
    assert not caps.is_compatible_contract("v2")
    assert not caps.is_compatible_contract("")


def test_health_parses_full_capabilities() -> None:
    """A full /health payload enables dialogue + embeddings."""
    parsed = caps.from_health(
        {
            "contract_version": "v1",
            "capabilities": {
                "llm": True,
                "embeddings_local": True,
                "stt": True,
                "tts": False,
                "art": True,
                "models": False,
            },
        }
    )
    assert caps.supports_dialogue(parsed)
    assert caps.supports_local_embeddings(parsed)
    assert parsed.stt and parsed.art
    assert not parsed.tts and not parsed.model_management


def test_health_defaults_without_capability_map() -> None:
    """Missing capability map keeps v1 LLM/embeddings defaults."""
    parsed = caps.from_health({"contract_version": "v1"})
    assert caps.supports_dialogue(parsed)
    assert caps.supports_local_embeddings(parsed)
    assert not caps.supports_stt(parsed)
    assert not caps.supports_tts(parsed)
    assert not caps.supports_art(parsed)
    assert not caps.supports_model_management(parsed)


def test_slice2_gates_open_when_advertised() -> None:
    """STT/TTS/art/model flags gate their slices when enabled."""
    parsed = caps.from_health(
        {
            "contract_version": "v1",
            "capabilities": {
                "llm": True,
                "embeddings_local": True,
                "stt": True,
                "tts": True,
                "art": True,
                "models": True,
            },
        }
    )
    assert caps.supports_stt(parsed)
    assert caps.supports_tts(parsed)
    assert caps.supports_art(parsed)
    assert caps.supports_model_management(parsed)


def test_slice2_wrappers_stay_opt_in() -> None:
    """Empty environ disables every slice-2 wrapper (no network)."""
    assert stt.try_engine_transcription("eA==", {}) is None
    assert stt.list_engine_stt_models({}) is None
    assert tts.try_engine_synthesis("hi", environ={}) is None
    assert tts.list_engine_tts_voices(environ={}) is None
    assert art.start_engine_art_job("a peak", environ={}) is None
    assert art.engine_art_status("job-1", environ={}) is None
    assert models.list_engine_llm_models({}) is None


def test_wave2_wrappers_stay_opt_in() -> None:
    """Empty environ disables every wave-2 wrapper."""
    assert dlg.try_engine_dialogue(prompt="hi", environ={}) is None
    assert tool.try_engine_tool_execute("hi", environ={}) is None
    assert tool.list_engine_tool_categories({}) is None
    assert art.start_engine_art_job_full("p", environ={}) is None
    assert art.engine_validate_png(b"png", environ={}) is None
    assert art.engine_generate_png("p", environ={}) is None
    assert emb.trigger_engine_backfill(environ={}) is None


def test_wave3_wrappers_stay_opt_in() -> None:
    """Empty environ disables every wave-3 wrapper."""
    assert checkpoint.try_engine_checkpoint_save("t", environ={}) is None
    assert checkpoint.try_engine_checkpoint_load("t", environ={}) is None
    assert checkpoint.try_engine_checkpoint_delete("t", environ={}) is None
    assert checkpoint.try_engine_checkpoint_list(environ={}) is None
    assert checkpoint.try_engine_checkpoint_versions(
        "t", environ={}
    ) is None
    assert checkpoint.try_engine_checkpoint_messages_serialize(
        [], environ={}
    ) is None
    assert checkpoint.try_engine_checkpoint_messages_deserialize(
        [], environ={}
    ) is None
    assert turn_bridge.try_engine_turn_accumulate(
        "user", "hi", environ={}
    ) is None
    assert turn_bridge.try_engine_turn_retrieve(
        "hi", environ={}
    ) is None
    assert classifier.try_engine_classify("hi", environ={}) is None
    rows = [{"prompt": "hi", "categories": ["math"]}]
    assert classifier.try_engine_classifier_train(
        rows, environ={}
    ) is None
    assert classifier.try_engine_classifier_evaluate(
        rows, environ={}
    ) is None
    assert classifier.try_engine_classifier_score(
        "hi", environ={}
    ) is None
    assert world.try_engine_world_tick(environ={}) is None
    assert world.try_engine_world_status(environ={}) is None
    assert world.try_engine_world_schedule(7, environ={}) is None
    assert stream_pii.try_engine_stream_pii(environ={}) is None


def test_wave3_gates_open_when_advertised() -> None:
    """Wave-3 gates open on the same llm capability."""
    parsed = caps.from_health(
        {
            "contract_version": "v1",
            "capabilities": {"llm": True},
        }
    )
    assert caps.supports_checkpoint(parsed)
    assert caps.supports_turn_bridge(parsed)
    assert caps.supports_tool_classification(parsed)
    assert caps.supports_stream_pii(parsed)
    refused = caps.from_health({"contract_version": "v2"})
    assert not caps.supports_checkpoint(refused)
    assert not caps.supports_turn_bridge(refused)
    assert not caps.supports_tool_classification(refused)
    assert not caps.supports_stream_pii(refused)


def test_health_refuses_incompatible_major() -> None:
    """A v2 engine refuses at connection time (no mid-chat fail)."""
    parsed = caps.from_health(
        {"contract_version": "v2", "capabilities": {"llm": True}}
    )
    assert not caps.supports_dialogue(parsed)
    assert not caps.supports_local_embeddings(parsed)
    assert caps.from_health(None) == caps.EngineCapabilities()


def test_engine_path_opt_in_only() -> None:
    """Empty base URL (default) disables the engine path."""
    assert not dlg.engine_dialogue_enabled({})
    assert dlg.engine_dialogue_enabled({"UWUCHAT_ENGINE_BASE_URL": "x"})
    assert dlg.make_client({}) is None
    assert dlg.try_engine_completion([], environ={}) is None


def test_embeddings_keep_default_when_disabled() -> None:
    """Disabled engine or cloud opt-in keeps the current default."""
    assert emb.resolve_embedding_provider({}) is None
    env = {"UWUCHAT_ENGINE_EMBEDDINGS": "openrouter"}
    assert emb.resolve_embedding_provider(env) is None


def test_embeddings_empty_input_needs_no_network() -> None:
    """Empty batches short-circuit before any HTTP happens."""
    provider = emb.EngineEmbeddingProvider(mod.EngineClient("x"))
    assert provider.embed_documents([]) == []


def test_completion_text_prefers_v1_content() -> None:
    """v1 ``content`` wins; compat shapes still parse."""
    assert shapes.completion_text({"content": "hi"}) == "hi"
    assert shapes.completion_text({"text": "t"}) == "t"
    compat = {"choices": [{"message": {"content": "m"}}]}
    assert shapes.completion_text(compat) == "m"
    assert shapes.completion_text({}) == ""


def test_vectors_parse_engine_shapes() -> None:
    """v1 ``embeddings``/``embedding`` shapes parse."""
    multi = {"model": "e5", "embeddings": [[1, 2], [3]]}
    assert shapes.vectors(multi) == [[1.0, 2.0], [3.0]]
    assert shapes.vectors({"embedding": [4]}) == [[4.0]]
    openai = {"data": [{"embedding": [5]}]}
    assert shapes.vectors(openai) == [[5.0]]
    assert shapes.vectors({}) == []


def test_client_imports_no_engine_internals() -> None:
    """The typed client never imports the forked engine tree."""
    root = Path(package.__file__).parent
    for name in ENGINE_SOURCES:
        text = (root / name).read_text()
        assert "airunner_engine" not in text, name
        assert "airunner_services" not in text, name


__all__ = [
    "test_client_imports_no_engine_internals",
    "test_completion_text_prefers_v1_content",
    "test_contract_major_gate",
    "test_slice2_gates_open_when_advertised",
    "test_slice2_wrappers_stay_opt_in",
    "test_wave2_wrappers_stay_opt_in",
    "test_wave3_gates_open_when_advertised",
    "test_wave3_wrappers_stay_opt_in",
    "test_vectors_parse_engine_shapes",
    "test_embeddings_empty_input_needs_no_network",
    "test_embeddings_keep_default_when_disabled",
    "test_engine_path_opt_in_only",
    "test_health_defaults_without_capability_map",
    "test_health_parses_full_capabilities",
    "test_health_refuses_incompatible_major",
    "test_paths_match_contract_v1",
]
