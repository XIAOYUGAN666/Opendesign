from hashlib import sha256
from uuid import UUID

import pytest
from qdrant_client import models
from qdrant_client.http.models.models import QueryResponse

from src.modules.knowledge.composition import DenseEmbedding, SparseEmbedding
from src.modules.knowledge.integrations.qdrant import (
    KnowledgeVectorSearch,
    QdrantIntegrationError,
    QdrantKnowledgeStore,
)
from src.modules.knowledge.retrieval.query_embeddings import QueryEmbeddingBundle

BASE = UUID("00000000-0000-0000-0000-000000000001")
DOC = UUID("00000000-0000-0000-0000-000000000002")
VERSION = UUID("00000000-0000-0000-0000-000000000003")
POINT = UUID("00000000-0000-0000-0000-000000000004")
HASH = sha256(b"synthetic query").hexdigest()


def request(
    *,
    bases: tuple[UUID, ...] = (BASE,),
    versions: tuple[UUID, ...] = (VERSION,),
    branch_names: tuple[str, ...] = ("text_dense", "text_sparse", "multimodal_dense"),
) -> KnowledgeVectorSearch:
    return KnowledgeVectorSearch(
        knowledge_base_ids=bases,
        version_ids=versions,
        embeddings=QueryEmbeddingBundle(
            text_dense=DenseEmbedding(
                model="text-embedding-3-small",
                dimensions=1536,
                input_sha256=HASH,
                values=(0.1,) * 1536,
            ),
            text_sparse=SparseEmbedding(
                model="Qdrant/bm25",
                tokenizer_version="synthetic",
                input_sha256=HASH,
                indices=(1,),
                values=(0.5,),
            ),
            multimodal_dense=DenseEmbedding(
                model="google/gemini-embedding-2",
                dimensions=768,
                input_sha256=HASH,
                values=(0.2,) * 768,
            ),
        ),
        branch_limit=30,
        final_limit=8,
        branch_names=branch_names,
    )


class _Client:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    async def query_batch_points(self, **kwargs: object) -> list[QueryResponse]:
        self.calls.append(kwargs)
        point = models.ScoredPoint(
            id=POINT,
            version=1,
            score=0.5,
            payload={
                "knowledge_base_id": str(BASE),
                "document_id": str(DOC),
                "version_id": str(VERSION),
                "point_kind": "text_chunk",
                "page_index": 0,
                "page_range": [0, 1],
                "content": "Synthetic span 12m",
            },
        )
        return [
            QueryResponse(points=[point]),
            QueryResponse(points=[point]),
            QueryResponse(points=[point]),
            QueryResponse(points=[]),
        ]


@pytest.mark.asyncio
async def test_four_native_queries_share_exact_filter_and_true_provenance() -> None:
    client = _Client()
    store = QdrantKnowledgeStore(client)
    store._schema_ready = True
    rows = await store.search(request())
    assert len(client.calls) == 1
    call = client.calls[0]
    assert call["collection_name"] == "knowledge"
    batch = call["requests"]
    assert len(batch) == 4
    assert isinstance(batch[0].query, models.RrfQuery)
    assert [branch.using for branch in batch[0].prefetch] == [
        "text_dense",
        "text_sparse",
        "multimodal_dense",
    ]
    assert all(item.filter is batch[0].filter for item in batch)
    assert all(branch.filter is batch[0].filter for branch in batch[0].prefetch)
    assert batch[0].prefetch[1].params.idf.corpus is batch[0].filter
    assert batch[2].params.idf.corpus is batch[0].filter
    assert all(item.with_vector is False for item in batch)
    assert "page_range" in batch[0].with_payload
    assert batch[0].limit == 8
    assert all(item.limit == 30 for item in batch[1:])
    assert rows[0].point_id == POINT
    assert rows[0].page_range == (0, 1)
    assert rows[0].retrieval_branches == ("text_dense", "text_sparse")
    assert "score" not in rows[0].model_dump()


