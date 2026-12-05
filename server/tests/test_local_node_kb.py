"""Local Node Wave 14 F34 proof: KB search positive.

Harness seeds only (no product-behavior change). A tiny corpus
is registered through the real RPC folder sync, written with
``PgVectorStore.add_document_chunks`` — the Wave 8 SQLite cosine
store write the worker indexer calls — and searched through
``PgVectorStore.similarity_search``, the entry point
``rag_search_mixin.get_document_context`` calls (F34 has no
client search spelling). The node selects the local embedder
offline, but a fresh node data dir stages no e5 weights, so the
embedder is a test double in the ``_FakeEmbedding`` shape of
``server/tests/test_sqlite_vector_store.py``. Proof label:
double-backed embedder, real store+ranking.
"""

from __future__ import annotations

import hashlib
import os
import re
import zlib
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace

import pytest
from airunner_engine.database.models.document_chunk import EMBEDDING_DIM
from fastapi.testclient import TestClient

from projects.uwuchat.local_node.boot import LocalNode
from projects.uwuchat.local_node.config import resolve_config

_EMAIL = "wave14-kb@example.local"
_PASSWORD = "correct horse battery staple 42!"
_CORPUS = {
    "harbor-notes.txt": "harbor anchor tide lantern harbor anchor tide",
    "orchard-notes.txt": "orchard blossom prune ladder tide",
    "workshop-notes.txt": "workshop anvil hammer forge vise",
}
_QUERY = "harbor anchor tide"


class _HashEmbedding:
    """Deterministic bag-of-words embedder (test double)."""

    def embed_documents(
        self, texts: list[str], priority: str = "live"
    ) -> list[list[float]]:
        """Embed passages, stripping the e5 passage prefix."""
        del priority
        return [self._vector(t.removeprefix("passage: ")) for t in texts]

    def embed_query(
        self, text: str, priority: str = "live"
    ) -> list[float]:
        """Embed one query, stripping the e5 query prefix."""
        del priority
        return self._vector(text.removeprefix("query: "))

    @staticmethod
    def _vector(text: str) -> list[float]:
        """Return token counts hashed into EMBEDDING_DIM axes."""
        vector = [0.0] * EMBEDDING_DIM
        for token in re.findall(r"[a-z0-9]+", text.lower()):
            vector[zlib.crc32(token.encode()) % EMBEDDING_DIM] += 1.0
        return vector


@pytest.fixture(scope="module")
def node(tmp_path_factory: pytest.TempPathFactory) -> Iterator:
    """Boot one Local Node on fresh data for the module."""
    static_dir = tmp_path_factory.mktemp("wave14-kb-static")
    (static_dir / "index.html").write_text(
        "<html><body>W14KB</body></html>", encoding="utf-8")
    config = resolve_config(
        data_dir=tmp_path_factory.mktemp("wave14-kb-data"),
        static_dir=static_dir, environ={})
    booted = LocalNode(config)
    booted.build_app()
    yield SimpleNamespace(node=booted, app=booted.app, config=config)
    booted.close()


@pytest.fixture(scope="module")
def client(node: SimpleNamespace) -> Iterator[TestClient]:
    """Yield a TestClient inside the booted app lifespan."""
    with TestClient(node.app) as test_client:
        yield test_client


def _reset_limiter() -> None:
    """Clear the shared auth limiter (tier-switching pattern)."""
    from extensions.auth.server.limiter import limiter

    limiter.reset()


@pytest.fixture(scope="module")
def owner(client: TestClient) -> dict:
    """Register the Wave 14 owner once; return its tokens."""
    _reset_limiter()
    resp = client.post("/api/v1/auth/register", json={
        "email": _EMAIL, "password": _PASSWORD, "tos_agreed": True,
        "age_confirmed": True, "entertainment_confirmed": True})
    assert resp.status_code == 201, resp.text
    return resp.json()


def _list_docs(client: TestClient, owner: dict) -> list[dict]:
    """List KB documents with the client's RPC spelling."""
    url = f"/api/v1/events?token={owner['access_token']}"
    with client.websocket_connect(url) as sock:
        assert sock.receive_json()["type"] == "bootstrap"
        sock.send_json({
            "type": "rpc", "id": "kb", "method": "GET",
            "path": "/api/v1/knowledge-base/documents", "body": {}})
        frame = sock.receive_json()
        while frame.get("id") != "kb":
            frame = sock.receive_json()
    assert frame["status"] == 200, frame
    return frame["body"]["documents"]


