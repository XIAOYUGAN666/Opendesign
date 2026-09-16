import base64
from uuid import UUID

import httpx
import pytest

from app.agent.params.subagents.knowledge_researcher.client import (
    KnowledgeSearchClient,
    KnowledgeSearchClientError,
)
from app.agent.params.subagents.knowledge_researcher.schemas import (
    KnowledgeSearchResponse,
    SafeCorrelation,
)
from app.agent.params.subagents.knowledge_researcher.scope import AllActiveGlobalScope, SelectedScope


def _response() -> dict[str, object]:
    return {
        "status": "no_evidence",
        "snapshotId": "a" * 64,
        "resolvedKnowledgeBaseIds": [],
        "evidence": [],
        "visualParts": [],
        "limitations": [],
        "diagnostics": {"candidateCount": 0, "returnedCount": 0, "snapshotAttemptCount": 1},
    }


@pytest.mark.asyncio
async def test_client_posts_exact_authenticated_loopback_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("API_SERVER_URL", "http://127.0.0.1:8124")
    monkeypatch.setenv("API_SERVER_AGENT_TOKEN", "test-secret")
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=_response())

    client = KnowledgeSearchClient(transport=httpx.MockTransport(handler))
    result = await client.search(
        query="  检索问题  ",
        scope=AllActiveGlobalScope(),
        expected_snapshot_id=None,
        correlation=SafeCorrelation(thread_id=UUID(int=1)),
    )
    assert isinstance(result, KnowledgeSearchResponse)
    assert str(seen[0].url) == "http://127.0.0.1:8124/api/internal/v1/knowledge/search"
    assert seen[0].method == "POST"
    assert seen[0].headers["authorization"] == "Bearer test-secret"
    assert seen[0].headers["content-type"] == "application/json"
    assert seen[0].read().decode() == (
        '{"query":"检索问题","scope":{"kind":"all_active_global"},'
        '"expectedSnapshotId":null,"correlation":{"threadId":"00000000-0000-0000-0000-000000000001",'
        '"runId":null,"taskToolCallId":null}}'
    )


@pytest.mark.asyncio
async def test_client_accepts_bounded_cross_page_source_range(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("API_SERVER_URL", "http://127.0.0.1:8124")
    monkeypatch.setenv("API_SERVER_AGENT_TOKEN", "test-secret")
    response = _response() | {
        "status": "success",
        "resolvedKnowledgeBaseIds": [str(UUID(int=1))],
        "evidence": [
            {
                "evidenceKey": "key1",
                "knowledgeBaseId": str(UUID(int=1)),
                "knowledgeBaseName": "KB",
                "documentId": str(UUID(int=2)),
                "documentName": "Handbook",
                "versionId": str(UUID(int=3)),
                "pointId": str(UUID(int=4)),
                "pointKind": "text_chunk",
                "pageIndex": 8,
                "pageRange": [8, 9],
                "excerpt": "The table continues.",
                "mimeType": None,
                "hasVisual": False,
                "retrievalBranches": ["text_dense"],
            }
        ],
        "diagnostics": {"candidateCount": 1, "returnedCount": 1, "snapshotAttemptCount": 1},
    }
    client = KnowledgeSearchClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json=response))
    )

    result = await client.search(
        query="table",
        scope=SelectedScope(knowledge_base_ids=(UUID(int=1),)),
        expected_snapshot_id=None,
        correlation=SafeCorrelation(),
    )

    assert result.evidence[0].page_index == 8
    assert result.evidence[0].page_range == (8, 9)


