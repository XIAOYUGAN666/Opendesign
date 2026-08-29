import importlib
from pathlib import Path

from deepagents import FilesystemPermission
from langchain.agents.structured_output import ToolStrategy
from langchain.agents.middleware import (
    ModelCallLimitMiddleware,
    ToolCallLimitMiddleware,
    ToolRetryMiddleware,
)

from app.agent.params.subagents.knowledge_graph import middleware as knowledge_middleware
from app.agent.params.subagents.knowledge_graph import prompts, retrieval, tools


EXPECTED_TOOL_NAMES = [
    "search_document_evidence",
    "search_graph_evidence",
    "search_entity_neighborhood",
    "search_community_evidence",
    "query_knowledge_graph",
]


def test_dictionary_subagent_exposes_the_fixed_official_contract(monkeypatch) -> None:
    monkeypatch.setenv("DEEPSEEK_API_KEY", "deepseek-test")
    monkeypatch.setenv("OPENAI_API_KEY", "openai-test")
    module = importlib.import_module(
        "app.agent.params.subagents.knowledge_graph"
    )
    retrieval._clear_caches_for_tests()
    observed: dict[str, dict[str, object]] = {}

    class FakeChatDeepSeek:
        def __init__(self, **kwargs: object) -> None:
            observed["model"] = kwargs

    class FakeEmbeddings:
        def __init__(self, **kwargs: object) -> None:
            observed["embeddings"] = kwargs

    monkeypatch.setattr(retrieval, "ChatDeepSeek", FakeChatDeepSeek)
    monkeypatch.setattr(retrieval, "OpenAIEmbeddings", FakeEmbeddings)

    result = module.create_knowledge_graph_researcher()

    assert result["name"] == "knowledge-graph-researcher"
    assert "domain facts" in str(result["description"]).lower()
    assert [item.name for item in result["tools"]] == EXPECTED_TOOL_NAMES
    response_format = result["response_format"]
    assert isinstance(response_format, ToolStrategy)
    assert response_format.schema is module.ResearchResult
    assert response_format.schema_specs[0].schema is module.ResearchResult
    assert observed["model"] == {
        "model": "deepseek-v4-flash",
        "api_key": "deepseek-test",
        "temperature": 0,
        "timeout": 60.0,
        "max_retries": 1,
        "max_tokens": 4096,
        "extra_body": {"thinking": {"type": "disabled"}},
    }
    assert "embeddings" not in observed

    for graph_tool in result["tools"]:
        schema = graph_tool.args_schema.model_json_schema()
        assert list(schema["properties"]) == ["query"]
        assert schema["required"] == ["query"]

    middleware = result["middleware"]
    model_limit = next(
        item for item in middleware if isinstance(item, ModelCallLimitMiddleware)
    )
    assert model_limit.run_limit == 4
    assert model_limit.exit_behavior == "error"

    global_tool_limit = next(
        item
        for item in middleware
        if isinstance(item, ToolCallLimitMiddleware) and item.tool_name is None
    )
    assert global_tool_limit.run_limit == 3
    assert global_tool_limit.exit_behavior == "error"

    named_tool_limits = {
        item.tool_name: item
        for item in middleware
        if isinstance(item, ToolCallLimitMiddleware) and item.tool_name is not None
    }
    assert set(named_tool_limits) == set(EXPECTED_TOOL_NAMES)
    assert all(item.run_limit == 1 for item in named_tool_limits.values())
    assert all(item.exit_behavior == "error" for item in named_tool_limits.values())

    retry = next(item for item in middleware if isinstance(item, ToolRetryMiddleware))
    assert retry.max_retries == 1
    assert retry._tool_filter == EXPECTED_TOOL_NAMES

    deadline = next(
        item
        for item in middleware
        if isinstance(item, knowledge_middleware._KnowledgeGraphDeadlineMiddleware)
    )
    assert deadline.deadline_seconds == 180

    assert result["permissions"] == [
        FilesystemPermission(
            operations=["write"],
            paths=["/**"],
            mode="deny",
        )
    ]
    assert "state_schema" not in result
    assert "interrupt_on" not in result


def test_knowledge_graph_implementation_is_split_by_owned_responsibility() -> None:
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
    }
    knowledge_graph_dir = subagents_dir / "knowledge_graph"
    assert {path.name for path in knowledge_graph_dir.glob("*.py")} == {
        "__init__.py",
        "config.py",
        "definition.py",
        "middleware.py",
        "prompts.py",
        "queries.py",
        "retrieval.py",
        "schemas.py",
        "tools.py",
    }
    source = "\n".join(
        path.read_text(encoding="utf-8")
        for path in sorted(knowledge_graph_dir.glob("*.py"))
    )
    assert "DeepSeekReasoningChatModel" not in source
    assert "ModelEnvironment" not in source
    assert "reasoning_effort" not in source
    assert "FastMCP" not in source
    assert "llm-graph-builder" not in source


def test_cypher_tool_requires_a_natural_language_question() -> None:
    assert "natural-language question" in prompts.SYSTEM_PROMPT
    assert "never pass raw cypher" in prompts.SYSTEM_PROMPT.lower()
    assert "natural-language question" in tools.query_knowledge_graph.description
    assert "never raw cypher" in tools.query_knowledge_graph.description.lower()


def test_production_module_contains_no_legacy_runtime_or_dynamic_search_surface() -> None:
    knowledge_graph_dir = Path(__file__).resolve().parents[2].joinpath(
        "app", "agent", "params", "subagents", "knowledge_graph"
    )
    source = "\n".join(
        path.read_text(encoding="utf-8")
        for path in sorted(knowledge_graph_dir.glob("*.py"))
    )
    for forbidden in (
        "GraphDatabase",
        "READ_ACCESS",
        "RoutingControl",
        "_KnowledgeGraphRuntime",
        "_ReadOnlyDriver",
        "_ProtectedNeo4jGraph",
        "_GraphCapabilities",
        "_IndexCapability",
        "_rank_fusion",
        "_validate_cypher",
        "inspect_knowledge_graph",
        "dimension probe",
        "db.index.fulltext.queryNodes",
        "from_existing_graph",
        "pre_delete_collection",
    ):
        assert forbidden not in source
