import asyncio
import os
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from qdrant_client import AsyncQdrantClient, models as q

from app.agent.params.subagents.knowledge_researcher.client import (
    KnowledgeSearchClientError,
)
from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
    DenseEncoding,
    KnowledgeIndexProfile,
    PublicationSnapshotView,
    PublishedLibraryIndexView,
    PublishedRevisionView,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.engine import (
    DirectRetrieval,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.grep import grep_chunks
from app.agent.params.subagents.knowledge_researcher.retrieval.metadata import (
    MetadataCondition,
    MetadataSearch,
    search_metadata,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.models import (
    ExactLocation,
    GrepInput,
    IntegerRange,
    SearchInput,
    SearchTarget,
)


def library(collection, space="compatible"):
    base = uuid4()
    profile = KnowledgeIndexProfile(encoding=DenseEncoding(dimensions=2, model=space))
    return PublishedLibraryIndexView(
        knowledge_base_id=base,
        collection=collection,
        encoding_id=uuid4().hex,
        dense_space_id=space,
        profile=profile,
    )


def member(index):
    return PublishedRevisionView(
        knowledge_base_id=index.knowledge_base_id,
        document_id=uuid4(),
        canonical_revision_id=uuid4(),
        source_revision_id=uuid4(),
        metadata_revision=2,
    )


def snapshot(indexes, members, expires=90):
    return PublicationSnapshotView(
        id=uuid4(),
        expires_at=datetime.now(UTC) + timedelta(seconds=expires),
        catalog_revision=1,
        knowledge_base_ids=[index.knowledge_base_id for index in indexes],
        members=members,
        libraries=indexes,
        index=None,
    )


def payload(index, revision):
    return {
        **revision.model_dump(mode="json", exclude={"metadata_revision"}),
        "scope": "document",
        "encoding_id": index.encoding_id,
    }


def record(index, revision, text, *, kind="chunk", append="", cell_spans=()):
    values = payload(index, revision) | {
        "kind": kind,
        "search_text": text + append,
        "body_length": len(text),
        "preview": text,
        "document_name": "Fixture",
        "chunk_id": str(uuid4()),
        "cell_spans": list(cell_spans),
    }
    if kind == "metadata":
        values.update(
            metadata_revision=revision.metadata_revision,
            metadata={"integer": {"year": 2025}},
            metadata_values={"year": 2025},
        )
    return q.PointStruct(id=str(uuid4()), vector={"dense": [1.0, 0.0]}, payload=values)


class Embeddings:
    def __init__(self):
        self.requests = []

    async def embed(self, text, encoding):
        self.requests.append((text, encoding.model))
        return [1.0, 0.0]


class FakeQdrant:
    def __init__(self, fixture):
        self.fixture = fixture
        self.calls = []

    async def query_points(self, **kwargs):
        self.calls.append(kwargs)
        if kwargs["collection_name"] == "failed":
            raise OSError("unavailable")
        point = self.fixture[kwargs["collection_name"]]
        return SimpleNamespace(
            points=[
                q.ScoredPoint(
                    id=point.id,
                    version=0,
                    score=1.0,
                    payload=point.payload,
                )
            ]
        )


async def test_search_reuses_query_across_overlapping_batches_and_scope():
    index = library("cached")
    revision = member(index)
    current = snapshot((index,), (revision,))
    provider = Embeddings()
    qdrant = FakeQdrant({index.collection: record(index, revision, "胶合木")})
    reader = DirectRetrieval(qdrant, provider)
    left, right = await asyncio.gather(
        reader.search(current, SearchInput(queries=("甲", "乙")), "hybrid"),
        reader.search(current, SearchInput(queries=("乙", "丙")), "hybrid"),
    )
    assert left[1] == right[0]
    assert len(qdrant.calls) == len(provider.requests) == 3
    await reader.search(current, SearchInput(queries=("乙",), limit=3), "hybrid")
    await reader.search(snapshot((index,), (revision,)), SearchInput(queries=("乙",)), "hybrid")
    assert len(qdrant.calls) == len(provider.requests) == 5


async def test_multi_library_shares_compatible_vectors_and_preserves_failure_status():
    indexes = (library("one"), library("two"), library("failed", "other"))
    members = tuple(member(index) for index in indexes)
    provider = Embeddings()
    qdrant = FakeQdrant(
        {
            index.collection: record(index, revision, "胶合木")
            for index, revision in zip(indexes, members, strict=True)
        }
    )
    client = DirectRetrieval(qdrant, provider)
    request = SearchInput(queries=("胶合木",))
    (result,) = await client.search(snapshot(indexes, members), request, "hybrid")
    assert result.status == "partial"
    assert len(result.hits) == 2
    assert provider.requests == [("胶合木", "compatible"), ("胶合木", "other")]
    assert result.failures[0].knowledge_base_id == indexes[-1].knowledge_base_id
    for call in qdrant.calls:
        assert call["limit"] == 12
        assert [branch.limit for branch in call["prefetch"]] == [48, 48]
        assert all(branch.filter == call["query_filter"] for branch in call["prefetch"])
    only_failure = SearchTarget(knowledge_base_ids=(indexes[-1].knowledge_base_id,))
    (result,) = await client.search(
        snapshot(indexes, members),
        SearchInput(queries=("none",), target=only_failure),
        "lexical",
    )
    assert result.status == "unavailable"
    (result,) = await client.search(snapshot((), ()), request, "lexical")
    assert not result.hits and result.status == "complete"
    with pytest.raises(KnowledgeSearchClientError, match="research_context_expired"):
        await client.search(snapshot(indexes, members, expires=-1), request, "hybrid")


@pytest.mark.skipif(
    os.getenv("RUN_KNOWLEDGE_QDRANT_LIVE") != "1",
    reason="requires a disposable Qdrant service",
)
async def test_qdrant_uses_published_membership_for_bm25_hybrid_nested_location_and_metadata():
    collection = f"knowledge_agent_recall_{uuid4().hex}"
    client = AsyncQdrantClient(url=os.environ["KNOWLEDGE_TEST_QDRANT_URL"])
    base = library(collection)
    active, withdrawn = member(base), member(base)
    span = {
        "sheet_name": "Sheet A",
        "row_first": 5,
        "row_last": 10,
        "column_first": 2,
        "column_last": 3,
    }
    other_sheet = {
        "sheet_name": "Sheet B",
        "row_first": 1,
        "row_last": 2,
        "column_first": 10,
        "column_last": 15,
    }
    one = record(
        base,
        active,
        "timber 2025",
        append=" overlay 2030",
        cell_spans=(span, other_sheet),
    )
    another = record(base, active, "timber 2026")
    another.payload["block_type"] = ["image"]
    another.vector = {}
    stale = record(base, withdrawn, "timber 1999")
    metadata = record(base, active, "", kind="metadata")
    old_metadata = record(base, active, "", kind="metadata")
    old_metadata.payload["metadata_revision"] = 1
    try:
        await client.create_collection(
            collection,
            vectors_config={
                "dense": q.VectorParams(size=2, distance=q.Distance.COSINE)
            },
        )
        await client.create_payload_index(
            collection,
            "search_text",
            field_schema=q.TextIndexParams(
                type=q.TextIndexType.TEXT,
                tokenizer=q.TokenizerType.MULTILINGUAL,
                scoring=True,
            ),
            wait=True,
        )
        await client.upsert(
            collection, [one, another, stale, metadata, old_metadata], wait=True
        )
        engine = DirectRetrieval(client, Embeddings())
        current = snapshot((base,), (active,))
        figure = await engine.locate(current, ExactLocation(document_name="Fixture", block_type="figure"))
        assert [str(item.point_id) for item in figure.hits] == [another.id]
        request = SearchInput(queries=("timber",))
        (lexical,) = await engine.search(current, request, "lexical")
        assert {str(item.point_id) for item in lexical.hits} == {one.id, another.id}
        (ranked,) = await engine.search(current, request, "hybrid")
        assert {str(item.point_id) for item in ranked.hits} == {one.id, another.id}
        (grouped,) = await engine.search(
            current, request.model_copy(update={"group_by_document": True}), "hybrid"
        )
        assert len(grouped.hits) == 1
        matching = await engine.locate(
            current,
            ExactLocation(
                sheet_name="Sheet A",
                rows=IntegerRange(first=7, last=8),
                columns=IntegerRange(first=2, last=2),
            ),
        )
        assert [str(item.point_id) for item in matching.hits] == [one.id]
        mismatched = await engine.locate(
            current,
            ExactLocation(
                sheet_name="Sheet A",
                rows=IntegerRange(first=1, last=2),
                columns=IntegerRange(first=10, last=10),
            ),
        )
        assert not mismatched.hits
        result = await grep_chunks(engine, current, GrepInput(pattern=r"20\d{2}"))
        assert result.complete and result.checked_chunks == 2
        assert {item.match for item in result.matches} == {"2025", "2026"}
        shortlist = await grep_chunks(
            engine, current, GrepInput(pattern=r"2025", candidate_query="timber")
        )
        assert not shortlist.complete and len(shortlist.matches) == 1
        filtered = await search_metadata(
            engine,
            current,
            MetadataSearch(
                groups=(
                    (
                        MetadataCondition(
                            field="year", kind="integer", operator="gte", value=2024
                        ),
                    ),
                )
            ),
        )
        assert filtered.complete and [
            entry.metadata_revision for entry in filtered.hits
        ] == [2]
    finally:
        if await client.collection_exists(collection):
            await client.delete_collection(collection)
        await client.close()
