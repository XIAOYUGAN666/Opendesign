import importlib
from pathlib import Path

from deepagents import FilesystemPermission


def test_dictionary_subagent_uses_fixed_models_and_three_tools(monkeypatch) -> None:
    monkeypatch.setenv("DEEPSEEK_API_KEY", "deepseek-test")
    monkeypatch.setenv("OPENAI_API_KEY", "openai-test")
    module = importlib.import_module(
        "app.agent.params.subagents.knowledge_graph_researcher"
    )

    observed: dict[str, dict[str, object]] = {}

    class FakeChatDeepSeek:
        def __init__(self, **kwargs: object) -> None:
            observed["model"] = kwargs

    class FakeEmbeddings:
        def __init__(self, **kwargs: object) -> None:
            observed["embeddings"] = kwargs

    monkeypatch.setattr(module, "ChatDeepSeek", FakeChatDeepSeek)
    monkeypatch.setattr(module, "OpenAIEmbeddings", FakeEmbeddings)

    result = module.create_knowledge_graph_researcher()

    assert result["name"] == "knowledge-graph-researcher"
    assert "domain facts" in str(result["description"]).lower()
    assert [item.name for item in result["tools"]] == [
        "inspect_knowledge_graph",
        "search_knowledge_graph",
        "query_knowledge_graph",
    ]
    assert observed["model"] == {
        "model": "deepseek-v4-flash",
        "api_key": "deepseek-test",
        "temperature": 0,
        "timeout": 60.0,
        "max_retries": 2,
        "max_tokens": 4096,
        "extra_body": {"thinking": {"type": "disabled"}},
    }
    assert observed["embeddings"] == {
        "model": "text-embedding-3-small",
        "api_key": "openai-test",
    }
    assert "response_format" not in result
    assert "middleware" not in result
    assert "state_schema" not in result
    assert "interrupt_on" not in result
    permissions = result["permissions"]
    assert permissions == [
        FilesystemPermission(
            operations=["write"],
            paths=["/**"],
            mode="deny",
        )
    ]


def test_all_production_implementation_stays_in_one_module() -> None:
    subagents_dir = (
        Path(__file__).resolve().parents[2]
        / "app"
        / "agent"
        / "params"
        / "subagents"
    )
    production_files = {path.name for path in subagents_dir.glob("*.py")}
    assert production_files == {
        "__init__.py",
        "factory.py",
        "knowledge_graph_researcher.py",
    }
    source = (subagents_dir / "knowledge_graph_researcher.py").read_text(
        encoding="utf-8"
    )
    assert "DeepSeekReasoningChatModel" not in source
    assert "ModelEnvironment" not in source
    assert "reasoning_effort" not in source
    assert "FastMCP" not in source
    assert "llm-graph-builder" not in source
