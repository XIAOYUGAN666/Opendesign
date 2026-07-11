import pytest

import app.agent.params.subagents.knowledge_graph_researcher as module


@pytest.mark.asyncio
async def test_graph_is_lazy_and_inspection_is_cached(monkeypatch) -> None:
    monkeypatch.setenv("NEO4J_URI", "bolt://localhost:7687")
    monkeypatch.setenv("NEO4J_USERNAME", "reader")
    monkeypatch.setenv("NEO4J_PASSWORD", "secret")
    monkeypatch.setenv("NEO4J_DATABASE", "neo4j")
    created: list[dict[str, object]] = []

    class FakeGraph:
        structured_schema = {
            "node_props": {"Clause": [{"property": "text", "type": "STRING"}]},
            "rel_props": {},
            "relationships": [],
            "metadata": {},
        }

        def __init__(self, **kwargs: object) -> None:
            created.append(kwargs)

        def refresh_schema(self) -> None:
            return None

        def query(self, query: str, params: dict[str, object]) -> list[dict[str, object]]:
            assert query.startswith("SHOW INDEXES")
            assert params == {}
            return [
                {
                    "name": "clause_vector",
                    "type": "VECTOR",
                    "entityType": "NODE",
                    "labelsOrTypes": ["Clause"],
                    "properties": ["embedding"],
                    "state": "ONLINE",
                    "options": {
                        "indexConfig": {
                            "vector.dimensions": 1536,
                            "vector.similarity_function": "cosine",
                        }
                    },
                }
            ]

        def close(self) -> None:
            return None

    monkeypatch.setattr(module, "Neo4jGraph", FakeGraph)

    class FakeEmbeddings:
        async def aembed_query(self, text: str) -> list[float]:
            assert text == "dimension probe"
            return [0.0] * 1536

    class FakeRecord:
        def data(self) -> dict[str, object]:
            return {
                "name": "clause_vector",
                "type": "VECTOR",
                "entityType": "NODE",
                "labelsOrTypes": ["Clause"],
                "properties": ["embedding"],
                "state": "ONLINE",
                "options": {
                    "indexConfig": {
                        "vector.dimensions": 1536,
                        "vector.similarity_function": "cosine",
                    }
                },
            }

    class FakeSession:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback):
            return False

        def run(self, query, params):
            assert params["__kg_limit"] == 50
            return [FakeRecord()]

    class FakeDriver:
        def session(self, **kwargs):
            assert kwargs["default_access_mode"] == module.READ_ACCESS
            return FakeSession()

        def close(self) -> None:
            return None

    monkeypatch.setattr(
        module.GraphDatabase,
        "driver",
        lambda uri, auth: FakeDriver(),
    )

    runtime = module._KnowledgeGraphRuntime(
        model=object(),
        embeddings=FakeEmbeddings(),
    )

    assert created == []
    first = await runtime.inspect(refresh=False)
    second = await runtime.inspect(refresh=False)

    assert len(created) == 1
    assert "clause_vector" in first
    assert second == first
    assert created[0] == {
        "url": "bolt://localhost:7687",
        "username": "reader",
        "password": "secret",
        "database": "neo4j",
        "timeout": 30.0,
        "sanitize": True,
        "refresh_schema": False,
        "enhanced_schema": False,
    }
