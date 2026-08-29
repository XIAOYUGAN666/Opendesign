import importlib


def test_constructor_performs_no_neo4j_or_embedding_initialization(monkeypatch) -> None:
    module = importlib.import_module("app.agent.params.subagents.knowledge_graph")
    retrieval = importlib.import_module(
        "app.agent.params.subagents.knowledge_graph.retrieval"
    )
    calls: list[str] = []
    monkeypatch.setenv("DEEPSEEK_API_KEY", "deepseek-test")
    monkeypatch.setenv("OPENAI_API_KEY", "openai-test")
    monkeypatch.setattr(
        retrieval,
        "Neo4jGraph",
        lambda **kwargs: calls.append("graph"),
        raising=False,
    )
    monkeypatch.setattr(
        retrieval,
        "OpenAIEmbeddings",
        lambda **kwargs: calls.append("embeddings"),
    )

    retrieval._clear_caches_for_tests()
    spec = module.create_knowledge_graph_researcher()

    assert spec["name"] == "knowledge-graph-researcher"
    assert calls == []


def test_document_and_graph_retrievers_are_cached_independently(monkeypatch) -> None:
    module = importlib.import_module(
        "app.agent.params.subagents.knowledge_graph.retrieval"
    )
    calls: list[str] = []
    monkeypatch.setenv("OPENAI_API_KEY", "openai-test")
    monkeypatch.setenv("NEO4J_URI", "bolt://neo4j.test")
    monkeypatch.setenv("NEO4J_USERNAME", "neo4j")
    monkeypatch.setenv("NEO4J_PASSWORD", "password")
    monkeypatch.setenv("NEO4J_DATABASE", "neo4j")

    class FakeVectorStore:
        def as_retriever(self, **kwargs: object) -> object:
            calls.append("retriever")
            return object()

    def fake_vector_store(*args: object, **kwargs: object) -> FakeVectorStore:
        calls.append("vector-store")
        return FakeVectorStore()

    monkeypatch.setattr(
        module,
        "Neo4jGraph",
        lambda **kwargs: calls.append("graph") or object(),
        raising=False,
    )
    monkeypatch.setattr(
        module,
        "OpenAIEmbeddings",
        lambda **kwargs: calls.append("embeddings") or object(),
    )
    monkeypatch.setattr(
        module.Neo4jVector,
        "from_existing_index",
        fake_vector_store,
    )

    module._clear_caches_for_tests()
    document_retriever = module._get_document_retriever()
    assert module._get_document_retriever() is document_retriever

    graph_retriever = module._get_graph_retriever()
    assert module._get_graph_retriever() is graph_retriever

    assert document_retriever is not graph_retriever
    assert calls.count("graph") == 1
    assert calls.count("embeddings") == 1
    assert calls.count("vector-store") == 2
    assert calls.count("retriever") == 2
