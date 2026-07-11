import inspect

import pytest

import app.agent.params.subagents.knowledge_graph_researcher as module


@pytest.mark.asyncio
async def test_text2cypher_is_lazy_fixed_model_and_return_direct(monkeypatch) -> None:
    observed: dict[str, object] = {}

    class FakeChain:
        @classmethod
        def from_llm(cls, **kwargs):
            observed.update(kwargs)
            return cls()

        def invoke(self, payload):
            assert payload == {"query": "How many timber clauses exist?"}
            return {"result": [{"total": 12}], "intermediate_steps": [{"query": "MATCH (n:Clause) RETURN count(n) AS total LIMIT 1"}]}

    monkeypatch.setattr(module, "GraphCypherQAChain", FakeChain)
    runtime = module._KnowledgeGraphRuntime(model=object(), embeddings=object())
    runtime._protected_graph = object()
    runtime._capabilities = module._GraphCapabilities("schema-1", {"node_props": {}, "rel_props": {}, "relationships": []}, ())
    runtime._capabilities_at = module.time.monotonic()
    rendered = await runtime.query(question="How many timber clauses exist?")

    assert "12" in rendered
    assert observed["llm"] is runtime.model
    assert observed["graph"] is runtime._protected_graph
    assert observed["validate_cypher"] is True
    assert observed["return_direct"] is True
    assert observed["return_intermediate_steps"] is True
    assert observed["top_k"] == 8
    assert observed["allow_dangerous_requests"] is True


def test_structured_query_path_does_not_call_vector_search() -> None:
    source = inspect.getsource(module._KnowledgeGraphRuntime.query)
    assert ".search(" not in source
    assert "_get_cypher_chain" in source
