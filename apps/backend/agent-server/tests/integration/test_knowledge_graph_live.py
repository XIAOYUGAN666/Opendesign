import json
import os
from collections.abc import Iterator

import pytest
from deepagents.middleware.subagents import create_sub_agent
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_neo4j import Neo4jGraph

from app.agent.params.subagents.knowledge_graph import (
    ResearchResult,
    create_knowledge_graph_researcher,
    retrieval,
    tools,
)


pytestmark = pytest.mark.live_knowledge_graph

_REQUIRED = (
    "NEO4J_URI",
    "NEO4J_USERNAME",
    "NEO4J_PASSWORD",
    "NEO4J_DATABASE",
    "DEEPSEEK_API_KEY",
    "OPENAI_API_KEY",
)

_COMPLETED_DOCUMENT_NAMES = {
    "GB 50005-2017 木结构设计标准",
    "GB 50009-2012 建筑结构荷载规范",
    "GB 55001-2021 工程结构通用规范",
    "GB 55002-2021 建筑与市政工程抗震通用规范",
    "GBT 50708-2012 胶合木结构技术规范",
}


@pytest.fixture
def live_graph() -> Iterator[Neo4jGraph]:
    missing = [key for key in _REQUIRED if not os.environ.get(key)]
    if missing:
        pytest.skip(f"live knowledge graph environment missing {', '.join(missing)}")
    retrieval._clear_caches_for_tests()
    graph = retrieval._get_graph()
    try:
        yield graph
    finally:
        retrieval._clear_caches_for_tests()


def _snapshot(graph: Neo4jGraph) -> dict[str, object]:
    return {
        "nodes": graph.query("MATCH (node) RETURN count(node) AS count")[0]["count"],
        "relationships": graph.query(
            "MATCH ()-[relationship]->() RETURN count(relationship) AS count"
        )[0]["count"],
        "chunk_embeddings": graph.query(
            "MATCH (chunk:Chunk) WHERE chunk.embedding IS NOT NULL "
            "RETURN count(chunk) AS count"
        )[0]["count"],
        "entity_embeddings": graph.query(
            "MATCH (entity:__Entity__) WHERE entity.embedding IS NOT NULL "
            "RETURN count(entity) AS count"
        )[0]["count"],
        "communities": graph.query(
            "MATCH (community:__Community__) RETURN count(community) AS count"
        )[0]["count"],
        "indexes": graph.query(
            "SHOW INDEXES YIELD name, type, state "
            "WHERE name IN ['vector', 'keyword', 'entity_vector', "
            "'community_vector', 'community_keyword'] "
            "RETURN name, type, state ORDER BY name"
        ),
    }


def _payload(rendered: str, expected_tool: str) -> dict[str, object]:
    payload = json.loads(rendered)
    assert payload["tool"] == expected_tool
    assert len(rendered) <= 12000
    return payload


def test_live_vector_and_graph_retrieval_are_read_only_and_handle_empty_specialized_data(
    live_graph: Neo4jGraph,
) -> None:
    before = _snapshot(live_graph)
    assert before["chunk_embeddings"] == 2515
    assert before["entity_embeddings"] == 0
    assert before["communities"] == 0
    assert {
        (index["name"], index["state"])
        for index in before["indexes"]
    } == {
        ("community_keyword", "ONLINE"),
        ("community_vector", "ONLINE"),
        ("entity_vector", "ONLINE"),
        ("keyword", "ONLINE"),
        ("vector", "ONLINE"),
    }

    document = _payload(
        tools.search_document_evidence.invoke({"query": "永久作用 分项系数"}),
        "search_document_evidence",
    )
    assert document["status"] == "success"
    assert document["evidence"]
    assert document["evidence"][0]["source"]
    assert document["evidence"][0]["chunk_ids"]

    graph = _payload(
        tools.search_graph_evidence.invoke({"query": "可变作用 的关系"}),
        "search_graph_evidence",
    )
    assert graph["status"] == "success"
    assert graph["evidence"]
    assert graph["evidence"][0]["entity_ids"]

    entity = _payload(
        tools.search_entity_neighborhood.invoke({"query": "可变作用"}),
        "search_entity_neighborhood",
    )
    community = _payload(
        tools.search_community_evidence.invoke({"query": "工程结构主题"}),
        "search_community_evidence",
    )
    assert entity["status"] == "no_evidence"
    assert community["status"] == "no_evidence"
    assert _snapshot(live_graph) == before


def test_live_cypher_question_answering_uses_the_current_graph_schema(
    live_graph: Neo4jGraph,
) -> None:
    before = _snapshot(live_graph)
    cypher = _payload(
        tools.query_knowledge_graph.invoke(
            {"query": "How many completed documents are available?"}
        ),
        "query_knowledge_graph",
    )
    if cypher["status"] == "unavailable":
        pytest.xfail("Live Cypher QA requires an available funded DeepSeek account.")

    assert cypher["status"] == "success"
    assert cypher["records"] == [{"completed_documents": 5}]
    assert cypher["cypher"]
    assert _snapshot(live_graph) == before


def test_live_cypher_chain_uses_a_bounded_official_schema(
    live_graph: Neo4jGraph,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class ToolCallingFakeModel(FakeMessagesListChatModel):
        def bind_tools(self, tools: object, *, tool_choice: object = None, **kwargs: object):
            return self

    model = ToolCallingFakeModel(
        responses=[
            AIMessage(
                content=(
                    "MATCH (document:Document) "
                    "WHERE document.status = 'Completed' "
                    "AND coalesce(document.is_complete, false) = true "
                    "RETURN count(document) AS completed_documents"
                )
            )
        ]
    )
    monkeypatch.setattr(retrieval, "_get_model", lambda: model)
    retrieval._get_cypher_chain.cache_clear()

    chain = retrieval._get_cypher_chain()
    result = chain.invoke({"query": "How many completed documents are available?"})

    assert len(chain.graph_schema) < 3_000
    assert result["result"] == [{"completed_documents": 5}]
    assert result["intermediate_steps"][0]["query"].startswith("MATCH (document:Document)")


async def test_live_researcher_returns_completed_document_names_with_tool_strategy(
    live_graph: Neo4jGraph,
) -> None:
    before = _snapshot(live_graph)
    researcher = create_sub_agent(create_knowledge_graph_researcher())

    result = await researcher.ainvoke(
        {
            "messages": [
                HumanMessage(
                    content=(
                        "请查询当前 Neo4j 知识图谱中状态为 Completed 且 is_complete "
                        "为 true 的 5 本规范，列出它们的完整 fileName。"
                    )
                )
            ]
        }
    )

    structured_response = result["structured_response"]
    assert isinstance(structured_response, ResearchResult)
    assert structured_response.status == "success"
    assert "query_knowledge_graph" in structured_response.tools_used
    assert all(name in structured_response.answer for name in _COMPLETED_DOCUMENT_NAMES)

    tool_messages = [
        message
        for message in result["messages"]
        if isinstance(message, ToolMessage)
        and message.name == "query_knowledge_graph"
    ]
    assert len(tool_messages) == 1
    payload = _payload(str(tool_messages[0].content), "query_knowledge_graph")
    assert payload["status"] == "success"
    records = payload["records"]
    assert isinstance(records, list)
    returned_names = {
        value
        for record in records
        if isinstance(record, dict)
        for value in record.values()
        if isinstance(value, str)
    }
    assert returned_names == _COMPLETED_DOCUMENT_NAMES
    assert _snapshot(live_graph) == before
