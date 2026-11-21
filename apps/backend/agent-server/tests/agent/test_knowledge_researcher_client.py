import hashlib
import json
from uuid import UUID

import httpx
import pytest

from app.agent.params.subagents.knowledge_researcher.client import (
    KnowledgeSearchClient,
    KnowledgeSearchClientError,
)
from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
    BrowseRequest,
    ReadRequest,
    ResearchOpenRequest,
    ResearchValidateRequest,
    SearchRequest,
    VisualReadRequest,
)


@pytest.mark.asyncio
async def test_generated_research_open_read_and_visual_contract() -> None:
    context_id = UUID(int=91)
    correlation = {"threadId": "thread", "runId": "run", "taskToolCallId": "task"}
    location = {"kind": "page", "physicalPage": 1}
    png = b"\x89PNG\r\n\x1a\nsynthetic"
    visual = {
        "canonicalRevisionId": str(UUID(int=92)), "representationId": str(UUID(int=93)),
        "location": location, "mimeType": "image/png",
        "sizeBytes": len(png), "sha256": hashlib.sha256(png).hexdigest(),
    }
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "127.0.0.1"
        assert request.headers["authorization"] == "Bearer test-secret"
        assert json.loads(request.content)["correlation"] == correlation
        calls.append(request.url.path.rsplit("/", 1)[-1])
        match calls[-1]:
            case "research-contexts":
                return httpx.Response(201, json={"id": str(context_id), "expiresAt": "2030-01-01T00:00:00Z"})
            case "read":
                return httpx.Response(200, json={"items": [{"status": "ok", "visuals": [visual]}]})
            case "browse":
                return httpx.Response(200, json={"status": "ok", "coverage": "verified", "exhausted": True})
            case "validate":
                return httpx.Response(200, json={
                    "status": "valid", "contextId": str(context_id), "expiresAt": "2030-01-01T00:00:00Z",
                })
            case "search":
                assert "expectedSnapshotId" not in json.loads(request.content)
                assert "/research-contexts/" in request.url.path
                return httpx.Response(200, json={"status": "no_evidence", "hits": []})
            case "visual":
                return httpx.Response(200, content=png, headers={"content-type": "image/png"})
        pytest.fail("unexpected API operation")

    client = KnowledgeSearchClient(
        environment={"API_SERVER_URL": "http://127.0.0.1:8124", "API_SERVER_AGENT_TOKEN": "test-secret"},
        transport=httpx.MockTransport(handler),
    )
    opened = await client.open(ResearchOpenRequest.model_validate({
        "scope": {"kind": "all_active_global"}, "correlation": correlation,
    }))
    result = await client.read(opened.id, ReadRequest.model_validate({
        "correlation": correlation, "targets": [{
            "kind": "location", "documentId": str(UUID(int=94)), "location": location,
        }],
    }))
    assert result.items[0].status == "ok"
    assert (await client.browse(opened.id, BrowseRequest.model_validate({
        "kind": "documents", "correlation": correlation,
    }))).exhausted
    assert (await client.validate(opened.id, ResearchValidateRequest.model_validate({
        "correlation": correlation, "evidence": [],
    }))).context_id == opened.id
    assert (await client.search_context(opened.id, SearchRequest.model_validate({
        "correlation": correlation, "queries": [{"text": "section"}],
    }))).status == "no_evidence"
    request = VisualReadRequest.model_validate({"correlation": correlation, "visual": visual})
    assert await client.visual(opened.id, request) == png
    forged = VisualReadRequest.model_validate({"correlation": correlation, "visual": {**visual, "sha256": "0" * 64}})
    with pytest.raises(KnowledgeSearchClientError, match="invalid_visual_asset"):
        await client.visual(opened.id, forged)
    assert calls == ["research-contexts", "read", "browse", "validate", "search", "visual", "visual"]

def _open_request():
    return ResearchOpenRequest.model_validate({
        "scope": {"kind": "all_active_global"},
        "correlation": {"threadId": "thread", "runId": "run", "taskToolCallId": "task"},
    })


async def test_publication_snapshot_uses_internal_data_endpoint() -> None:
    snapshot_id = UUID(int=95)

    def respond(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/internal/v1/knowledge/publication-snapshots"
        assert request.headers["authorization"] == "Bearer synthetic"
        assert json.loads(request.content)["scope"] == {"kind": "all_active_global"}
        return httpx.Response(201, json={
            "id": str(snapshot_id),
            "expiresAt": "2030-01-01T00:00:00Z",
            "catalogRevision": 0,
            "knowledgeBaseIds": [],
            "members": [],
            "index": None,
        })

    client = KnowledgeSearchClient(
        environment={
            "API_SERVER_URL": "http://127.0.0.1:8124",
            "API_SERVER_AGENT_TOKEN": "synthetic",
        },
        transport=httpx.MockTransport(respond),
    )
    snapshot = await client.open_publication_snapshot(_open_request())
    assert snapshot.id == snapshot_id
    assert snapshot.index is None
    assert not snapshot.members


@pytest.mark.asyncio
async def test_client_rejects_non_loopback_without_sending():
    def unexpected(_):
        pytest.fail("remote URL must be rejected before HTTP")

    client = KnowledgeSearchClient(
        environment={"API_SERVER_URL": "https://example.com", "API_SERVER_AGENT_TOKEN": "test"},
        transport=httpx.MockTransport(unexpected),
    )
    with pytest.raises(KnowledgeSearchClientError, match="internal_failure"):
        await client.open(_open_request())


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "payload", "code"),
    [
        (404, {"error": {"category": "KNOWLEDGE_SEARCH_FAILED",
                         "details": {"code": "research_context_unavailable"}}},
         "research_context_unavailable"),
        (503, {"error": {"category": "KNOWLEDGE_SEARCH_FAILED",
                         "details": {"code": "unexpected provider payload"}}},
         "internal_failure"),
        (201, {"id": str(UUID(int=1)), "expiresAt": "2030-01-01T00:00:00Z",
               "secret": "private error source"}, "internal_failure"),
    ],
)
async def test_client_enforces_generated_contract_and_safe_error_codes(status, payload, code):
    client = KnowledgeSearchClient(
        environment={"API_SERVER_URL": "http://127.0.0.1:8124", "API_SERVER_AGENT_TOKEN": "test"},
        transport=httpx.MockTransport(lambda _: httpx.Response(status, json=payload)),
    )
    with pytest.raises(KnowledgeSearchClientError) as error:
        await client.open(_open_request())
    assert error.value.code == code
    assert "private error source" not in str(error.value)
