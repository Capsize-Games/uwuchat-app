from projects.uwuchat.hooks.pipeline import PipelineHooksMixin


def test_personal_context_formats_approved_records(monkeypatch):
    monkeypatch.setenv("CAPSIZE_KNOWLEDGE_PRIVATE_INFERENCE", "ollama")
    seen = {}

    def gateway(name, arguments, **_kwargs):
        seen.update(name=name, arguments=arguments)
        return [{
            "id": "record-1",
            "content": "Prefers local-first tools.",
            "source": "conversation:1",
        }]

    monkeypatch.setattr(
        "projects.uwuchat.server.tools.world_knowledge_tools._call_gateway",
        gateway,
    )

    result = PipelineHooksMixin().personal_knowledge_context(
        "local tools", 1, 2, True
    )

    assert result is not None
    assert "Approved personal knowledge" in result
    assert "Prefers local-first tools." in result
    assert "record-1" in result
    assert "conversation:1" in result
    assert seen["name"] == "search_personal_knowledge"
    assert seen["arguments"]["scope"] == "private_self"
    assert seen["arguments"]["subject"] == "person:joe"


def test_personal_context_fails_closed_for_non_system_paths(monkeypatch):
    def fail(*_args, **_kwargs):
        raise AssertionError("gateway must not be called")

    monkeypatch.setattr(
        "projects.uwuchat.server.tools.world_knowledge_tools._call_gateway",
        fail,
    )
    assert PipelineHooksMixin().personal_knowledge_context(
        "local tools", 1, 2, False
    ) is None


def test_personal_context_can_be_disabled(monkeypatch):
    monkeypatch.setenv("CAPSIZE_KNOWLEDGE_PROMPT_CONTEXT", "0")
    monkeypatch.setattr(
        "projects.uwuchat.server.tools.world_knowledge_tools._call_gateway",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AssertionError("disabled context must not call gateway")
        ),
    )
    assert PipelineHooksMixin().personal_knowledge_context(
        "local tools", 1, 2, True
    ) is None


def test_personal_context_fails_closed_without_local_inference(monkeypatch):
    monkeypatch.delenv("CAPSIZE_KNOWLEDGE_PRIVATE_INFERENCE", raising=False)
    monkeypatch.setattr(
        "projects.uwuchat.server.tools.world_knowledge_tools._call_gateway",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AssertionError("private context must not reach the gateway")
        ),
    )
    assert PipelineHooksMixin().personal_knowledge_context(
        "genotype", 1, 2, True
    ) is None


def test_personal_context_fails_closed_for_hosted_provider(monkeypatch):
    monkeypatch.setenv("CAPSIZE_KNOWLEDGE_PRIVATE_INFERENCE", "ollama")
    monkeypatch.setenv("AIRUNNER_LLM_PROVIDER", "openrouter")
    monkeypatch.setattr(
        "projects.uwuchat.server.tools.world_knowledge_tools._call_gateway",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AssertionError("private context must not reach the gateway")
        ),
    )
    assert PipelineHooksMixin().personal_knowledge_context(
        "genotype", 1, 2, True
    ) is None


def test_private_policy_reports_disabled_by_default(monkeypatch):
    from projects.uwuchat.server.private_context_policy import (
        private_inference_enabled,
        private_inference_provider,
    )

    monkeypatch.delenv("CAPSIZE_KNOWLEDGE_PRIVATE_INFERENCE", raising=False)
    assert private_inference_enabled() is False
    assert private_inference_provider() == "disabled"
