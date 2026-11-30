from contextlib import asynccontextmanager
from uuid import UUID

import httpx
import pytest
from starlette.applications import Starlette

from src.agent.subagents.knowledge_researcher.retrieval.engine import (
    DirectRetrieval,
)
from src.agent.subagents.knowledge_researcher.retrieval.models import SearchInput
from src.interfaces.langgraph.routes import knowledge_search
from tests.agent.test_knowledge_direct_retrieval import (
    Embeddings,
    FakeQdrant,
    library,
    member,
    record,
    snapshot,
)


@pytest.mark.parametrize(
    ("languages", "translation", "query"),
    [
        ((), None, "胶合木"),
        (("English",), "glulam", "glulam"),
        (("English",), "", "胶合木"),
        (("English",), RuntimeError(), "胶合木"),
    ],
)
async def test_direct_diagnostics_uses_the_same_candidates_without_a_task(
    monkeypatch, languages, translation, query
):
    index = library("diagnostics")
    doc = member(index)
    current = snapshot((index,), (doc,))
    point = record(index, doc, "胶合木")
    point.payload["source_locations"] = [
        {"kind": "page", "physicalPage": 13, "printedLabel": "3"}
    ]
    qdrant = FakeQdrant({index.collection: point})
    engine = DirectRetrieval(qdrant, Embeddings())
    snapshots = []
    translations = []

    class Authority:
        async def open_publication_snapshot(self, request):
            snapshots.append(request)
            return current

    @asynccontextmanager
    async def retrieval():
        yield engine

    async def translate(text, targets):
        translations.append((text, targets))
        if isinstance(translation, Exception):
            raise translation
        return translation

    monkeypatch.setenv("AGENT_SERVER_URL", "http://localhost")
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "knowledge-test-ui")
    monkeypatch.setattr(knowledge_search, "KnowledgeSearchClient", Authority)
    monkeypatch.setattr(knowledge_search, "open_direct_retrieval", retrieval)
    monkeypatch.setattr(knowledge_search, "translation_model", lambda: translate)
    app = Starlette(routes=knowledge_search.routes)
    payload = {"query": "胶合木", "cross_languages": languages, "mode": "hybrid"}
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost"
    ) as client:
        denied = await client.post("/knowledge/diagnostics", json=payload)
        assert denied.status_code == 403
        response = await client.post(
            "/knowledge/diagnostics",
            json=payload,
            headers={
                "authorization": "Bearer knowledge-test-ui",
            },
        )
        assert response.status_code == 200, response.text
        assert len(snapshots) == 1
        correlation = snapshots[0].correlation.model_dump(by_alias=True)
        assert correlation["threadId"] == "knowledge-library"
        assert UUID(correlation["runId"]).version == 4
        assert correlation["taskToolCallId"] == "search"
        (expected,) = await engine.search(
            current, SearchInput(queries=(query,)), "hybrid"
        )
        actual = response.json()
        assert actual["result"] == expected.model_dump(mode="json", by_alias=True)
        assert actual["result"]["hits"][0]["source_locations"][0]["physicalPage"] == 13
        assert all(value >= 0 for value in actual["timings_ms"].values())
        assert bool(translations) == bool(languages)


async def test_translation_service_is_required_only_for_configured_languages(
    monkeypatch,
):
    monkeypatch.setenv("AGENT_SERVER_URL", "http://localhost")
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "knowledge-test-ui")
    monkeypatch.delenv("KNOWLEDGE_TRANSLATION_MODEL", raising=False)
    app = Starlette(routes=knowledge_search.routes)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost"
    ) as client:
        response = await client.post(
            "/knowledge/search",
            json={
                "query": "胶合木",
                "cross_languages": ["English"],
            },
            headers={"authorization": "Bearer knowledge-test-ui"},
        )
        assert response.status_code == 503
        assert (
            response.json()["error"]["category"] == "knowledge_translation_unconfigured"
        )