@pytest.mark.asyncio
async def test_server_owned_ablation_grid_uses_only_selected_prefetch_branches() -> None:
    from tests.evaluation.knowledge_retrieval.harness import ABLATION_GRID

    class AblationClient(_Client):
        async def query_batch_points(self, **kwargs: object) -> list[QueryResponse]:
            batch = kwargs["requests"]
            self.calls.append(kwargs)
            point = models.ScoredPoint(
                id=POINT,
                version=1,
                score=0.5,
                payload={
                    "knowledge_base_id": str(BASE),
                    "document_id": str(DOC),
                    "version_id": str(VERSION),
                    "point_kind": "text_chunk",
                    "content": "synthetic",
                },
            )
            return [QueryResponse(points=[point]) for _ in batch]

    for selected in ABLATION_GRID.values():
        client = AblationClient()
        store = QdrantKnowledgeStore(client)
        store._schema_ready = True
        result = await store.search(request(branch_names=selected))
        batch = client.calls[0]["requests"]
        assert len(batch) == len(selected) + 1
        assert [branch.using for branch in batch[0].prefetch] == list(selected)
        assert result[0].retrieval_branches == selected


@pytest.mark.asyncio
async def test_empty_exact_scope_never_queries_qdrant() -> None:
    client = _Client()
    store = QdrantKnowledgeStore(client)
    store._schema_ready = True
    assert await store.search(request(bases=())) == ()
    assert await store.search(request(versions=())) == ()
    assert client.calls == []


@pytest.mark.asyncio
async def test_missing_provenance_or_malformed_payload_fails_closed() -> None:
    class BadClient(_Client):
        def __init__(self, *, missing_provenance: bool) -> None:
            super().__init__()
            self.missing_provenance = missing_provenance

        async def query_batch_points(self, **kwargs: object) -> list[QueryResponse]:
            responses = await super().query_batch_points(**kwargs)
            if self.missing_provenance:
                return [responses[0], *[QueryResponse(points=[]) for _ in range(3)]]
            bad = (
                responses[0]
                .points[0]
                .model_copy(
                    update={"payload": {"knowledge_base_id": str(BASE), "version_id": str(VERSION)}}
                )
            )
            return [QueryResponse(points=[bad]), *responses[1:]]

    for missing_provenance in (True, False):
        store = QdrantKnowledgeStore(BadClient(missing_provenance=missing_provenance))
        store._schema_ready = True
        with pytest.raises(QdrantIntegrationError):
            await store.search(request())


@pytest.mark.asyncio
async def test_malformed_cross_page_range_is_rejected_at_qdrant_boundary() -> None:
    class BadRangeClient(_Client):
        def __init__(self, page_range: list[int]) -> None:
            super().__init__()
            self.page_range = page_range

        async def query_batch_points(self, **kwargs: object) -> list[QueryResponse]:
            responses = await super().query_batch_points(**kwargs)
            return [
                QueryResponse(
                    points=[
                        item.model_copy(
                            update={
                                "payload": {
                                    **item.payload,
                                    "page_range": self.page_range,
                                }
                            }
                        )
                        for item in response.points
                    ]
                )
                for response in responses
            ]

    for bad_range in ([-1, 0], [5, 4], [2, 3]):
        store = QdrantKnowledgeStore(BadRangeClient(bad_range))
        store._schema_ready = True
        with pytest.raises(QdrantIntegrationError):
            await store.search(request())


@pytest.mark.asyncio
async def test_schema_not_validated_does_not_issue_query() -> None:
    client = _Client()
    store = QdrantKnowledgeStore(client)
    with pytest.raises(QdrantIntegrationError):
        await store.search(request())
    assert client.calls == []


@pytest.mark.asyncio
async def test_search_schema_verification_never_creates_missing_collection() -> None:
    class MissingCollection:
        def __init__(self) -> None:
            self.created = False

        async def collection_exists(self, _name: str) -> bool:
            return False

        async def create_collection(self, **_kwargs: object) -> None:
            self.created = True

    client = MissingCollection()
    store = QdrantKnowledgeStore(client)
    with pytest.raises(QdrantIntegrationError):
        await store.verify_search_schema()
    assert not client.created
