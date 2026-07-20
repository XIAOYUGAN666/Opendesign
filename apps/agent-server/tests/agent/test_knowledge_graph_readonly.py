import pytest

import app.agent.params.subagents.knowledge_graph_researcher as module


@pytest.mark.parametrize(
    "query",
    [
        "CREATE (n)",
        "MATCH (n) SET n.x = 1 RETURN n LIMIT 1",
        "MATCH (n) DETACH DELETE n",
        "DROP INDEX clause_vector",
        "LOAD CSV FROM 'file:///x.csv' AS row RETURN row LIMIT 1",
        "MATCH (n) RETURN n LIMIT 1; MATCH (m) RETURN m LIMIT 1",
        "CALL apoc.help('x') YIELD name RETURN name LIMIT 1",
        "MATCH p=(a)-[*1..]->(b) RETURN p LIMIT 1",
        "MATCH p=(a)-[*1..7]->(b) RETURN p LIMIT 1",
        "MATCH p=((a)-[:REL]->(b)){1,} RETURN p LIMIT 1",
        "MATCH p=((a)-[:REL]->(b)){1,7} RETURN p LIMIT 1",
    ],
)
def test_readonly_validator_rejects_unsafe_queries(query: str) -> None:
    with pytest.raises(ValueError):
        module._validate_cypher(query)


@pytest.mark.parametrize(
    "query",
    [
        "MATCH (n) WHERE n.name = $name RETURN n.name LIMIT 8",
        "OPTIONAL MATCH (a)-[:REL*1..6]->(b) RETURN a, b LIMIT 8",
        "MATCH (n) RETURN count(n) AS total LIMIT 1",
        "CALL { MATCH (n) RETURN n LIMIT 8 } RETURN n LIMIT 8",
        "MATCH (n) WHERE EXISTS { MATCH (n)-[:REL]->() } RETURN n LIMIT 8",
        "MATCH p=((a)-[:REL]->(b)){1,6} RETURN p LIMIT 8",
        "SEARCH (n:Clause) IN TRANSACTIONS RETURN n LIMIT 8",
    ],
)
def test_readonly_validator_allows_bounded_read_queries(query: str) -> None:
    assert module._validate_cypher(query) == query


def test_keywords_inside_literals_and_comments_are_not_treated_as_clauses() -> None:
    query = "MATCH (n) WHERE n.text = 'CREATE SET DELETE' RETURN n LIMIT 1"
    assert module._validate_cypher(query) == query


def test_protected_graph_uses_read_session_and_bound_limit(monkeypatch) -> None:
    observed: dict[str, object] = {}

    class FakeResult:
        def __iter__(self):
            return iter([type("Record", (), {"data": lambda self: {"name": "EC5"}})()])

    class FakeSession:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback):
            return False

        def run(self, query, params):
            observed["query"] = query
            observed["params"] = params
            return FakeResult()

    class FakeDriver:
        def session(self, **kwargs):
            observed["session"] = kwargs
            return FakeSession()

    graph = type(
        "Graph",
        (),
        {
            "schema": "schema",
            "structured_schema": {},
            "refresh_schema": lambda self: None,
        },
    )()
    protected = module._ProtectedNeo4jGraph(
        graph=graph,
        driver=FakeDriver(),
        database="neo4j",
    )

    result = protected.query(
        "MATCH (n) WHERE n.name = $name RETURN n.name AS name LIMIT 8",
        {"name": "EC5"},
    )

    assert result == [{"name": "EC5"}]
    assert observed["session"]["default_access_mode"] == module.READ_ACCESS
    assert observed["params"] == {"name": "EC5", "__kg_limit": 50}
    assert "LIMIT $__kg_limit" in str(observed["query"])
    assert "CALL () {" in str(observed["query"])
    assert "CALL {\n" not in str(observed["query"])


def test_driver_proxy_forces_read_routing_for_vector_queries() -> None:
    observed: dict[str, object] = {}

    class RawDriver:
        def execute_query(self, query, **kwargs):
            observed.update(kwargs)
            return [], None, None

    proxy = module._ReadOnlyDriver(RawDriver())
    proxy.execute_query("MATCH (n) RETURN n LIMIT 1", database_="neo4j")
    assert observed["routing_"] == module.RoutingControl.READ


def test_driver_proxy_accepts_official_query_keyword_for_vector_store() -> None:
    observed: dict[str, object] = {}

    class RawDriver:
        def execute_query(self, query_, **kwargs):
            observed["query_"] = query_
            observed.update(kwargs)
            return [], None, None

    proxy = module._ReadOnlyDriver(RawDriver())
    proxy.execute_query(
        query_="SHOW INDEXES RETURN name",
        parameters_={"index_name": "vector"},
        database_="neo4j",
    )

    assert observed["query_"] == "SHOW INDEXES RETURN name"
    assert observed["parameters_"] == {"index_name": "vector"}
    assert observed["routing_"] == module.RoutingControl.READ
