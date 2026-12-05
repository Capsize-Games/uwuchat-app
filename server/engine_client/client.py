"""Typed HTTP client over engine contract v1.

Slice 1 covers DIALOGUE (``POST /api/v1/llm/chat``) plus local
embeddings, both gated by probed capabilities. Slice 2 adds
STT (multipart ``POST /transcribe``), TTS (JSON in, WAV bytes
out), art job start/status/result/cancel, and the read-only
model catalogs (LLM/STT/TTS/art) plus explicit LLM
load/unload. Wave 2 adds the cheap-stage tool loop, the
single-turn ``POST /api/v1/llm/dialogue``, full-param art
generate plus ``POST /art/png/validate``, and the RAG
backfill service. Wave 3 adds checkpointer persistence
(``POST/GET/DELETE /api/v1/llm/checkpoint/*``), the per-turn
bridge (``POST /api/v1/llm/turns/accumulate`` plus
``POST /api/v1/llm/turns/retrieve``), and tool classification
(``POST /api/v1/llm/tools/classify``). Every method raises
:class:`EngineUnavailable` on transport or version failure
so callers fall back to the legacy path. Wire shapes are
parsed in ``shapes.py``.
"""

from __future__ import annotations

from typing import Any

import httpx

from projects.uwuchat.server.engine_client.capabilities import (
    EngineCapabilities,
    from_health,
)
from projects.uwuchat.server.engine_client.shapes import (
    art_models,
    b64encode,
    completion_text,
    model_ids,
    stt_files,
    vectors,
    voice_ids,
)

CONTRACT_VERSION = "v1"

PATH_HEALTH = "/api/v1/health"
PATH_CHAT = "/api/v1/llm/chat"
PATH_COMPLETION = "/api/v1/llm/completion"
PATH_EMBED = "/api/embed"
PATH_EMBEDDINGS = "/api/embeddings"
PATH_STT = "/api/v1/stt/transcribe"
PATH_STT_MODELS = "/api/v1/stt/models"
PATH_TTS = "/api/v1/tts/synthesize"
PATH_TTS_MODELS = "/api/v1/tts/models"
PATH_TTS_VOICES = "/api/v1/tts/voices"
PATH_ART_GENERATE = "/api/v1/art/generate"
PATH_ART_STATUS = "/api/v1/art/status/{job_id}"
PATH_ART_RESULT = "/api/v1/art/result/{job_id}"
PATH_ART_CANCEL = "/api/v1/art/cancel/{job_id}"
PATH_ART_MODELS = "/api/v1/art/models"
PATH_LLM_MODELS = "/api/v1/llm/models"
PATH_LLM_LOAD = "/api/v1/llm/load"
PATH_LLM_UNLOAD = "/api/v1/llm/unload"
PATH_DIALOGUE = "/api/v1/llm/dialogue"
PATH_TOOLS_EXECUTE = "/api/v1/llm/tools/execute"
PATH_TOOLS_CATEGORIES = "/api/v1/llm/tools/categories"
PATH_ART_VALIDATE = "/api/v1/art/png/validate"
PATH_BACKFILL = "/api/v1/llm/rag/backfill"
PATH_BACKFILL_VECTORS = "/api/v1/llm/rag/backfill/vectors"
PATH_BACKFILL_STATUS = "/api/v1/llm/rag/backfill/status"
PATH_CHECKPOINT_SAVE = "/api/v1/llm/checkpoint/save"
PATH_CHECKPOINT_LOAD = "/api/v1/llm/checkpoint/load"
PATH_CHECKPOINT_CLEAR = "/api/v1/llm/checkpoint/{thread_id}"
PATH_CHECKPOINT_LIST = "/api/v1/llm/checkpoint/list"
PATH_CHECKPOINT_VERSIONS = "/api/v1/llm/checkpoint/versions"
PATH_CHECKPOINT_SERDE = (
    "/api/v1/llm/checkpoint/messages/serialize"
)
PATH_CHECKPOINT_DESERDE = (
    "/api/v1/llm/checkpoint/messages/deserialize"
)
PATH_TURNS_ACCUMULATE = "/api/v1/llm/turns/accumulate"
PATH_TURNS_RETRIEVE = "/api/v1/llm/turns/retrieve"
PATH_TOOLS_CLASSIFY = "/api/v1/llm/tools/classify"
PATH_TOOLS_CLASSIFY_TRAIN = "/api/v1/llm/tools/classify/train"
PATH_TOOLS_CLASSIFY_EVALUATE = "/api/v1/llm/tools/classify/evaluate"
PATH_TOOLS_CLASSIFY_SCORE = "/api/v1/llm/tools/classify/score"
PATH_WORLD_TICK = "/api/v1/world/tick"
PATH_WORLD_STATUS = "/api/v1/world/status"
PATH_WORLD_SCHEDULE = "/api/v1/world/schedule"
PATH_STREAM_PII = "/api/v1/stream/pii"


