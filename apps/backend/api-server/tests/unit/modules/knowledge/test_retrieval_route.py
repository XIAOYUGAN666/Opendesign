import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.app_factory import create_app
from src.interfaces.api.dependencies import get_knowledge_retrieval
from src.modules.knowledge.retrieval.contracts import (
    KnowledgeSearchResponse,
    RetrievalDiagnostics,
)
from tests.unit.infrastructure.test_settings import make_settings


class _SyntheticSearch:
    async def search(self, _request):
        return KnowledgeSearchResponse(
            status="no_evidence",
            snapshot_id="a" * 64,
            resolved_knowledge_base_ids=(),
            evidence=(),
            visual_parts=(),
            limitations=(),
            diagnostics=RetrievalDiagnostics(
                candidate_count=0, returned_count=0, snapshot_attempt_count=1
            ),
        )


@pytest.mark.asyncio
async def test_internal_search_accepts_only_agent_principal_and_is_hidden(tmp_path) -> None:
    app = create_app(make_settings(api_server_data_dir=str(tmp_path)))
    app.dependency_overrides[get_knowledge_retrieval] = _SyntheticSearch

    async def reject_startup() -> None:
        raise AssertionError("route authorization test must not start application services")

    app.state.database_health_check = reject_startup
    body = {"query": "synthetic bridge", "scope": {"kind": "all_active_global"}}
    path = "/api/internal/v1/knowledge/search"
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        assert path not in (await client.get("/openapi.json")).json()["paths"]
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
        assert response.status_code == 200
        assert response.json()["status"] == "no_evidence"
        invalid = await client.post(
            path,
            json={**body, "topK": 100},
            headers={"Authorization": "Bearer agent-token-for-unit-tests"},
        )
        assert invalid.status_code == 422
        assert "topK" not in str(invalid.json())