@pytest.mark.asyncio
async def test_client_rejects_unsafe_response_without_echo(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("API_SERVER_URL", "http://127.0.0.1:8124")
    monkeypatch.setenv("API_SERVER_AGENT_TOKEN", "test-secret")
    bad = _response() | {"secret": "never-echo"}
    client = KnowledgeSearchClient(transport=httpx.MockTransport(lambda _: httpx.Response(200, json=bad)))
    with pytest.raises(KnowledgeSearchClientError) as raised:
        await client.search(query="test", scope=AllActiveGlobalScope(), expected_snapshot_id=None, correlation=SafeCorrelation())
    assert raised.value.code == "internal_failure"
    assert "never-echo" not in repr(raised.value)


@pytest.mark.asyncio
async def test_client_maps_safe_api_code_and_disallows_proxy_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("API_SERVER_URL", "https://example.com")
    monkeypatch.setenv("API_SERVER_AGENT_TOKEN", "test-secret")
    client = KnowledgeSearchClient(transport=httpx.MockTransport(lambda _: httpx.Response(503)))
    with pytest.raises(KnowledgeSearchClientError) as raised:
        await client.search(query="test", scope=AllActiveGlobalScope(), expected_snapshot_id=None, correlation=SafeCorrelation())
    assert raised.value.code == "internal_failure"


@pytest.mark.asyncio
async def test_client_maps_allowlisted_api_error_without_leaking_payload(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("API_SERVER_URL", "http://127.0.0.1:8124")
    monkeypatch.setenv("API_SERVER_AGENT_TOKEN", "test-secret")
    error = {
        "error": {
            "category": "KNOWLEDGE_SEARCH_FAILED",
            "retryable": True,
            "correlationId": "00000000-0000-0000-0000-000000000001",
            "details": {"code": "qdrant_unavailable", "secret": "never-echo"},
        }
    }
    client = KnowledgeSearchClient(transport=httpx.MockTransport(lambda _: httpx.Response(503, json=error)))
    with pytest.raises(KnowledgeSearchClientError) as raised:
        await client.search(query="test", scope=AllActiveGlobalScope(), expected_snapshot_id=None, correlation=SafeCorrelation())
    assert raised.value.code == "qdrant_unavailable"
    assert "never-echo" not in repr(raised.value)


@pytest.mark.asyncio
async def test_client_rejects_out_of_scope_evidence_and_unbounded_visual(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("API_SERVER_URL", "http://127.0.0.1:8124")
    monkeypatch.setenv("API_SERVER_AGENT_TOKEN", "test-secret")
    bad = _response() | {
        "status": "success",
        "evidence": [
            {
                "evidenceKey": "key1",
                "knowledgeBaseId": str(UUID(int=1)),
                "knowledgeBaseName": "KB",
                "documentId": str(UUID(int=2)),
                "documentName": "Doc",
                "versionId": str(UUID(int=3)),
                "pointId": str(UUID(int=4)),
                "pointKind": "text",
                "pageIndex": 0,
                "excerpt": "safe",
                "mimeType": None,
                "hasVisual": False,
                "retrievalBranches": ["text_dense"],
            }
        ],
        "diagnostics": {"candidateCount": 1, "returnedCount": 1, "snapshotAttemptCount": 1},
    }
    client = KnowledgeSearchClient(transport=httpx.MockTransport(lambda _: httpx.Response(200, json=bad)))
    with pytest.raises(KnowledgeSearchClientError) as raised:
        await client.search(query="test", scope=AllActiveGlobalScope(), expected_snapshot_id=None, correlation=SafeCorrelation())
    assert raised.value.code == "internal_failure"


@pytest.mark.asyncio
async def test_client_rejects_pinned_snapshot_or_selected_scope_mismatch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("API_SERVER_URL", "http://127.0.0.1:8124")
    monkeypatch.setenv("API_SERVER_AGENT_TOKEN", "test-secret")
    client = KnowledgeSearchClient(transport=httpx.MockTransport(lambda _: httpx.Response(200, json=_response())))
    for scope, pinned in (
        (AllActiveGlobalScope(), "b" * 64),
        (SelectedScope(knowledge_base_ids=(UUID(int=1),)), None),
    ):
        with pytest.raises(KnowledgeSearchClientError) as raised:
            await client.search(query="test", scope=scope, expected_snapshot_id=pinned, correlation=SafeCorrelation())
        assert raised.value.code == "internal_failure"


def test_visual_boundary_rejects_mime_spoof_and_oversize() -> None:
    from pydantic import ValidationError

    from app.agent.params.subagents.knowledge_researcher.schemas import VisualPart

    with pytest.raises(ValidationError):
        VisualPart(
            evidence_key="key1", mime_type="image/png",
            data_base64=base64.b64encode(b"not a png").decode(),
        )
    with pytest.raises(ValidationError):
        VisualPart(
            evidence_key="key1", mime_type="image/png",
            data_base64=base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"x" * 2_000_001).decode(),
        )
