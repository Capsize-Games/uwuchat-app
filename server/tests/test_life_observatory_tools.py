import requests

from projects.uwuchat.server.tools import life_observatory_tools as tools


def test_timeline_tool_formats_gateway_result(monkeypatch):
    monkeypatch.setattr(tools, "_is_omnipotent", lambda: True)
    monkeypatch.setenv("CAPSIZE_KNOWLEDGE_PRIVATE_INFERENCE", "ollama")

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"result": [{
                "event_id": "git-activity:1",
                "event_type": "code_activity",
                "title": "3 commits",
                "source_ids": ["git:repo:abc"],
            }]}

    monkeypatch.setattr(requests, "post", lambda *args, **kwargs: Response())
    result = tools.get_life_timeline("2026-09-01", "2026-09-01")

    assert "code_activity" in result
    assert "git-activity:1" in result


def test_timeline_tools_are_private(monkeypatch):
    monkeypatch.setattr(tools, "_is_omnipotent", lambda: False)

    result = tools.search_life_timeline("milestone")

    assert "only available to the system assistant" in result


def test_timeline_gateway_failure_does_not_leak_endpoint(monkeypatch):
    monkeypatch.setattr(tools, "_is_omnipotent", lambda: True)
    monkeypatch.setenv("CAPSIZE_KNOWLEDGE_PRIVATE_INFERENCE", "ollama")

    def fail(*args, **kwargs):
        raise requests.ConnectionError("private endpoint")

    monkeypatch.setattr(requests, "post", fail)
    result = tools.generate_journal_draft("2026-09-01", "2026-09-01")

    assert result == "A private journal draft could not be generated right now."
    assert "private endpoint" not in result


def test_personal_knowledge_search_is_private_and_formats_records(monkeypatch):
    monkeypatch.setattr(tools, "_is_omnipotent", lambda: True)
    monkeypatch.setenv("CAPSIZE_KNOWLEDGE_PRIVATE_INFERENCE", "ollama")

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"result": [{
                "id": "memory-proposal:1",
                "status": "observed",
                "provenance": [{"source_type": "memory_proposal"}],
            }]}

    monkeypatch.setattr(requests, "post", lambda *args, **kwargs: Response())
    result = tools.search_personal_knowledge("local tools")

    assert "memory-proposal:1" in result
    assert "observed" in result


def test_personal_knowledge_search_is_private(monkeypatch):
    monkeypatch.setattr(tools, "_is_omnipotent", lambda: False)

    result = tools.search_personal_knowledge("local tools")

    assert "only available to the system assistant" in result


def test_private_creation_search_uses_separate_gateway_tool(monkeypatch):
    monkeypatch.setattr(tools, "_is_omnipotent", lambda: True)
    monkeypatch.setenv("CAPSIZE_KNOWLEDGE_PRIVATE_INFERENCE", "ollama")

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"result": [{"id": "creation-record:1", "content": "A lake story"}]}

    seen = {}

    def post(url, **kwargs):
        seen.update(url=url, payload=kwargs["json"])
        return Response()

    monkeypatch.setattr(requests, "post", post)
    result = tools.search_private_creation_knowledge("lake")

    assert "creation-record:1" in result
    assert seen["url"].endswith("/tools/search_private_creation_knowledge")
    assert seen["payload"]["query"] == "lake"


def test_private_health_search_uses_separate_local_gateway_tool(monkeypatch):
    monkeypatch.setattr(tools, "_is_omnipotent", lambda: True)
    monkeypatch.setenv("CAPSIZE_KNOWLEDGE_PRIVATE_INFERENCE", "ollama")

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"result": [{"id": "health-record:1", "scope": "private_health"}]}

    seen = {}

    def post(url, **kwargs):
        seen.update(url=url, payload=kwargs["json"])
        return Response()

    monkeypatch.setattr(requests, "post", post)
    result = tools.search_private_health_knowledge("sleep", 4)

    assert "health-record:1" in result
    assert seen["url"].endswith("/tools/search_private_health_knowledge")
    assert seen["payload"]["query"] == "sleep"
    assert seen["payload"]["limit"] == 4


def test_private_change_feed_is_cursorable_and_uses_its_dedicated_tool(monkeypatch):
    monkeypatch.setattr(tools, "_is_omnipotent", lambda: True)
    monkeypatch.setenv("CAPSIZE_KNOWLEDGE_PRIVATE_INFERENCE", "ollama")

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"result": {
                "changes": [{"change_id": 1, "action": "created", "scope": "private_self"}],
                "next_cursor": 1,
            }}

    seen = {}

    def post(url, **kwargs):
        seen.update(url=url, payload=kwargs["json"])
        return Response()

    monkeypatch.setattr(requests, "post", post)
    result = tools.list_private_knowledge_changes(4, 7)

    assert "next_cursor" in result
    assert seen["url"].endswith("/tools/list_private_knowledge_changes")
    assert seen["payload"]["cursor"] == 4
    assert seen["payload"]["limit"] == 7


def test_private_change_feed_is_private(monkeypatch):
    monkeypatch.setattr(tools, "_is_omnipotent", lambda: False)

    result = tools.list_private_knowledge_changes()

    assert "only available to the system assistant" in result


def test_private_tools_fail_closed_without_local_inference(monkeypatch):
    monkeypatch.setattr(tools, "_is_omnipotent", lambda: True)
    monkeypatch.delenv("CAPSIZE_KNOWLEDGE_PRIVATE_INFERENCE", raising=False)
    monkeypatch.setattr(
        tools,
        "_call_gateway",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AssertionError("private gateway must not be called")
        ),
    )

    result = tools.search_private_health_knowledge("genotype")

    assert "local-inference mode" in result


def test_private_tools_fail_closed_for_hosted_provider(monkeypatch):
    monkeypatch.setattr(tools, "_is_omnipotent", lambda: True)
    monkeypatch.setenv("CAPSIZE_KNOWLEDGE_PRIVATE_INFERENCE", "local")
    monkeypatch.setenv("AIRUNNER_LLM_PROVIDER", "openrouter")
    monkeypatch.setattr(
        tools,
        "_call_gateway",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AssertionError("private gateway must not be called")
        ),
    )

    result = tools.search_private_health_knowledge("genotype")

    assert "local-inference mode" in result


def test_personal_memory_proposal_is_reviewable_and_not_direct_fact(monkeypatch):
    monkeypatch.setattr(tools, "_is_omnipotent", lambda: True)
    monkeypatch.setenv("CAPSIZE_KNOWLEDGE_PRIVATE_INFERENCE", "ollama")

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"result": {"id": 7, "status": "pending"}}

    monkeypatch.setattr(requests, "post", lambda *args, **kwargs: Response())
    result = tools.propose_personal_memory("Prefers local-first tools")

    assert "pending" in result
    assert "7" in result


def test_personal_memory_proposal_is_private(monkeypatch):
    monkeypatch.setattr(tools, "_is_omnipotent", lambda: False)

    result = tools.propose_personal_memory("Prefers local-first tools")

    assert "only available to the system assistant" in result
