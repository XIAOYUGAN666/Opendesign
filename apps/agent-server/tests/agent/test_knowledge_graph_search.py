import json
from pathlib import Path

from langchain_core.documents import Document
from langchain_neo4j.vectorstores.neo4j_vector import SearchType

import app.agent.params.subagents.knowledge_graph_researcher as module


def test_document_retriever_uses_the_existing_chunk_hybrid_indexes(monkeypatch) -> None:
    calls: list[dict[str, object]] = []
    module._clear_caches_for_tests()

    class FakeVectorStore:
        def as_retriever(self, **kwargs: object) -> object:
            calls.append({"as_retriever": kwargs})
            return object()

    def fake_from_existing_index(*args: object, **kwargs: object) -> FakeVectorStore:
        calls.append(kwargs)
        return FakeVectorStore()

    embeddings = object()
    graph = object()
    monkeypatch.setattr(module, "_get_embeddings", lambda: embeddings)
    monkeypatch.setattr(module, "_get_graph", lambda: graph)
    monkeypatch.setattr(
        module.Neo4jVector,
        "from_existing_index",
        fake_from_existing_index,
    )
    module._get_document_retriever()

    assert calls[0] == {
        "index_name": "vector",
        "keyword_index_name": "keyword",
        "search_type": SearchType.HYBRID,
        "embedding_dimension": 1536,
        "graph": graph,
        "retrieval_query": module._DOCUMENT_RETRIEVAL_QUERY,
    }
    assert calls[1] == {
        "as_retriever": {
            "search_type": "similarity",
            "search_kwargs": {"k": 5, "effective_search_ratio": 5},
        }
    }


def test_document_tool_invokes_the_retriever_once(monkeypatch) -> None:
    queries: list[str] = []

    class FakeRetriever:
        def invoke(self, query: str) -> list[Document]:
            queries.append(query)
            return [
                Document(
                    page_content="EC5 requires a stability check.",
                    metadata={"source": "ec5.pdf", "chunk_id": "clause-1"},
                )
            ]

    monkeypatch.setattr(module, "_get_document_retriever", lambda: FakeRetriever())

    rendered = module.search_document_evidence.invoke(
        {"query": "What does EC5 require?"}
    )
    result = json.loads(rendered)

    assert queries == ["What does EC5 require?"]
    assert result["status"] == "success"
    assert result["tool"] == "search_document_evidence"
    assert result["evidence"][0]["source"] == "ec5.pdf"
    assert result["evidence"][0]["chunk_ids"] == ["clause-1"]


def test_document_tool_maps_invalid_existing_index_to_unavailable(monkeypatch) -> None:
    def broken_retriever() -> object:
        raise ValueError("index was not found")

    monkeypatch.setattr(module, "_get_document_retriever", broken_retriever)

    rendered = module.search_document_evidence.invoke({"query": "EC5"})
    result = json.loads(rendered)

    assert result["status"] == "unavailable"
    assert result["error_code"] == "retriever_unavailable"
    assert "index was not found" not in rendered


def test_graph_retriever_uses_fixed_bounded_graph_expansion(monkeypatch) -> None:
    calls: list[dict[str, object]] = []
    module._clear_caches_for_tests()
    embeddings = object()
    graph = object()

    class FakeVectorStore:
        def as_retriever(self, **kwargs: object) -> object:
            calls.append({"as_retriever": kwargs})
            return object()

    def fake_from_existing_index(*args: object, **kwargs: object) -> FakeVectorStore:
        calls.append(kwargs)
        return FakeVectorStore()

    monkeypatch.setattr(module, "_get_embeddings", lambda: embeddings)
    monkeypatch.setattr(module, "_get_graph", lambda: graph)
    monkeypatch.setattr(
        module.Neo4jVector,
        "from_existing_index",
        fake_from_existing_index,
    )

    module._get_graph_retriever()

    assert calls[0] == {
        "index_name": "vector",
        "keyword_index_name": "keyword",
        "search_type": SearchType.HYBRID,
        "embedding_dimension": 1536,
        "graph": graph,
        "retrieval_query": module._GRAPH_RETRIEVAL_QUERY,
    }
    assert "HAS_ENTITY" in module._GRAPH_RETRIEVAL_QUERY
    assert "[*1..2]" in module._GRAPH_RETRIEVAL_QUERY
    assert "status = 'Completed'" in module._GRAPH_RETRIEVAL_QUERY
    assert calls[1]["as_retriever"] == {
        "search_type": "similarity",
        "search_kwargs": {"k": 5, "effective_search_ratio": 5},
    }


