from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.app_factory import create_app
from src.interfaces.api.dependencies import get_knowledge_reader, get_knowledge_research
from src.modules.knowledge.exceptions import KnowledgeSearchFailure
from tests.unit.infrastructure.test_settings import make_settings


@pytest.mark.asyncio
async def test_internal_evidence_read_accepts_only_agent_principal_and_is_hidden(tmp_path) -> None:
    app = create_app(make_settings(api_server_data_dir=str(tmp_path)))

    async def reject_startup() -> None:
        raise AssertionError("route authorization test must not start application services")

    app.state.database_health_check = reject_startup

    class UnavailableResearch:
        async def load(self, *args, **kwargs):
            raise KnowledgeSearchFailure("retrieval_unavailable")

    app.dependency_overrides[get_knowledge_research] = UnavailableResearch
    app.dependency_overrides[get_knowledge_reader] = object
    body = {
        "targets": [
            {
                "kind": "location",
                "documentId": str(UUID(int=2)),
                "location": {"kind": "page", "physicalPage": 1},
            }
        ],
        "correlation": {"threadId": "thread", "runId": "run", "taskToolCallId": "task"},
    }
    path = f"/api/internal/v1/knowledge/research-contexts/{UUID(int=1)}/read"
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        paths = (await client.get("/openapi.json")).json()["paths"]
        assert "/api/internal/v1/knowledge/research-contexts/{context_id}/read" not in paths
        assert (
            await client.post(path.removesuffix("/read") + "/search", json=body)
        ).status_code == 404
        assert (
            await client.post("/api/internal/v1/knowledge/search", json=body)
        ).status_code == 404
        for token, status in (
            (None, 401),
            ("public-token-for-unit-tests", 403),
            ("tauri-token-for-unit-tests", 403),
            ("invalid", 401),
        ):
            headers = {"Authorization": f"Bearer {token}"} if token else {}
            assert (await client.post(path, json=body, headers=headers)).status_code == status
        response = await client.post(
            path,
            json=body,
            headers={"Authorization": "Bearer agent-token-for-unit-tests"},
        )
        assert response.status_code == 503
        assert response.json()["error"]["details"] == {"code": "retrieval_unavailable"}
        assert "query" not in str(response.json())
        invalid = await client.post(
            path,
            json={**body, "topK": 100},
            headers={"Authorization": "Bearer agent-token-for-unit-tests"},
        )
        assert invalid.status_code == 422
        assert "topK" not in str(invalid.json())
