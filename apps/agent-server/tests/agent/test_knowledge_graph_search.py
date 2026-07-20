import json
from pathlib import Path

import pytest
from langchain_core.documents import Document

import app.agent.params.subagents.knowledge_graph_researcher as module


def make_dimension_compatible_runtime() -> module._KnowledgeGraphRuntime:
    class FakeEmbeddings:
        async def aembed_query(self, text: str) -> list[float]:
            return [0.0] * 1536

    runtime = module._KnowledgeGraphRuntime(model=object(), embeddings=FakeEmbeddings())
    runtime._graph = object()
    runtime._protected_graph = object()
    runtime._capabilities = module._GraphCapabilities(
        fingerprint="schema-1",
        schema={},
        indexes=(
            module._IndexCapability(
                name="vector",
                type="VECTOR",
                entity_type="NODE",
                labels_or_types=("Clause",),
                properties=("embedding",),
                state="ONLINE",
                dimensions=1536,
                similarity_function="cosine",
            ),
        ),
    )
    runtime._capabilities_at = module.time.monotonic()
    return runtime


@pytest.mark.asyncio
async def test_similarity_uses_only_compatible_existing_index(monkeypatch) -> None:
    calls: list[dict[str, object]] = []

    class FakeVector:
        @classmethod
        def from_existing_index(cls, embedding, **kwargs):
            calls.append(kwargs)
            return cls()

        def similarity_search_with_score(self, question, *, k, filter):
            assert question == "timber beam stability"
            assert k == 8
            assert filter == {"standard": "EC5"}
            return [(Document(page_content="evidence", metadata={"id": "1"}), 0.8)]

    class FakeEmbeddings:
        async def aembed_query(self, text: str) -> list[float]:
            assert text == "dimension probe"
            return [0.0] * 1536

    monkeypatch.setattr(module, "Neo4jVector", FakeVector)
    runtime = module._KnowledgeGraphRuntime(model=object(), embeddings=FakeEmbeddings())
    runtime._graph = object()
    runtime._protected_graph = object()
    runtime._capabilities = module._GraphCapabilities(
        fingerprint="schema-1",
        schema={},
        indexes=(
            module._IndexCapability(
                name="clause_vector", type="VECTOR", entity_type="NODE",
                labels_or_types=("Clause",), properties=("embedding",),
                state="ONLINE", dimensions=1536, similarity_function="cosine",
            ),
        ),
    )
    runtime._capabilities_at = module.time.monotonic()
    rendered = await runtime.search(module._SearchInput(
        question="timber beam stability", strategy="similarity",
        index_name="clause_vector", metadata_filter={"standard": "EC5"},
    ))

    response = json.loads(rendered)
    assert response["status"] == "ok"
    assert response["operation"] == "search"
    assert response["data"]["documents"][0]["content"] == "evidence"
    assert calls[0]["index_name"] == "clause_vector"
    assert calls[0]["graph"] is runtime._protected_graph


def test_write_vector_apis_are_not_referenced() -> None:
    source = Path(module.__file__).read_text(encoding="utf-8")
    for forbidden in (
        "from_documents(", "from_texts(", "add_texts(", "add_embeddings(",
        "create_new_index(", "create_new_keyword_index(",
    ):
        assert forbidden not in source


@pytest.mark.asyncio
@pytest.mark.parametrize(("k", "fetch_k"), [(9, 9), (8, 33)])
async def test_search_rejects_resource_limits(k: int, fetch_k: int) -> None:
    runtime = module._KnowledgeGraphRuntime(model=object(), embeddings=object())
    rendered = await runtime.search(module._SearchInput(
        question="timber", strategy="similarity", index_name="vector", k=k, fetch_k=fetch_k,
    ))
    response = json.loads(rendered)
    assert response["status"] == "invalid_request"
    assert response["error"]["code"] == "invalid_parameters"
    assert response["error"]["message"] == "Search limits are invalid"


def test_hybrid_requires_matching_entity_scope() -> None:
    vector = module._IndexCapability("vector", "VECTOR", "NODE", ("Clause",), ("embedding",), "ONLINE", 1536, "cosine")
    fulltext = module._IndexCapability("keyword", "FULLTEXT", "NODE", ("Material",), ("text",), "ONLINE", None, None)
    assert module._compatible_hybrid_pair(vector, fulltext) is False


def test_offline_index_is_rejected() -> None:
    capabilities = module._GraphCapabilities(
        fingerprint="schema-1", schema={},
        indexes=(module._IndexCapability("vector", "VECTOR", "NODE", ("Clause",), ("embedding",), "POPULATING", 1536, "cosine"),),
    )
    with pytest.raises(ValueError):
        module._online_index(capabilities, name="vector", expected_type="VECTOR")