def test_graph_tool_returns_bounded_entity_evidence(monkeypatch) -> None:
    queries: list[str] = []

    class FakeRetriever:
        def invoke(self, query: str) -> list[Document]:
            queries.append(query)
            return [
                Document(
                    page_content=(
                        "The stability clause is connected to EC5.\n\n"
                        "Entities:\nEC5: Eurocode 5\n\n"
                        "Relationships:\nEC5 -[PART_OF]-> TimberDesign"
                    ),
                    metadata={
                        "source": "ec5.pdf",
                        "chunk_id": "clause-1",
                        "entity_ids": ["EC5", "TimberDesign"],
                    },
                )
            ]

    monkeypatch.setattr(module, "_get_graph_retriever", lambda: FakeRetriever())

    rendered = module.search_graph_evidence.invoke(
        {"query": "How does EC5 relate to timber design?"}
    )
    result = json.loads(rendered)

    assert queries == ["How does EC5 relate to timber design?"]
    assert result["status"] == "success"
    assert result["tool"] == "search_graph_evidence"
    assert result["evidence"][0]["entity_ids"] == ["EC5", "TimberDesign"]
    assert "PART_OF" in result["evidence"][0]["excerpt"]


def test_entity_retriever_uses_the_existing_entity_vector_index(monkeypatch) -> None:
    assert hasattr(module, "_get_entity_retriever")
    calls: list[dict[str, object]] = []
    module._clear_caches_for_tests()
    embeddings = object()
    graph = object()

    class FakeVectorStore:
        def as_retriever(self, **kwargs: object) -> object:
            calls.append({"as_retriever": kwargs})
            return object()

    def fake_from_existing_index(*args: object, **kwargs: object) -> FakeVectorStore:
        calls.append(kwargs)
        return FakeVectorStore()

    monkeypatch.setattr(module, "_get_embeddings", lambda: embeddings)
    monkeypatch.setattr(module, "_get_graph", lambda: graph)
    monkeypatch.setattr(
        module.Neo4jVector,
        "from_existing_index",
        fake_from_existing_index,
    )

    module._get_entity_retriever()

    assert calls[0] == {
        "index_name": "entity_vector",
        "search_type": SearchType.VECTOR,
        "embedding_dimension": 1536,
        "graph": graph,
        "retrieval_query": module._ENTITY_RETRIEVAL_QUERY,
    }
    assert "WITH node AS entity, score" in module._ENTITY_RETRIEVAL_QUERY
    assert "HAS_ENTITY" in module._ENTITY_RETRIEVAL_QUERY


def test_community_retriever_uses_the_existing_community_hybrid_indexes(monkeypatch) -> None:
    assert hasattr(module, "_get_community_retriever")
    calls: list[dict[str, object]] = []
    module._clear_caches_for_tests()
    embeddings = object()
    graph = object()

    class FakeVectorStore:
        def as_retriever(self, **kwargs: object) -> object:
            calls.append({"as_retriever": kwargs})
            return object()

    def fake_from_existing_index(*args: object, **kwargs: object) -> FakeVectorStore:
        calls.append(kwargs)
        return FakeVectorStore()

    monkeypatch.setattr(module, "_get_embeddings", lambda: embeddings)
    monkeypatch.setattr(module, "_get_graph", lambda: graph)
    monkeypatch.setattr(
        module.Neo4jVector,
        "from_existing_index",
        fake_from_existing_index,
    )

    module._get_community_retriever()

    assert calls[0] == {
        "index_name": "community_vector",
        "keyword_index_name": "community_keyword",
        "search_type": SearchType.HYBRID,
        "embedding_dimension": 1536,
        "graph": graph,
        "retrieval_query": module._COMMUNITY_RETRIEVAL_QUERY,
    }
    assert "WITH node AS community, score" in module._COMMUNITY_RETRIEVAL_QUERY
    assert "IN_COMMUNITY" in module._COMMUNITY_RETRIEVAL_QUERY


def test_entity_and_community_tools_return_no_evidence_when_indexes_are_empty(monkeypatch) -> None:
    class EmptyRetriever:
        def invoke(self, query: str) -> list[Document]:
            return []

    monkeypatch.setattr(module, "_get_entity_retriever", lambda: EmptyRetriever())
    monkeypatch.setattr(module, "_get_community_retriever", lambda: EmptyRetriever())

    entity = json.loads(module.search_entity_neighborhood.invoke({"query": "EC5"}))
    community = json.loads(
        module.search_community_evidence.invoke({"query": "timber themes"})
    )

    assert entity["status"] == "no_evidence"
    assert community["status"] == "no_evidence"


def test_write_vector_apis_are_not_referenced() -> None:
    source = Path(module.__file__).read_text(encoding="utf-8")
    for forbidden in (
        "from_documents(",
        "from_texts(",
        "add_texts(",
        "add_embeddings(",
        "create_new_index(",
        "create_new_keyword_index(",
        "from_existing_graph(",
        "pre_delete_collection",
    ):
        assert forbidden not in source