class EngineUnavailable(RuntimeError):
    """Raised when the engine cannot answer (fallback path)."""


class EngineClient:
    """Minimal typed client; one instance per engine base URL."""

    def __init__(
        self,
        base_url: str,
        api_key: str = "",
        timeout: float = 30.0,
    ) -> None:
        """Bind *base_url* (no network yet, key kept in memory)."""
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._timeout = timeout

    def _headers(self) -> dict[str, str]:
        """Return auth headers (key sent only when configured)."""
        if not self._api_key:
            return {}
        return {"Authorization": f"Bearer {self._api_key}"}

    def _post(self, path: str, payload: dict[str, Any]) -> Any:
        """POST *payload* to *path*; raise when unusable."""
        try:
            response = httpx.post(
                self._base_url + path,
                json=payload,
                headers=self._headers(),
                timeout=self._timeout,
            )
            response.raise_for_status()
        except Exception as exc:
            raise EngineUnavailable(str(exc)) from exc
        return response.json()

    def _post_files(
        self,
        path: str,
        files: dict[str, tuple[str, bytes, str]],
    ) -> Any:
        """POST a multipart upload; raise when unusable."""
        try:
            response = httpx.post(
                self._base_url + path,
                files=files,  # type: ignore[arg-type]
                headers=self._headers(),
                timeout=self._timeout,
            )
            response.raise_for_status()
        except Exception as exc:
            raise EngineUnavailable(str(exc)) from exc
        return response.json()

    def _post_bytes(self, path: str, payload: dict[str, Any]) -> bytes:
        """POST *payload*; return raw bytes; raise when unusable."""
        try:
            response = httpx.post(
                self._base_url + path,
                json=payload,
                headers=self._headers(),
                timeout=self._timeout,
            )
            response.raise_for_status()
        except Exception as exc:
            raise EngineUnavailable(str(exc)) from exc
        return response.content

    def _get(
        self,
        path: str,
        params: dict[str, str] | None = None,
    ) -> Any:
        """GET *path*; raise when unusable."""
        try:
            response = httpx.get(
                self._base_url + path,
                params=params,
                headers=self._headers(),
                timeout=self._timeout,
            )
            response.raise_for_status()
        except Exception as exc:
            raise EngineUnavailable(str(exc)) from exc
        return response.json()

    def _get_bytes(self, path: str) -> bytes:
        """GET *path*; return raw bytes; raise when unusable."""
        try:
            response = httpx.get(
                self._base_url + path,
                headers=self._headers(),
                timeout=self._timeout,
            )
            response.raise_for_status()
        except Exception as exc:
            raise EngineUnavailable(str(exc)) from exc
        return response.content

    def _delete(self, path: str) -> Any:
        """DELETE *path*; raise when unusable."""
        try:
            response = httpx.delete(
                self._base_url + path,
                headers=self._headers(),
                timeout=self._timeout,
            )
            response.raise_for_status()
        except Exception as exc:
            raise EngineUnavailable(str(exc)) from exc
        if not response.content:
            return {}
        return response.json()

    def capabilities(self) -> EngineCapabilities:
        """Probe ``/health`` and return parsed capabilities."""
        return from_health(self._get(PATH_HEALTH))

    def completion(
        self, messages: list[dict[str, str]], model: str = ""
    ) -> str:
        """Run one DIALOGUE completion; return the text."""
        payload: dict[str, Any] = {"messages": messages}
        if model:
            payload["model"] = model
        data = self._post(PATH_CHAT, payload)
        return str(completion_text(data))

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed *texts* via the engine local endpoint."""
        if not texts:
            return []
        try:
            data = self._post(PATH_EMBED, {"input": texts})
            return vectors(data)
        except EngineUnavailable:
            pass
        result: list[list[float]] = []
        for text in texts:
            single = self._post(PATH_EMBEDDINGS, {"input": text})
            parsed = vectors(single)
            result.append(parsed[0] if parsed else [])
        return result

    def transcribe(
        self,
        audio_b64: str,
        filename: str = "audio.wav",
        content_type: str = "audio/wav",
    ) -> str:
        """Transcribe base64 audio; return the text (slice 2)."""
        data = self._post_files(
            PATH_STT, stt_files(audio_b64, filename, content_type)
        )
        if isinstance(data, dict):
            return str(data.get("text", ""))
        return ""

    def synthesize(self, text: str, voice: str = "") -> str:
        """Synthesize *text*; return audio bytes as base64."""
        payload: dict[str, Any] = {"text": text}
        if voice:
            payload["voice"] = voice
        return b64encode(self._post_bytes(PATH_TTS, payload))

    def stt_models(self) -> list[str]:
        """List engine STT model ids (slice 2)."""
        return model_ids(self._get(PATH_STT_MODELS))

    def tts_models(self) -> list[str]:
        """List engine TTS model ids (slice 2)."""
        return model_ids(self._get(PATH_TTS_MODELS))

    def tts_voices(self, model_type: str = "") -> list[str]:
        """List engine TTS voice ids (slice 2)."""
        params = {"model_type": model_type} if model_type else None
        return voice_ids(self._get(PATH_TTS_VOICES, params))

    def art_generate(self, prompt: str, model: str = "") -> str:
        """Start an art job; return its job id (slice 2)."""
        payload: dict[str, Any] = {"prompt": prompt}
        if model:
            payload["model"] = model
        data = self._post(PATH_ART_GENERATE, payload)
        if isinstance(data, dict):
            return str(data.get("job_id", ""))
        return ""

    def art_status(self, job_id: str) -> dict[str, Any]:
        """Return one art job status document (slice 2)."""
        data = self._get(PATH_ART_STATUS.format(job_id=job_id))
        if isinstance(data, dict):
            return dict(data)
        return {}

    def art_result(self, job_id: str, index: int = 0) -> bytes:
        """Return one art result image as PNG bytes (slice 2)."""
        path = PATH_ART_RESULT.format(job_id=job_id)
        if index:
            path = f"{path}/{index}"
        return self._get_bytes(path)

    def art_cancel(self, job_id: str) -> dict[str, Any]:
        """Cancel one art job; return the ack document."""
        data = self._delete(PATH_ART_CANCEL.format(job_id=job_id))
        if isinstance(data, dict):
            return dict(data)
        return {}

    def art_models(self) -> list[dict[str, Any]]:
        """List installed engine art models (slice 2)."""
        return art_models(self._get(PATH_ART_MODELS))

    def llm_models(self) -> list[str]:
        """List engine LLM model ids (slice 2, model catalog)."""
        return model_ids(self._get(PATH_LLM_MODELS))

    def llm_load(self, model_id: str) -> dict[str, Any]:
        """Load one engine LLM model; explicit-only (slice 2)."""
        data = self._post(PATH_LLM_LOAD, {"model_id": model_id})
        if isinstance(data, dict):
            return dict(data)
        return {}

    def llm_unload(self) -> dict[str, Any]:
        """Unload the engine LLM; explicit-only (slice 2)."""
        data = self._post(PATH_LLM_UNLOAD, {})
        if isinstance(data, dict):
            return dict(data)
        return {}

    def dialogue(
        self,
        messages: list[dict[str, str]] | None = None,
        prompt: str = "",
        model: str = "",
        temperature: float = 0.7,
    ) -> dict[str, Any]:
        """Run one single-turn dialogue; return the document."""
        payload: dict[str, Any] = {"temperature": temperature}
        if messages:
            payload["messages"] = messages
        if prompt:
            payload["prompt"] = prompt
        if model:
            payload["model"] = model
        data = self._post(PATH_DIALOGUE, payload)
        if isinstance(data, dict):
            return dict(data)
        return {}

    def tool_execute(
        self,
        prompt: str,
        categories: list[str] | None = None,
        bound_tools: list[str] | None = None,
        conversation_id: int | None = None,
        max_iterations: int = 6,
    ) -> dict[str, Any]:
        """Run the cheap-stage tool loop (wave 2)."""
        payload: dict[str, Any] = {
            "prompt": prompt,
            "max_iterations": max_iterations,
        }
        if categories:
            payload["selected_categories"] = categories
        if bound_tools:
            payload["bound_tools"] = bound_tools
        if conversation_id is not None:
            payload["conversation_id"] = conversation_id
        data = self._post(PATH_TOOLS_EXECUTE, payload)
        if isinstance(data, dict):
            return dict(data)
        return {}

    def tool_categories(self) -> dict[str, Any]:
        """List tool categories (wave 2)."""
        data = self._get(PATH_TOOLS_CATEGORIES)
        if isinstance(data, dict):
            return dict(data)
        return {}

    def art_generate_full(
        self,
        prompt: str,
        negative_prompt: str = "",
        width: int = 1024,
        height: int = 1024,
        steps: int = 9,
        cfg_scale: float = 0.0,
        seed: int | None = None,
        checkpoint: str = "",
        scheduler: str = "",
        num_images: int = 1,
    ) -> str:
        """Start a full-param art job; return its job id."""
        payload: dict[str, Any] = {
            "prompt": prompt,
            "steps": max(1, int(steps)),
            "cfg_scale": float(cfg_scale),
            "num_images": max(1, int(num_images)),
        }
        if negative_prompt:
            payload["negative_prompt"] = negative_prompt
        if width:
            payload["width"] = int(width)
        if height:
            payload["height"] = int(height)
        if seed is not None:
            payload["seed"] = int(seed)
        if checkpoint:
            payload["checkpoint"] = checkpoint
        if scheduler:
            payload["scheduler"] = scheduler
        data = self._post(PATH_ART_GENERATE, payload)
        if isinstance(data, dict):
            return str(data.get("job_id", ""))
        return ""

    def art_validate(self, image_b64: str) -> dict[str, Any]:
        """Validate one base64 PNG (wave 2)."""
        data = self._post(
            PATH_ART_VALIDATE, {"image_b64": image_b64}
        )
        if isinstance(data, dict):
            return dict(data)
        return {}

    def backfill_run(
        self,
        tenant_key: str = "",
        batch_size: int = 50,
        scope: str = "all",
    ) -> dict[str, Any]:
        """Run the RAG backfill service (wave 2)."""
        payload: dict[str, Any] = {
            "batch_size": max(1, int(batch_size)),
            "scope": scope or "all",
        }
        if tenant_key:
            payload["tenant_key"] = tenant_key
        data = self._post(PATH_BACKFILL, payload)
        if isinstance(data, dict):
            return dict(data)
        return {}

    def backfill_vectors(
        self,
        tenant_key: str = "",
        texts: list[str] | None = None,
        ids: list[int] | None = None,
        scope: str = "all",
    ) -> dict[str, Any]:
        """Fetch plaintext backfill vectors (plain delegate)."""
        payload: dict[str, Any] = {
            "texts": list(texts or []),
            "scope": scope or "all",
        }
        if tenant_key:
            payload["tenant_key"] = tenant_key
        if ids is not None:
            payload["ids"] = list(ids)
        data = self._post(PATH_BACKFILL_VECTORS, payload)
        if isinstance(data, dict):
            return dict(data)
        return {}

    def backfill_status(self) -> dict[str, Any]:
        """Return backfill cooldown state (wave 2)."""
        data = self._get(PATH_BACKFILL_STATUS)
        if isinstance(data, dict):
            return dict(data)
        return {}

    def checkpoint_save(
        self,
        thread_id: str,
        checkpoint: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Save one checkpoint (wave 3)."""
        payload: dict[str, Any] = {
            "thread_id": thread_id,
            "checkpoint": dict(checkpoint) if checkpoint else {},
        }
        if metadata is not None:
            payload["metadata"] = dict(metadata)
        data = self._post(PATH_CHECKPOINT_SAVE, payload)
        if isinstance(data, dict):
            return dict(data)
        return {}

    def checkpoint_load(
        self, thread_id: str
    ) -> dict[str, Any]:
        """Load one checkpoint (wave 3)."""
        data = self._get(
            PATH_CHECKPOINT_LOAD, {"thread_id": thread_id}
        )
        if isinstance(data, dict):
            return dict(data)
        return {}

    def checkpoint_clear(
        self, thread_id: str
    ) -> dict[str, Any]:
        """Clear one thread checkpoint (wave 3)."""
        data = self._delete(
            PATH_CHECKPOINT_CLEAR.format(thread_id=thread_id)
        )
        if isinstance(data, dict):
            return dict(data)
        return {}

    def checkpoint_list(
        self,
        thread_id: str = "",
        thread_prefix: str = "",
        limit: int = 50,
    ) -> dict[str, Any]:
        """List checkpoints by thread/prefix (additive v1)."""
        payload: dict[str, Any] = {
            "limit": max(1, min(100, int(limit or 50)))
        }
        if thread_id:
            payload["thread_id"] = thread_id
        if thread_prefix:
            payload["thread_prefix"] = thread_prefix
        data = self._post(PATH_CHECKPOINT_LIST, payload)
        if isinstance(data, dict):
            return dict(data)
        return {}

    def checkpoint_versions(
        self, thread_id: str, limit: int = 50
    ) -> dict[str, Any]:
        """Version history for one thread (additive v1)."""
        data = self._post(
            PATH_CHECKPOINT_VERSIONS,
            {
                "thread_id": thread_id,
                "limit": max(1, min(100, int(limit or 50))),
            },
        )
        if isinstance(data, dict):
            return dict(data)
        return {}

    def checkpoint_messages_serialize(
        self, messages: list[dict[str, Any]]
    ) -> dict[str, Any]:
        """Serialize minimal messages to canonical (additive v1)."""
        data = self._post(
            PATH_CHECKPOINT_SERDE,
            {"messages": list(messages or [])},
        )
        if isinstance(data, dict):
            return dict(data)
        return {}

    def checkpoint_messages_deserialize(
        self, messages: list[dict[str, Any]]
    ) -> dict[str, Any]:
        """Deserialize canonical messages to minimal (additive v1)."""
        data = self._post(
            PATH_CHECKPOINT_DESERDE,
            {"messages": list(messages or [])},
        )
        if isinstance(data, dict):
            return dict(data)
        return {}

    def turn_accumulate(
        self,
        role: str,
        content: str,
        thread_id: str = "",
        conversation_id: int | None = None,
        metadata: dict[str, Any] | None = None,
        concern: str | None = None,
        voice: str | None = None,
        events: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Append one turn (wave 3; bridge state additive).

        ``concern``/``voice``/``events`` ride along only when
        supplied, so older payloads stay byte-identical.
        """
        payload: dict[str, Any] = {
            "role": role,
            "content": content,
        }
        if thread_id:
            payload["thread_id"] = thread_id
        if conversation_id is not None:
            payload["conversation_id"] = conversation_id
        if metadata is not None:
            payload["metadata"] = dict(metadata)
        if concern is not None:
            payload["concern"] = concern
        if voice is not None:
            payload["voice"] = voice
        if events is not None:
            payload["events"] = list(events)
        data = self._post(PATH_TURNS_ACCUMULATE, payload)
        if isinstance(data, dict):
            return dict(data)
        return {}

    def turn_retrieve(
        self,
        query: str,
        thread_id: str = "",
        conversation_id: int | None = None,
        limit: int = 3,
        mode: str = "lexical",
        min_score: float = 0.0,
        include_bridge_state: bool = False,
    ) -> dict[str, Any]:
        """Retrieve ranked turns (wave 3; semantic params additive).

        Non-default ``mode``/``min_score``/``include_bridge_state``
        ride along only when set, so older payloads stay
        byte-identical.
        """
        payload: dict[str, Any] = {
            "query": query,
            "limit": max(1, min(20, int(limit))),
        }
        if thread_id:
            payload["thread_id"] = thread_id
        if conversation_id is not None:
            payload["conversation_id"] = conversation_id
        if mode != "lexical":
            payload["mode"] = mode
        if min_score:
            payload["min_score"] = float(min_score)
        if include_bridge_state:
            payload["include_bridge_state"] = True
        data = self._post(PATH_TURNS_RETRIEVE, payload)
        if isinstance(data, dict):
            return dict(data)
        return {}

    def tool_classify(
        self,
        prompt: str,
        allowed_categories: list[str] | None = None,
        max_categories: int = 2,
    ) -> dict[str, Any]:
        """Classify one prompt (wave 3)."""
        payload: dict[str, Any] = {
            "prompt": prompt,
            "max_categories": max(1, min(4, int(max_categories))),
        }
        if allowed_categories:
            payload["allowed_categories"] = list(allowed_categories)
        data = self._post(PATH_TOOLS_CLASSIFY, payload)
        if isinstance(data, dict):
            return dict(data)
        return {}

    def tool_classifier_train(
        self,
        examples: list[dict[str, Any]],
        model_id: str = "",
        max_features: int = 2000,
    ) -> dict[str, Any]:
        """Train TF-IDF centroids (additive v1)."""
        payload: dict[str, Any] = {"examples": list(examples or [])}
        if model_id:
            payload["model_id"] = model_id
        if int(max_features) != 2000:
            payload["max_features"] = max(
                1, min(5000, int(max_features))
            )
        data = self._post(PATH_TOOLS_CLASSIFY_TRAIN, payload)
        if isinstance(data, dict):
            return dict(data)
        return {}

    def tool_classifier_evaluate(
        self,
        examples: list[dict[str, Any]],
        model_id: str = "",
        max_mismatches: int = 10,
        threshold: float = 0.05,
    ) -> dict[str, Any]:
        """Evaluate a stored classifier (additive v1)."""
        payload: dict[str, Any] = {"examples": list(examples or [])}
        if model_id:
            payload["model_id"] = model_id
        if int(max_mismatches) != 10:
            payload["max_mismatches"] = int(max_mismatches)
        if float(threshold) != 0.05:
            payload["threshold"] = float(threshold)
        data = self._post(PATH_TOOLS_CLASSIFY_EVALUATE, payload)
        if isinstance(data, dict):
            return dict(data)
        return {}

    def tool_classifier_score(
        self,
        prompt: str,
        model_id: str = "",
        max_categories: int = 2,
        allowed_categories: list[str] | None = None,
        threshold: float = 0.05,
    ) -> dict[str, Any]:
        """Score one prompt with a stored classifier."""
        payload: dict[str, Any] = {
            "prompt": prompt,
            "max_categories": max(1, min(8, int(max_categories))),
        }
        if model_id:
            payload["model_id"] = model_id
        if allowed_categories:
            payload["allowed_categories"] = list(allowed_categories)
        if float(threshold) != 0.05:
            payload["threshold"] = float(threshold)
        data = self._post(PATH_TOOLS_CLASSIFY_SCORE, payload)
        if isinstance(data, dict):
            return dict(data)
        return {}

    def world_tick(
        self,
        chatbots: list[dict[str, Any]] | None = None,
        tick_seconds: float | None = None,
    ) -> dict[str, Any]:
        """Advance one world tick (additive v1)."""
        payload: dict[str, Any] = {
            "chatbots": list(chatbots or [])
        }
        if tick_seconds is not None:
            payload["tick_seconds"] = float(tick_seconds)
        data = self._post(PATH_WORLD_TICK, payload)
        if isinstance(data, dict):
            return dict(data)
        return {}

    def world_status(self) -> dict[str, Any]:
        """Return the current world-tick tier/state summary."""
        data = self._get(PATH_WORLD_STATUS)
        if isinstance(data, dict):
            return dict(data)
        return {}

    def world_schedule(
        self,
        chatbot_id: int,
        tier: str = "active",
        schedule_id: str = "",
        interval_seconds: float | None = None,
    ) -> dict[str, Any]:
        """Register one scheduled world update."""
        payload: dict[str, Any] = {
            "chatbot_id": int(chatbot_id),
            "tier": tier,
        }
        if schedule_id:
            payload["schedule_id"] = schedule_id
        if interval_seconds is not None:
            payload["interval_seconds"] = float(interval_seconds)
        data = self._post(PATH_WORLD_SCHEDULE, payload)
        if isinstance(data, dict):
            return dict(data)
        return {}

    def stream_pii(
        self,
        chunks: list[str] | None = None,
        vault: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Restore vault placeholders across chunks (additive v1)."""
        payload: dict[str, Any] = {
            "chunks": list(chunks or []),
            "vault": dict(vault or {}),
        }
        data = self._post(PATH_STREAM_PII, payload)
        if isinstance(data, dict):
            return dict(data)
        return {}


__all__ = [
    "CONTRACT_VERSION",
    "EngineClient",
    "EngineUnavailable",
    "PATH_ART_CANCEL",
    "PATH_ART_GENERATE",
    "PATH_ART_MODELS",
    "PATH_ART_RESULT",
    "PATH_ART_STATUS",
    "PATH_ART_VALIDATE",
    "PATH_BACKFILL",
    "PATH_BACKFILL_STATUS",
    "PATH_CHAT",
    "PATH_CHECKPOINT_CLEAR",
    "PATH_CHECKPOINT_DESERDE",
    "PATH_CHECKPOINT_LIST",
    "PATH_CHECKPOINT_LOAD",
    "PATH_CHECKPOINT_SAVE",
    "PATH_CHECKPOINT_SERDE",
    "PATH_CHECKPOINT_VERSIONS",
    "PATH_COMPLETION",
    "PATH_DIALOGUE",
    "PATH_EMBED",
    "PATH_EMBEDDINGS",
    "PATH_HEALTH",
    "PATH_LLM_LOAD",
    "PATH_LLM_MODELS",
    "PATH_LLM_UNLOAD",
    "PATH_STT",
    "PATH_STT_MODELS",
    "PATH_TOOLS_CATEGORIES",
    "PATH_TOOLS_CLASSIFY",
    "PATH_TOOLS_CLASSIFY_EVALUATE",
    "PATH_TOOLS_CLASSIFY_SCORE",
    "PATH_TOOLS_CLASSIFY_TRAIN",
    "PATH_TOOLS_EXECUTE",
    "PATH_TURNS_ACCUMULATE",
    "PATH_TURNS_RETRIEVE",
    "PATH_TTS",
    "PATH_TTS_MODELS",
    "PATH_TTS_VOICES",
    "PATH_STREAM_PII",
    "PATH_WORLD_SCHEDULE",
    "PATH_WORLD_STATUS",
    "PATH_WORLD_TICK",
]
