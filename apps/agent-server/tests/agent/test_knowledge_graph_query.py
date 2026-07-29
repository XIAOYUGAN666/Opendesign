import json

import httpx
from openai import APIStatusError

import app.agent.params.subagents.knowledge_graph_researcher as module


def test_graph_uses_official_base_schema_without_a_whole_graph_scan(monkeypatch) -> None:
    module._clear_caches_for_tests()
    calls: list[dict[str, object]] = []

    class FakeGraph:
        pass

    def fake_graph(**kwargs: object) -> FakeGraph:
        calls.append(kwargs)
        return FakeGraph()

    monkeypatch.setattr(
        module,
        "_load_neo4j_settings",
        lambda: module._Neo4jSettings(
            uri="bolt://example", username="neo4j", password="secret", database="neo4j"
        ),
    )
    monkeypatch.setattr(module, "Neo4jGraph", fake_graph)

    module._get_graph()

    assert calls == [
        {
            "url": "bolt://example",
            "username": "neo4j",
            "password": "secret",
            "database": "neo4j",
            "timeout": 30,
            "sanitize": True,
            "refresh_schema": True,
            "enhanced_schema": False,
        }
    ]


def test_cypher_chain_uses_the_fixed_official_configuration(monkeypatch) -> None:
    assert hasattr(module, "_get_cypher_chain")
    calls: list[dict[str, object]] = []
    module._clear_caches_for_tests()
    model = object()
    graph = object()

    class FakeChain:
        pass

    def fake_from_llm(**kwargs: object) -> FakeChain:
        calls.append(kwargs)
        return FakeChain()

    monkeypatch.setattr(module, "_get_model", lambda: model)
    monkeypatch.setattr(module, "_get_graph", lambda: graph)
    monkeypatch.setattr(
        module.GraphCypherQAChain,
        "from_llm",
        fake_from_llm,
    )

    module._get_cypher_chain()

    assert calls == [
        {
            "cypher_llm": model,
            "qa_llm": model,
            "graph": graph,
            "validate_cypher": True,
            "return_direct": True,
            "return_intermediate_steps": True,
            "top_k": 8,
            "allow_dangerous_requests": True,
            "cypher_prompt": module._CYPHER_PROMPT,
            "include_types": list(module._CYPHER_SCHEMA_TYPES),
        }
    ]


def test_query_tool_executes_the_chain_once_and_returns_bounded_records(monkeypatch) -> None:
    calls: list[dict[str, str]] = []

    class FakeChain:
        def invoke(self, inputs: dict[str, str]) -> dict[str, object]:
            calls.append(inputs)
            return {
                "result": [{"completed_documents": 5}],
                "intermediate_steps": [
                    {
                        "query": (
                            "MATCH (d:Document) RETURN count(d) AS completed_documents"
                        )
                    }
                ],
            }

    monkeypatch.setattr(module, "_get_cypher_chain", lambda: FakeChain())

    rendered = module.query_knowledge_graph.invoke(
        {"query": "How many completed documents are available?"}
    )
    result = json.loads(rendered)

    assert calls == [{"query": "How many completed documents are available?"}]
    assert result["status"] == "success"
    assert result["records"] == [{"completed_documents": 5}]
    assert result["cypher"] == (
        "MATCH (d:Document) RETURN count(d) AS completed_documents"
    )
    assert len(rendered) <= 12000


def test_query_tool_returns_no_evidence_for_empty_records(monkeypatch) -> None:
    class FakeChain:
        def invoke(self, inputs: dict[str, str]) -> dict[str, object]:
            return {"result": [], "intermediate_steps": [{"query": "MATCH (n) RETURN n"}]}

    monkeypatch.setattr(module, "_get_cypher_chain", lambda: FakeChain())

    rendered = module.query_knowledge_graph.invoke({"query": "missing"})
    result = json.loads(rendered)

    assert result["status"] == "no_evidence"
    assert result["records"] == []


def test_query_tool_safely_reports_non_retryable_provider_status(monkeypatch) -> None:
    class BrokenChain:
        def invoke(self, inputs: dict[str, str]) -> dict[str, object]:
            response = httpx.Response(
                402,
                request=httpx.Request("POST", "https://provider.example/chat/completions"),
            )
            raise APIStatusError("insufficient balance", response=response, body={})

    monkeypatch.setattr(module, "_get_cypher_chain", lambda: BrokenChain())

    rendered = module.query_knowledge_graph.invoke({"query": "count documents"})
    result = json.loads(rendered)

    assert result["status"] == "unavailable"
    assert result["error_code"] == "retriever_unavailable"
    assert "balance" not in rendered.lower()
