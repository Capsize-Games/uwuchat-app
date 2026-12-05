import requests

from projects.uwuchat.server.tools import world_knowledge_tools as tools


def _enable_system_bot(monkeypatch):
    monkeypatch.setattr(tools, "_is_omnipotent", lambda: True)


def test_search_formats_citations(monkeypatch):
    _enable_system_bot(monkeypatch)

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"result": {"hits": [{
                "title": "A study",
                "doi": "10.1000/example",
                "chunk_id": 42,
                "review_status": "reviewed",
                "text": "Evidence text.",
            }]}}

    monkeypatch.setattr(requests, "post", lambda *args, **kwargs: Response())
    result = tools.search_world_knowledge("memory", 1)

    assert "A study" in result
    assert "10.1000/example" in result
    assert "Chunk: 42" in result


def test_non_system_chatbot_cannot_search(monkeypatch):
    monkeypatch.setattr(tools, "_is_omnipotent", lambda: False)
    result = tools.search_world_knowledge("memory")

    assert "only available to the system assistant" in result


def test_gateway_failure_is_user_safe(monkeypatch):
    _enable_system_bot(monkeypatch)

    def fail(*args, **kwargs):
        raise requests.ConnectionError("private endpoint")

    monkeypatch.setattr(requests, "post", fail)
    result = tools.search_world_knowledge("memory")

    assert result == "The public research corpus is not reachable right now."
    assert "private endpoint" not in result


def test_fetched_chunk_preserves_id_and_title(monkeypatch):
    _enable_system_bot(monkeypatch)

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"result": {
                "id": 91689,
                "paper_id": 2657,
                "title": "A paper",
                "doi": "10.1234/example",
                "text": "Evidence text.",
            }}

    monkeypatch.setattr(requests, "post", lambda *args, **kwargs: Response())
    result = tools.fetch_world_chunk(91689)

    assert "Chunk: 91689" in result
    assert "A paper" in result


def test_project_search_does_not_expose_filesystem_paths(monkeypatch):
    _enable_system_bot(monkeypatch)

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"result": [{
                "source_id": "project-doc:1",
                "title": "Roadmap",
                "path": "/private/path/README.md",
                "snippet": "Memory retrieval is next.",
            }]}

    monkeypatch.setattr(requests, "post", lambda *args, **kwargs: Response())
    result = tools.search_my_projects("memory", 1)

    assert "Memory retrieval is next." in result
    assert "/private/path" not in result
