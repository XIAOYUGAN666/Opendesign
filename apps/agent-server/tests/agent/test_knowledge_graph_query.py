import inspect
import json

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

    response = json.loads(rendered)

    assert response["status"] == "ok"
    assert response["operation"] == "query"
    assert response["data"]["cypher"] == "MATCH (n:Clause) RETURN count(n) AS total LIMIT 1"
    assert response["data"]["documents"][0]["content"] == '{"total": 12}'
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


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, []),
        ({"total": 12}, [{"total": 12}]),
        ("no matching records", [{"text": "no matching records"}]),
    ],
)
def test_chain_records_normalize_supported_result_shapes(value, expected) -> None:
    assert module._chain_records(value) == expected


@pytest.mark.asyncio
async def test_query_does_not_hide_programming_errors(monkeypatch) -> None:
    runtime = module._KnowledgeGraphRuntime(model=object(), embeddings=object())
    monkeypatch.setattr(
        runtime,
        "_get_capabilities",
        lambda **_: (_ for _ in ()).throw(TypeError("broken invariant")),
    )

    with pytest.raises(TypeError, match="broken invariant"):
        await runtime.query(question="Count nodes")


@pytest.mark.asyncio
async def test_query_sanitizes_expected_model_failure(monkeypatch) -> None:
    class FakeProviderError(Exception):
        pass

    class BrokenChain:
        def invoke(self, _: object) -> object:
            raise FakeProviderError("do not expose provider details")

    async def broken_chain(_: module._GraphCapabilities) -> BrokenChain:
        return BrokenChain()

    runtime = module._KnowledgeGraphRuntime(model=object(), embeddings=object())
    runtime._capabilities = module._GraphCapabilities("schema-1", {}, ())
    runtime._capabilities_at = module.time.monotonic()
    monkeypatch.setattr(runtime, "_get_cypher_chain", broken_chain)
    monkeypatch.setattr(module, "APIError", FakeProviderError)

    payload = json.loads(await runtime.query(question="Count nodes"))

    assert payload["status"] == "unavailable"
    assert payload["error"]["code"] == "model_unavailable"
    assert "provider details" not in json.dumps(payload)


def test_executed_cypher_revalidates_chain_output() -> None:
    with pytest.raises(module._KnowledgeGraphRequestError) as error:
        module._executed_cypher(
            {"intermediate_steps": [{"query": "MATCH (n) DELETE n RETURN n"}]}
        )
    assert error.value.code == "unsafe_query"