def _doc_id(path: str) -> str:
    """Mirror ``RAGDocumentMixin._generate_doc_id`` exactly."""
    normalized = os.path.normpath(os.path.abspath(path))
    return hashlib.md5(normalized.encode()).hexdigest()


def _load_chunks(row: dict, doc_id: str) -> list:
    """Load and split one file like the worker indexer does."""
    from airunner_engine.llm.managers.agent.document_loader import (
        load_documents_from_file,
    )
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    docs = load_documents_from_file(row["path"])
    for doc in docs:
        doc.metadata["file_name"] = row["name"]
        doc.metadata["doc_id"] = doc_id
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=512, chunk_overlap=50)
    return splitter.split_documents(docs)


def _index_one(row: dict, embedder: _HashEmbedding) -> str:
    """Index one document like ``_index_single_document`` does."""
    import datetime

    from airunner_engine.database.models.document import Document
    from airunner_engine.llm.managers.agent.pgvector_store import (
        PgVectorStore,
    )

    doc_id = _doc_id(row["path"])
    written = PgVectorStore.add_document_chunks(
        document_id=row["id"], doc_id=doc_id,
        documents=_load_chunks(row, doc_id), embedding_model=embedder)
    assert written >= 1
    path = Path(row["path"])
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    now = datetime.datetime.now(
        datetime.UTC).replace(tzinfo=None)
    assert Document.objects.update(
        pk=row["id"], indexed=True, file_hash=digest,
        indexed_at=now, file_size=path.stat().st_size)
    return doc_id


def _seed_corpus(data_dir: Path) -> None:
    """Write the tiny corpus into the node knowledge-base dir."""
    kb_dir = data_dir / "knowledge_base"
    kb_dir.mkdir(parents=True, exist_ok=True)
    for name, text in _CORPUS.items():
        (kb_dir / name).write_text(text, encoding="utf-8")


def _assert_ranked(hits: list, doc_ids: dict[str, str]) -> None:
    """Assert ranked hits: harbor first, scores decreasing."""
    names = [h.document.metadata["file_name"] for h in hits]
    scores = [h.score for h in hits]
    assert names == list(_CORPUS), names
    assert scores[0] > scores[1] >= scores[2], scores
    assert "harbor" in hits[0].document.page_content
    assert hits[0].document.metadata["document_id"] == doc_ids[
        "harbor-notes.txt"]


def test_kb_search_ranks_indexed_corpus(
    node: SimpleNamespace, client: TestClient, owner: dict,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """F34: indexed corpus returns ranked cosine hits (double)."""
    from airunner_engine.api.routes import knowledge_base_watch
    from airunner_engine.llm.managers.agent.pgvector_store import (
        PgVectorStore,
    )

    from projects.uwuchat.server.embedding_provider import (
        embedding_backend,
    )

    data_dir = Path(node.config.data_dir)
    assert os.environ["AIRUNNER_BASE_PATH"] == str(data_dir)
    # settings froze the hosted base path at first import; point
    # the watcher's cached copy at the node data dir boot set.
    monkeypatch.setattr(
        knowledge_base_watch, "AIRUNNER_BASE_PATH", str(data_dir))
    assert embedding_backend() == "local"
    e5_cfg = (data_dir / "text/models/llm/embedding"
              / "intfloat/e5-large/config.json")
    assert not e5_cfg.is_file()  # fresh node: double justified
    _seed_corpus(data_dir)
    rows = _list_docs(client, owner)
    assert {r["name"] for r in rows} == set(_CORPUS)
    assert all(r["indexed"] is False for r in rows)
    embedder = _HashEmbedding()
    doc_ids = {r["name"]: _index_one(r, embedder) for r in rows}
    assert all(r["indexed"] for r in _list_docs(client, owner))
    hits = PgVectorStore.similarity_search(
        _QUERY, embedder, 3, list(doc_ids.values()))
    _assert_ranked(hits, doc_ids)
