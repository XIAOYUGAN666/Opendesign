from alembic import command
from fastapi.testclient import TestClient

from src.infrastructure.app_factory import create_app
from src.modules.knowledge.composition import EmbeddingBatch, RerankBatch
from src.modules.knowledge.integrations.qdrant import RecallPoint
from src.modules.knowledge.retrieval.coordinator import KnowledgeRetrievalCoordinator
from tests.integration.knowledge.test_canonical_catalog import config, run
from tests.integration.knowledge.test_generation_coordinator import (
    candidate,
    fixture,
    publish,
    ready,
)
from tests.integration.knowledge.test_knowledge_catalog_api import _settings
from tests.integration.knowledge.test_knowledge_read_auth import AGENT_HEADERS, CORRELATION, PREFIX


def test_one_branch_timeout_returns_scoped_canonical_evidence(postgres_url, tmp_path):
    command.upgrade(config(postgres_url), "head")

    async def seed():
        engine, factory, store, _, vectors, coordinator = await fixture(postgres_url, tmp_path)
        try:
            job, canonical = await candidate(factory, store, text="胶合木 计算")
            manifest = await ready(coordinator, job, canonical)
            await publish(factory, store, job, manifest)
            point = next(
                key
                for key, value in vectors.points[manifest.generation_id].items()
                if value and "胶合木" in value
            )
            return job, manifest, RecallPoint(canonical.id, point)
        finally:
            await engine.dispose()

    job, manifest, point = run(seed())
    calls = []

    class VectorAdapter:
        async def verify_generation_for_recall(self, generation_id, profile):
            assert generation_id == manifest.generation_id and profile == manifest.profile

        async def recall(self, **kwargs):
            assert kwargs["base_id"] == job.knowledge_base_id
            assert kwargs["generation_id"] == manifest.generation_id
            assert kwargs["canonical_ids"] == (point.canonical_id,)
            calls.append(kwargs["branch"])
            if kwargs["branch"] == "visual_dense":
                raise TimeoutError()
            return (point,)

    class Provider:
        async def embed_text(self, items, *, query):
            assert query and items[0].text == "胶合木 计算"
            return EmbeddingBatch({items[0].id: (0.1,) * manifest.profile.text_dimensions}, {})

        async def embed_visual(self, items, *, query):
            return EmbeddingBatch({items[0].id: (0.1,) * manifest.profile.visual_dimensions}, {})

        async def rerank(self, query, items, *, visual, guard=None):
            assert not visual and query.text == "胶合木 计算"
            assert items[0].text == "胶合木 计算"
            return RerankBatch({items[0].id: 0.5}, {})

    app = create_app(_settings(postgres_url, tmp_path))
    with TestClient(app) as client:
        provider = Provider()
        app.state.knowledge_retrieval = KnowledgeRetrievalCoordinator(
            app.state.session_factory,
            VectorAdapter(),
            provider,
            provider,
            app.state.knowledge_reader,
        )
        opened = client.post(
            PREFIX,
            headers=AGENT_HEADERS,
            json={
                "scope": {"kind": "selected", "knowledgeBaseIds": [str(job.knowledge_base_id)]},
                "correlation": CORRELATION,
            },
        )
        assert opened.status_code == 201
        response = client.post(
            f"{PREFIX}/{opened.json()['id']}/search",
            headers=AGENT_HEADERS,
            json={
                "correlation": CORRELATION,
                "queries": [{"text": "胶合木 计算", "exactTerms": ["胶合木"]}],
            },
        )
        assert response.status_code == 200, response.json()
        value = response.json()
        assert value["status"] == "partial"
        assert {"lexical", "text_dense", "visual_dense", "exact"} == set(calls)
        assert value["branchIssues"] == [
            {"queryIndex": 0, "branch": "visual_dense", "code": "timeout"}
        ]
        (hit,) = value["hits"]
        assert hit["locator"]["canonicalRevisionId"] == str(point.canonical_id)
        assert hit["excerpt"] == "胶合木 计算"
        assert hit["branches"] == ["exact", "lexical", "text_dense"]
