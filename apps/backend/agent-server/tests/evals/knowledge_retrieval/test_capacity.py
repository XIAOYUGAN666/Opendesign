"""Opt-in Qdrant capacity probe using the production published-revision filter."""

import asyncio
import json
import math
import os
import random
from datetime import UTC, datetime, timedelta
from statistics import median
from time import perf_counter
from uuid import uuid4

import pytest
from qdrant_client import AsyncQdrantClient, models as q

from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
    DenseEncoding,
    KnowledgeIndexProfile,
    PublicationSnapshotView,
    PublishedLibraryIndexView,
    PublishedRevisionView,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.engine import DirectRetrieval
from app.agent.params.subagents.knowledge_researcher.retrieval.filters import LibraryScope
from app.agent.params.subagents.knowledge_researcher.retrieval.models import SearchTarget


def p95(samples):
    return sorted(samples)[math.ceil(len(samples) * 0.95) - 1]


@pytest.mark.skipif(
    os.getenv("RUN_KNOWLEDGE_CAPACITY") != "1",
    reason="opt-in benchmark on a disposable Qdrant endpoint",
)
async def test_published_library_with_ten_thousand_documents():
    url = os.environ["KNOWLEDGE_TEST_QDRANT_URL"]
    client = AsyncQdrantClient(url=url, timeout=60, trust_env=False)
    name = f"knowledge_capacity_{uuid4().hex}"
    encoding = DenseEncoding(model="capacity-fixture", dimensions=2048)
    index = PublishedLibraryIndexView(
        collection=name,
        knowledge_base_id=uuid4(),
        encoding_id="capacity-fixture",
        dense_space_id="capacity-fixture",
        profile=KnowledgeIndexProfile(encoding=encoding),
    )
    rng = random.Random(55123)
    members = [
        PublishedRevisionView(
            knowledge_base_id=index.knowledge_base_id,
            document_id=uuid4(),
            source_revision_id=uuid4(),
            canonical_revision_id=uuid4(),
            metadata_revision=1,
        )
        for _ in range(10_000)
    ]
    library = LibraryScope(index, {item.canonical_revision_id: item for item in members})
    all_docs = SearchTarget()
    subset = SearchTarget(document_ids=tuple(member.document_id for member in members[:100]))
    snapshot = PublicationSnapshotView(
        catalog_revision=1,
        expires_at=datetime.now(UTC) + timedelta(minutes=30),
        id=uuid4(),
        index=None,
        knowledge_base_ids=[index.knowledge_base_id],
        libraries=[index],
        members=members,
    )
    vector = [0.0] * 2048
    vector[0] = 1.0
    engine = DirectRetrieval(client, None)
    started = perf_counter()
    try:
        await client.create_collection(name, vectors_config={"dense": q.VectorParams(size=2048, distance="Cosine")})
        for field, schema in (
            ("knowledge_base_id", "keyword"), ("scope", "keyword"), ("kind", "keyword"),
            ("encoding_id", "keyword"), ("canonical_revision_id", "uuid"),
            ("document_id", "uuid"),
            ("search_text", q.TextIndexParams(type="text", tokenizer="multilingual", scoring=True)),
        ):
            await client.create_payload_index(name, field, field_schema=schema, wait=True)
        points = []
        total = 0
        for ordinal, member in enumerate(members):
            dense = [rng.randrange(-20, 21) / 1000 for _ in range(2048)]
            if ordinal == 0:
                dense = vector
            payload = {
                **member.model_dump(mode="json", exclude={"artifact_kinds", "metadata_revision"}),
                "kind": "chunk", "scope": "document", "encoding_id": index.encoding_id,
                "search_text": "胶合木 支座跨度 kslindigo" if ordinal == 0 else "工程资料 材料与构造 一般规定",
            }
            count = 1 + ordinal % 4 if ordinal % 100 else 14
            for _ in range(count):
                points.append(q.PointStruct(id=str(uuid4()), vector={"dense": dense}, payload=payload))
                if len(points) == 64:
                    await client.upsert(name, points=points, wait=True)
                    total += len(points)
                    points = []
        if points:
            await client.upsert(name, points=points, wait=True)
            total += len(points)
        index_seconds = perf_counter() - started

        async def sample(mode, target):
            tick = perf_counter()
            result = await engine.ranked(
                library, target, "kslindigo", mode, vector=vector,
                limit=8, fields=("document_id",),
            )
            assert result and result[0].payload["document_id"] == str(members[0].document_id)
            return (perf_counter() - tick) * 1000

        first_ms = await sample("hybrid", all_docs)
        delays = {}
        for mode in ("lexical", "semantic", "hybrid"):
            warm = [await sample(mode, all_docs) for _ in range(20)]
            tick = perf_counter()
            concurrent = await asyncio.gather(*(sample(mode, subset) for _ in range(8)))
            delays[mode] = {
                "warm_ms_p50": round(median(warm), 1),
                "warm_ms_p95": round(p95(warm), 1),
                "concurrent_filtered_ms_p95": round(p95(concurrent), 1),
                "concurrent_filtered_queries_per_second": round(8 / (perf_counter() - tick), 1),
            }
        reported = await client.get_collection(name)
        inactive_revision = str(uuid4())
        points = [
            q.PointStruct(
                id=str(uuid4()),
                vector={"dense": vector},
                payload={
                    **payload,
                    "canonical_revision_id": inactive_revision,
                    "search_text": "kslindigo",
                },
            )
            for _ in range(128)
        ]
        _, *during_write = await asyncio.gather(
            client.upsert(name, points=points, wait=True),
            *(sample("hybrid", all_docs) for _ in range(8)),
        )
        assert (await client.count(name, exact=True)).count == total + len(points)
        print(json.dumps({
            "qdrant_version": (await client.info()).version,
            "documents": len(members), "points": total,
            "count_verified": reported.points_count, "indexed_vectors": reported.indexed_vectors_count,
            "build_seconds": round(index_seconds, 1), "first_hybrid_ms": round(first_ms, 1),
            "snapshot_bytes": len(snapshot.model_dump_json(by_alias=True).encode()),
            "filter_bytes": len(library.scope(all_docs).model_dump_json(exclude_none=True).encode()),
            "selective_filter_bytes": len(library.scope(subset).model_dump_json(exclude_none=True).encode()),
            "during_write_rrf_p95_ms": round(p95(during_write), 1),
            "delays": delays,
        }))
        assert reported.points_count == total
    finally:
        try:
            if await client.collection_exists(name):
                await client.delete_collection(name)
        finally:
            await client.close()
