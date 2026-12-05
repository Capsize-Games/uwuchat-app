"""Slice-2 wire-shape tests for the typed engine client.

Pins the STT/TTS/art/model-management slices against engine
contract v1 without touching the network: a canned-transport
client feeds each method the exact v1 payload (plus garbage
variants), and the pure ``shapes`` helpers are asserted
directly. Happy, sad, and bad inputs are all covered.
"""

from __future__ import annotations

from typing import Any

from projects.uwuchat.server.engine_client import client as mod
from projects.uwuchat.server.engine_client import shapes


class CannedClient(mod.EngineClient):
    """EngineClient with scripted transport (no network)."""

    def __init__(self, canned: Any) -> None:
        """Bind canned payloads returned by every transport."""
        super().__init__("http://engine.invalid")
        self._canned = canned
        self.seen: dict[str, Any] = {}

    def _post(self, path: str, payload: dict[str, Any]) -> Any:
        """Record and return the canned payload."""
        self.seen["post"] = (path, payload)
        return self._canned

    def _post_files(self, path: str, files: Any) -> Any:
        """Record files map and return the canned payload."""
        self.seen["files"] = (path, files)
        return self._canned

    def _post_bytes(self, path: str, payload: dict[str, Any]) -> bytes:
        """Record and return canned bytes."""
        self.seen["post_bytes"] = (path, payload)
        assert isinstance(self._canned, bytes)
        return self._canned

    def _get(self, path: str, params: Any = None) -> Any:
        """Record and return the canned payload."""
        self.seen["get"] = (path, params)
        return self._canned

    def _get_bytes(self, path: str) -> bytes:
        """Record and return canned bytes."""
        self.seen["get_bytes"] = path
        assert isinstance(self._canned, bytes)
        return self._canned

    def _delete(self, path: str) -> Any:
        """Record and return the canned payload."""
        self.seen["delete"] = path
        return self._canned


def test_llm_models_reads_v1_list_shape() -> None:
    """v1 ``GET /models`` is a bare JSON array of entries."""
    client = CannedClient([{"id": "m1"}, {"id": "m2"}])
    assert client.llm_models() == ["m1", "m2"]
    assert client.seen["get"][0] == mod.PATH_LLM_MODELS


def test_catalog_parsers_tolerate_garbage() -> None:
    """Non-list catalog payloads yield empty lists, not crashes."""
    assert shapes.model_ids({}) == []
    assert shapes.model_ids(None) == []
    assert shapes.model_ids({"models": "nope"}) == []
    assert shapes.voice_ids({}) == []
    assert shapes.voice_ids({"voices": "nope"}) == []
    assert shapes.art_models([]) == []
    assert shapes.art_models({"models": "nope"}) == []


def test_voice_ids_parse_v1_catalog() -> None:
    """``GET /voices`` returns its voice id list."""
    assert shapes.voice_ids({"voices": ["a", "b"]}) == ["a", "b"]
    client = CannedClient({"voices": ["v1"]})
    assert client.tts_voices() == ["v1"]
    assert client.seen["get"] == (mod.PATH_TTS_VOICES, None)


def test_tts_voices_forwards_model_type() -> None:
    """The optional model_type filter reaches the query string."""
    client = CannedClient({"voices": []})
    assert client.tts_voices("openvoice") == []
    assert client.seen["get"][1] == {"model_type": "openvoice"}


def test_stt_files_uses_audio_field() -> None:
    """Transcribe posts multipart ``audio`` (v1 takes a file)."""
    files = shapes.stt_files("eA==", "clip.wav", "audio/wav")
    assert set(files) == {"audio"}
    assert files["audio"] == ("clip.wav", b"x", "audio/wav")


def test_transcribe_reads_v1_text() -> None:
    """``POST /transcribe`` returns ``{text, language?}``."""
    client = CannedClient({"text": "hello", "language": "en"})
    assert client.transcribe("eA==") == "hello"
    path, files = client.seen["files"]
    assert path == mod.PATH_STT
    assert files["audio"][1] == b"x"


def test_synthesize_returns_b64_of_wav_bytes() -> None:
    """``POST /synthesize`` serves WAV bytes, not a JSON blob."""
    client = CannedClient(b"RIFF....")
    assert client.synthesize("hi") == shapes.b64encode(b"RIFF....")
    path, payload = client.seen["post_bytes"]
    assert path == mod.PATH_TTS
    assert payload == {"text": "hi"}


def test_art_models_keep_generate_inputs() -> None:
    """Art entries keep ``path`` for ``POST /generate`` reuse."""
    entry = {"id": "a", "name": "A", "path": "/m/a"}
    client = CannedClient({"models": [entry], "base_dir": "/m"})
    assert client.art_models() == [entry]


def test_art_generate_status_cancel_round_trip() -> None:
    """Job start/status/cancel follow the v1 documents."""
    started = CannedClient({"job_id": "j1", "status": "running"})
    assert started.art_generate("a peak") == "j1"
    status = CannedClient({"job_id": "j1", "status": "done"})
    assert status.art_status("j1")["status"] == "done"
    assert status.seen["get"][0] == "/api/v1/art/status/j1"
    cancelled = CannedClient({"cancelled": True})
    assert cancelled.art_cancel("j1") == {"cancelled": True}


def test_art_result_addresses_indexed_png() -> None:
    """Result reads PNG bytes; nonzero index appends the segment."""
    client = CannedClient(b"\x89PNG....")
    assert client.art_result("j1") == b"\x89PNG...."
    assert client.seen["get_bytes"] == "/api/v1/art/result/j1"
    client.art_result("j1", 2)
    assert client.seen["get_bytes"] == "/api/v1/art/result/j1/2"


def test_llm_load_unload_send_v1_payloads() -> None:
    """Load posts ``{model_id}``; unload posts an empty body."""
    loader = CannedClient({"status": "success", "model": "m1"})
    assert loader.llm_load("m1")["status"] == "success"
    assert loader.seen["post"] == (mod.PATH_LLM_LOAD, {"model_id": "m1"})
    unloader = CannedClient({"status": "success"})
    assert unloader.llm_unload() == {"status": "success"}
    assert unloader.seen["post"] == (mod.PATH_LLM_UNLOAD, {})


def test_transport_failure_raises_engine_unavailable(
    monkeypatch: Any,
) -> None:
    """Dead engines surface as fallback, never raw httpx errors."""
    import httpx

    def _boom(*args: object, **kwargs: object) -> object:
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(httpx, "get", _boom)
    client = mod.EngineClient("http://engine.invalid")
    try:
        client.llm_models()
    except mod.EngineUnavailable:
        return
    raise AssertionError("expected EngineUnavailable")


__all__ = [
    "test_art_generate_status_cancel_round_trip",
    "test_art_models_keep_generate_inputs",
    "test_art_result_addresses_indexed_png",
    "test_catalog_parsers_tolerate_garbage",
    "test_llm_load_unload_send_v1_payloads",
    "test_llm_models_reads_v1_list_shape",
    "test_stt_files_uses_audio_field",
    "test_synthesize_returns_b64_of_wav_bytes",
    "test_transcribe_reads_v1_text",
    "test_transport_failure_raises_engine_unavailable",
    "test_tts_voices_forwards_model_type",
    "test_voice_ids_parse_v1_catalog",
]
