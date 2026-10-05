from datetime import UTC, datetime
from hashlib import sha256
from uuid import UUID

import pytest

from src.modules.knowledge.composition import DenseEmbedding, SparseEmbedding
from src.modules.knowledge.exceptions import KnowledgeSearchFailure
from src.modules.knowledge.integrations.qdrant import KnowledgeCandidate
from src.modules.knowledge.retrieval.contracts import KnowledgeSearchRequest
from src.modules.knowledge.retrieval.coordinator import KnowledgeRetrievalCoordinator
from src.modules.knowledge.retrieval.observability import RetrievalObserver, RetrievalStageEvent
from src.modules.knowledge.retrieval.snapshot import SnapshotDocumentVersion, build_snapshot

BASE = UUID("00000000-0000-0000-0000-000000000001")
DOC = UUID("00000000-0000-0000-0000-000000000002")
VERSION = UUID("00000000-0000-0000-0000-000000000003")
POINT = UUID("00000000-0000-0000-0000-000000000004")
HASH = sha256(b"synthetic bridge").hexdigest()


def frozen(manifest_hash: str = "a" * 64):
    return build_snapshot(
        [BASE],
        [
            SnapshotDocumentVersion(
                knowledge_base_id=BASE,
                knowledge_base_name="合成知识库",
                document_id=DOC,
                document_name="合成桥梁.pdf",
                version_id=VERSION,
                artifact_manifest_sha256=manifest_hash,
                published_at=datetime(2026, 9, 15, tzinfo=UTC),
            )
        ],
    )


class _EmbeddingPort:
    def __init__(self, kind: str) -> None:
        self.kind = kind
        self.calls = 0

    async def embed_query(self, _query: str):
        self.calls += 1
        if self.kind == "sparse":
            return SparseEmbedding(
                model="Qdrant/bm25",
                tokenizer_version="synthetic",
                input_sha256=HASH,
                indices=(1,),
                values=(0.5,),
            )
        return DenseEmbedding(
            model="text-embedding-3-small",
            dimensions=1536,
            input_sha256=HASH,
            values=(0.1,) * 1536,
        )

    async def embed_text_query(self, _query: str):
        self.calls += 1
        return DenseEmbedding(
            model="google/gemini-embedding-2",
            dimensions=768,
            input_sha256=HASH,
            values=(0.1,) * 768,
        )


class _Vector:
    def __init__(self) -> None:
        self.searches = 0

    async def verify_search_schema(self) -> None:
        return None

    async def search(self, _request):
        self.searches += 1
        return (
            KnowledgeCandidate(
                point_id=POINT,
                knowledge_base_id=BASE,
                document_id=DOC,
                version_id=VERSION,
                point_kind="text_chunk",
                page_index=0,
                content="合成跨度 12 米",
                retrieval_branches=("text_dense",),
            ),
        )


class _Store:
    pass


def coordinator():
    dense = _EmbeddingPort("dense")
    sparse = _EmbeddingPort("sparse")
    multimodal = _EmbeddingPort("multimodal")
    vector = _Vector()
    return (
        KnowledgeRetrievalCoordinator(
            session_factory=lambda: None,
            text_embeddings=dense,
            sparse_embeddings=sparse,
            multimodal_embeddings=multimodal,
            vector_store=vector,
            artifact_store=_Store(),
        ),
        dense,
        vector,
    )


def query(expected_snapshot_id: str | None = None) -> KnowledgeSearchRequest:
    return KnowledgeSearchRequest.model_validate(
        {
            "query": "synthetic bridge",
            "scope": {"kind": "all_active_global"},
            **({"expectedSnapshotId": expected_snapshot_id} if expected_snapshot_id else {}),
        }
    )


@pytest.mark.asyncio
async def test_pinned_snapshot_mismatch_fails_before_embedding_or_qdrant(monkeypatch) -> None:
    async def freeze(_factory, _scope):
        return frozen()

    monkeypatch.setattr("src.modules.knowledge.retrieval.coordinator.freeze_snapshot", freeze)
    service, dense, vector = coordinator()
    with pytest.raises(KnowledgeSearchFailure) as failure:
        await service.search(query("b" * 64))
    assert failure.value.details == {"code": "snapshot_unstable"}
    assert dense.calls == 0
    assert vector.searches == 0


@pytest.mark.asyncio
async def test_first_unpinned_churn_discards_attempt_then_returns_second(monkeypatch) -> None:
    snapshots = iter([frozen("a" * 64), frozen("b" * 64)])
    validation = iter([False, True])

    async def freeze(_factory, _scope):
        return next(snapshots)

    async def revalidate(_factory, _snapshot):
        return next(validation)

    monkeypatch.setattr("src.modules.knowledge.retrieval.coordinator.freeze_snapshot", freeze)
    monkeypatch.setattr(
        "src.modules.knowledge.retrieval.coordinator.revalidate_snapshot", revalidate
    )
    service, dense, vector = coordinator()
    result = await service.search(query())
    assert result.status == "success"
    assert result.snapshot_id == frozen("b" * 64).snapshot_id
    assert result.diagnostics.snapshot_attempt_count == 2
    assert len(result.evidence) == 1
    assert dense.calls == 2
    assert vector.searches == 2


@pytest.mark.asyncio
async def test_coordinator_emits_only_safe_stage_events(monkeypatch) -> None:
    async def freeze(_factory, _scope):
        return frozen()

    async def revalidate(_factory, _snapshot):
        return True

    monkeypatch.setattr("src.modules.knowledge.retrieval.coordinator.freeze_snapshot", freeze)
    monkeypatch.setattr(
        "src.modules.knowledge.retrieval.coordinator.revalidate_snapshot", revalidate
    )
    service, _, _ = coordinator()
    events: list[RetrievalStageEvent] = []
    object.__setattr__(service, "observer", RetrievalObserver(events.append))
    await service.search(query())
    assert {event.stage for event in events} == {
        "request",
        "snapshot",
        "embedding",
        "qdrant",
        "hydration",
        "revalidation",
    }
    assert all(event.status == "ok" and event.elapsed_ms >= 0 for event in events)
    assert next(event.count for event in events if event.stage == "qdrant") == 1
    assert next(event.count for event in events if event.stage == "embedding") == 3
    assert next(event.count for event in events if event.stage == "hydration") == 1
    assert "synthetic bridge" not in repr(events)
