from fastapi.testclient import TestClient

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


def test_internal_search_accepts_only_agent_principal_and_is_hidden(tmp_path) -> None:
    app = create_app(make_settings(api_server_data_dir=str(tmp_path)))
    app.dependency_overrides[get_knowledge_retrieval] = _SyntheticSearch

    async def healthy() -> None:
        return None

    app.state.database_health_check = healthy
    body = {"query": "synthetic bridge", "scope": {"kind": "all_active_global"}}
    path = "/api/internal/v1/knowledge/search"
    with TestClient(app) as client:
        assert path not in client.get("/openapi.json").json()["paths"]
        for token, status in (
            (None, 401),
            ("public-token-for-unit-tests", 403),
            ("tauri-token-for-unit-tests", 403),
            ("invalid", 401),
        ):
            headers = {"Authorization": f"Bearer {token}"} if token else {}
            assert client.post(path, json=body, headers=headers).status_code == status
        response = client.post(
            path,
            json=body,
            headers={"Authorization": "Bearer agent-token-for-unit-tests"},
        )
        assert response.status_code == 200
        assert response.json()["status"] == "no_evidence"
        invalid = client.post(
            path,
            json={**body, "topK": 100},
            headers={"Authorization": "Bearer agent-token-for-unit-tests"},
        )
        assert invalid.status_code == 422
        assert "topK" not in str(invalid.json())
