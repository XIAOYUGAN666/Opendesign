import json
import os
from collections.abc import AsyncIterator, Mapping

import pytest
import pytest_asyncio
from langchain_deepseek import ChatDeepSeek
from langchain_openai import OpenAIEmbeddings

import app.agent.params.subagents.knowledge_graph_researcher as module


pytestmark = pytest.mark.live_knowledge_graph

_REQUIRED = (
    "NEO4J_URI",
    "NEO4J_USERNAME",
    "NEO4J_PASSWORD",
    "NEO4J_DATABASE",
    "DEEPSEEK_API_KEY",
    "OPENAI_API_KEY",
)


@pytest_asyncio.fixture
async def runtime() -> AsyncIterator[module._KnowledgeGraphRuntime]:
    missing = [key for key in _REQUIRED if not os.environ.get(key)]
    if missing:
        pytest.skip(f"live knowledge graph environment missing {', '.join(missing)}")
    value = module._KnowledgeGraphRuntime(
        model=ChatDeepSeek(
            model="deepseek-v4-flash",
            api_key=os.environ["DEEPSEEK_API_KEY"],
            temperature=0,
            timeout=60.0,
            max_retries=2,
            max_tokens=4096,
            extra_body={"thinking": {"type": "disabled"}},
        ),
        embeddings=OpenAIEmbeddings(
            model="text-embedding-3-small",
            api_key=os.environ["OPENAI_API_KEY"],
        ),
    )
    try:
        yield value
    finally:
        await value.close()


def _payload(rendered: str, operation: str) -> dict[str, object]:
    payload = json.loads(rendered)
    assert payload["status"] == "ok", payload
    assert payload["operation"] == operation
    assert len(rendered) <= module._MAX_EVIDENCE_CHARS
    return payload


def _documents(payload: Mapping[str, object]) -> list[object]:
    data = payload["data"]
    assert isinstance(data, Mapping)
    documents = data.get("documents")
    assert isinstance(documents, list)
    return documents


def _online_indexes(payload: Mapping[str, object]) -> list[dict[str, object]]:
    data = payload["data"]
    assert isinstance(data, Mapping)
    indexes = data.get("indexes")
    assert isinstance(indexes, list)
    return [dict(index) for index in indexes if isinstance(index, Mapping)]


async def _graph_snapshot(
    runtime: module._KnowledgeGraphRuntime,
) -> tuple[int, int, str]:
    capabilities = await runtime._get_capabilities(refresh=True)
    await runtime._ensure_graph()
    assert runtime._protected_graph is not None
    nodes = runtime._protected_graph.query(
        "MATCH (n) RETURN count(n) AS count",
        {},
    )[0]["count"]
    relationships = runtime._protected_graph.query(
        "MATCH ()-[r]->() RETURN count(r) AS count",
        {},
    )[0]["count"]
    return int(nodes), int(relationships), capabilities.fingerprint


@pytest.mark.asyncio
async def test_live_knowledge_graph_is_read_only_and_uses_external_models(
    runtime: module._KnowledgeGraphRuntime,
) -> None:
    inspection = _payload(await runtime.inspect(refresh=True), "inspect")
    indexes = _online_indexes(inspection)
    fulltext_indexes = [
        index
        for index in indexes
        if index["type"] == "FULLTEXT" and index["state"] == "ONLINE"
    ]
    vector_indexes = [
        index
        for index in indexes
        if index["type"] == "VECTOR"
        and index["state"] == "ONLINE"
        and index["dimensions"] == 1536
    ]
    hybrid_pairs = [
        (candidate, keyword)
        for candidate in indexes
        if candidate["type"] == "VECTOR"
        and candidate["state"] == "ONLINE"
        and candidate["dimensions"] == 1536
        for keyword in indexes
        if keyword["type"] == "FULLTEXT"
        and keyword["state"] == "ONLINE"
        and candidate["entity_type"] == keyword["entity_type"]
        and candidate["labels_or_types"] == keyword["labels_or_types"]
    ]
    assert fulltext_indexes
    assert vector_indexes
    assert hybrid_pairs
    snapshot_before = await _graph_snapshot(runtime)

    fulltext_response = None
    for fulltext in fulltext_indexes:
        candidate = _payload(
            await runtime.search(
                module._SearchInput(
                    question="engineering",
                    strategy="fulltext",
                    index_name=str(fulltext["name"]),
                )
            ),
            "search",
        )
        if _documents(candidate):
            fulltext_response = candidate
            break

    vector_response = None
    for vector in vector_indexes:
        candidate = _payload(
            await runtime.search(
                module._SearchInput(
                    question="engineering",
                    strategy="similarity",
                    index_name=str(vector["name"]),
                )
            ),
            "search",
        )
        if _documents(candidate):
            vector_response = candidate
            break

    hybrid_response = None
    hybrid_vector = None
    for candidate_vector, candidate_keyword in hybrid_pairs:
        candidate = _payload(
            await runtime.search(
                module._SearchInput(
                    question="engineering",
                    strategy="hybrid",
                    index_name=str(candidate_vector["name"]),
                    keyword_index_name=str(candidate_keyword["name"]),
                )
            ),
            "search",
        )
        if _documents(candidate):
            hybrid_response = candidate
            hybrid_vector = candidate_vector
            break

    assert fulltext_response is not None
    assert vector_response is not None
    assert hybrid_response is not None
    assert hybrid_vector is not None

    label = next(
        label
        for label in hybrid_vector["labels_or_types"]
        if isinstance(label, str) and label
    )
    query_response = _payload(
        await runtime.query(
            question=(
                "Use the available graph schema and return the count of nodes with "
                f"the {label} label. Use one read-only Cypher query."
            )
        ),
        "query",
    )
    query_data = query_response["data"]
    assert isinstance(query_data, Mapping)
    assert isinstance(query_data.get("cypher"), str)

    assert _documents(fulltext_response)
    assert _documents(vector_response)
    assert _documents(hybrid_response)
    assert _documents(query_response)
    assert await _graph_snapshot(runtime) == snapshot_before
