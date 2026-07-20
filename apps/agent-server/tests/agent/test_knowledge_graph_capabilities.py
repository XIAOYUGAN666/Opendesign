import json

import pytest

import app.agent.params.subagents.knowledge_graph_researcher as module


@pytest.mark.asyncio
async def test_missing_neo4j_settings_returns_safe_unavailable(monkeypatch) -> None:
    for key in (
        "NEO4J_URI",
        "NEO4J_USERNAME",
        "NEO4J_PASSWORD",
        "NEO4J_DATABASE",
    ):
        monkeypatch.delenv(key, raising=False)

    rendered = await module._KnowledgeGraphRuntime(
        model=object(),
        embeddings=object(),
    ).inspect(refresh=False)

    payload = json.loads(rendered)

    assert payload == {
        "status": "unavailable",
        "operation": "inspect",
        "fingerprint": None,
        "data": None,
        "error": {
            "code": "neo4j_configuration_missing",
            "message": "Knowledge graph is not configured.",
            "retryable": False,
        },
        "truncated": False,
        "counts": {"missing": 4},
    }
    assert "NEO4J_PASSWORD" not in rendered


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


def test_index_capability_normalizes_neo4j_null_collections() -> None:
    capability = module._index_capability(
        {
            "name": "lookup_rel_type",
            "type": "LOOKUP",
            "entityType": "RELATIONSHIP",
            "labelsOrTypes": None,
            "properties": None,
            "state": "ONLINE",
            "options": None,
        }
    )

    assert capability.labels_or_types == ()
    assert capability.properties == ()
    assert capability.dimensions is None
    assert capability.similarity_function is None


def test_bounded_collection_response_keeps_whole_items() -> None:
    rendered = module._bounded_collection_response(
        operation="inspect",
        fingerprint="schema-1",
        data={"schema": []},
        collection_key="indexes",
        items=[{"name": "kept"}, {"name": "omitted", "detail": "x" * module._MAX_EVIDENCE_CHARS}],
        counts={"indexes": 2},
    )

    payload = json.loads(rendered)

    assert len(rendered) <= module._MAX_EVIDENCE_CHARS
    assert payload["truncated"] is True
    assert payload["data"]["indexes"] == [{"name": "kept"}]
    assert payload["counts"] == {"indexes": 2, "returned": 1, "omitted": 1}


@pytest.mark.asyncio
async def test_inspect_bounds_large_schema_as_whole_entries(monkeypatch) -> None:
    runtime = module._KnowledgeGraphRuntime(model=object(), embeddings=object())

    async def large_capabilities(*, refresh: bool) -> module._GraphCapabilities:
        assert refresh is False
        return module._GraphCapabilities(
            fingerprint="schema-1",
            schema={"node_props": {"Clause": [{"description": "x" * module._MAX_EVIDENCE_CHARS}]}},
            indexes=(),
        )

    monkeypatch.setattr(runtime, "_get_capabilities", large_capabilities)
    rendered = await runtime.inspect(refresh=False)

    payload = json.loads(rendered)

    assert len(rendered) <= module._MAX_EVIDENCE_CHARS
    assert payload["truncated"] is True
    assert payload["data"]["schema"] == []
    assert payload["counts"]["omitted"] == 1


@pytest.mark.asyncio
async def test_inspect_sanitizes_expected_neo4j_connection_failure(monkeypatch) -> None:
    for key, value in {
        "NEO4J_URI": "bolt://127.0.0.1:7687",
        "NEO4J_USERNAME": "neo4j",
        "NEO4J_PASSWORD": "secret",
        "NEO4J_DATABASE": "neo4j",
    }.items():
        monkeypatch.setenv(key, value)

    class FakeDriverError(Exception):
        pass

    class FailingGraph:
        def __init__(self, **kwargs: object) -> None:
            raise FakeDriverError("password must not appear")

    monkeypatch.setattr(module, "DriverError", FakeDriverError)
    monkeypatch.setattr(module, "Neo4jGraph", FailingGraph)

    rendered = await module._KnowledgeGraphRuntime(
        model=object(), embeddings=object()
    ).inspect(refresh=False)
    payload = json.loads(rendered)

    assert payload["status"] == "unavailable"
    assert payload["error"]["code"] == "neo4j_unavailable"
    assert "password" not in rendered