@pytest.mark.asyncio
async def test_relationship_vector_uses_existing_relationship_index(monkeypatch) -> None:
    calls: list[str] = []

    class FakeVector:
        @classmethod
        def from_existing_relationship_index(cls, embedding, **kwargs):
            calls.append(kwargs["index_name"])
            return cls()

        @classmethod
        def from_existing_index(cls, embedding, **kwargs):
            pytest.fail("node constructor must not be used")

    monkeypatch.setattr(module, "Neo4jVector", FakeVector)
    runtime = module._KnowledgeGraphRuntime(model=object(), embeddings=object())
    runtime._graph = object()
    runtime._protected_graph = object()
    index = module._IndexCapability("relation_vector", "VECTOR", "RELATIONSHIP", ("MENTIONS",), ("embedding",), "ONLINE", 1536, "cosine")
    capabilities = module._GraphCapabilities("schema-1", {}, (index,))
    await runtime._vector_store(capabilities=capabilities, index=index, retrieval_query="")
    assert calls == ["relation_vector"]


@pytest.mark.asyncio
async def test_dimension_mismatch_is_not_queried(monkeypatch) -> None:
    class FakeEmbeddings:
        async def aembed_query(self, text: str) -> list[float]:
            return [0.0] * 1536

    class ForbiddenVector:
        @classmethod
        def from_existing_index(cls, embedding, **kwargs):
            pytest.fail("incompatible index must not be opened")

    monkeypatch.setattr(module, "Neo4jVector", ForbiddenVector)
    runtime = module._KnowledgeGraphRuntime(model=object(), embeddings=FakeEmbeddings())
    runtime._graph = object()
    runtime._capabilities = module._GraphCapabilities("schema-1", {}, (
        module._IndexCapability("vector", "VECTOR", "NODE", ("Clause",), ("embedding",), "ONLINE", 768, "cosine"),
    ))
    runtime._capabilities_at = module.time.monotonic()
    rendered = await runtime.search(module._SearchInput(question="timber", strategy="similarity", index_name="vector"))
    response = json.loads(rendered)
    assert response["status"] == "invalid_request"
    assert response["error"]["code"] == "embedding_dimension_mismatch"
    assert response["error"]["message"] == "Embedding dimension does not match the vector index."


@pytest.mark.asyncio
async def test_unsafe_retrieval_query_is_rejected_before_vector_open(monkeypatch) -> None:
    runtime = make_dimension_compatible_runtime()
    monkeypatch.setattr(runtime, "_vector_store", lambda **kwargs: pytest.fail("unsafe retrieval query must stop first"))
    rendered = await runtime.search(module._SearchInput(
        question="timber", strategy="vector_cypher", index_name="vector",
        retrieval_query="MATCH (n) DELETE n RETURN n LIMIT 1",
    ))
    response = json.loads(rendered)
    assert response["status"] == "invalid_request"
    assert response["error"]["code"] == "unsafe_query"


@pytest.mark.asyncio
async def test_fulltext_query_returns_map_without_tostring(monkeypatch) -> None:
    runtime = make_dimension_compatible_runtime()
    observed: dict[str, object] = {}

    class ProtectedGraph:
        def query(self, query: str, params: dict[str, object]) -> list[dict[str, object]]:
            observed["query"] = query
            observed["params"] = params
            return [{"text": {"title": "EC5", "content": "stability"}, "score": 0.9, "metadata": {"id": "ec5-1"}}]

    runtime._protected_graph = ProtectedGraph()
    index = module._IndexCapability(
        "clause_fulltext", "FULLTEXT", "NODE", ("Clause",), ("content",), "ONLINE", None, None
    )

    records = await runtime._fulltext_records(index=index, question="stability", limit=1)

    assert records[0]["text"] == {"title": "EC5", "content": "stability"}
    assert "toString(properties" not in str(observed["query"])
    assert "properties(node) AS text" in str(observed["query"])


@pytest.mark.asyncio
async def test_search_sanitizes_expected_embedding_failure(monkeypatch) -> None:
    class FakeProviderError(Exception):
        pass

    async def broken_dimension() -> int:
        raise FakeProviderError("api key should never appear in output")

    runtime = make_dimension_compatible_runtime()
    monkeypatch.setattr(module, "APIError", FakeProviderError)
    monkeypatch.setattr(runtime, "_embedding_dimension", broken_dimension)

    rendered = await runtime.search(
        module._SearchInput(
            question="engineering",
            strategy="similarity",
            index_name="vector",
        )
    )
    response = json.loads(rendered)

    assert response["status"] == "unavailable"
    assert response["error"]["code"] == "embedding_unavailable"
    assert "api key" not in rendered
