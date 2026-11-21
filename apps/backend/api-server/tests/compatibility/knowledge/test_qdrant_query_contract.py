"""Live query contract on a disposable, synthetic collection."""

import os
from uuid import uuid4

import pytest
from qdrant_client import AsyncQdrantClient, models

pytestmark = [
    pytest.mark.compatibility,
    pytest.mark.qdrant_live,
    pytest.mark.skipif(
        os.getenv("RUN_KNOWLEDGE_QDRANT_LIVE") != "1",
        reason="live Qdrant is opt-in",
    ),
]


def scope(**fields: str) -> models.Filter:
    return models.Filter(
        must=[
            models.FieldCondition(key=key, match=models.MatchValue(value=value))
            for key, value in fields.items()
        ]
    )


async def test_native_qdrant_query_contract(record_property):
    collection = f"knowledge_query_contract_{uuid4().hex}"
    client = AsyncQdrantClient(
        url=os.getenv("KNOWLEDGE_TEST_QDRANT_URL", "http://127.0.0.1:6333"),
        api_key=os.getenv("QDRANT_API_KEY"),
    )
    current = scope(knowledge_base_id="one", revision="new", kind="chunk")
    lexical = models.TextQuery(text="胶合木")
    params = models.SearchParams(idf=models.IdfCorpusParams(corpus=current))

    def point(id, base, revision, kind, text, document="target"):
        return models.PointStruct(
            id=id,
            vector={"text": [1.0, 0.0]},
            payload={
                "knowledge_base_id": base,
                "revision": revision,
                "kind": kind,
                "document_id": document,
                "search_text": text,
            },
        )

    try:
        record_property("qdrant_version", (await client.info()).version)
        await client.create_collection(
            collection, vectors_config={"text": models.VectorParams(size=2, distance="Cosine")}
        )
        await client.create_payload_index(
            collection,
            "search_text",
            field_schema=models.TextIndexParams(
                type="text", tokenizer=models.TokenizerType.MULTILINGUAL, scoring=True
            ),
            wait=True,
        )
        await client.upsert(
            collection,
            points=[
                point(1, "one", "new", "chunk", "胶合木"),
                point(2, "one", "new", "chunk", "钢筋"),
                point(3, "one", "old", "chunk", "胶合木"),
                point(4, "one", "new", "wiki", "胶合木"),
                point(5, "one", "new", "chunk", "胶合木", "other-target"),
            ],
            wait=True,
        )

        async def query():
            return (
                await client.query_points(
                    collection,
                    query=lexical,
                    using="search_text",
                    query_filter=current,
                    search_params=params,
                )
            ).points

        baseline = {p.id: p.score for p in await query()}
        assert baseline.keys() == {1, 5}
        assert all(score > 0 for score in baseline.values())
        await client.upsert(
            collection,
            points=[point(i, "two", "new", "chunk", "胶合木") for i in range(6, 26)]
            + [point(26, "two", "new", "wiki", "胶合木")],
            wait=True,
        )
        assert {p.id: p.score for p in await query()} == pytest.approx(baseline)
        prefetch = [
            models.Prefetch(query=lexical, using="search_text", filter=current, params=params),
            models.Prefetch(query=[1.0, 0.0], using="text", filter=current),
        ]
        fusion = models.FusionQuery(fusion=models.Fusion.RRF)
        result = await client.query_points(
            collection, prefetch=prefetch, query=fusion, query_filter=current
        )
        assert {p.id for p in result.points} == {1, 2, 5}
        groups = await client.query_points_groups(
            collection,
            prefetch=prefetch,
            query=fusion,
            query_filter=current,
            group_by="document_id",
            group_size=1,
        )
        assert {g.id for g in groups.groups} == {"target", "other-target"}
        first, marker = await client.scroll(collection, scroll_filter=current, limit=2)
        assert marker is not None
        second, end = await client.scroll(collection, scroll_filter=current, limit=2, offset=marker)
        assert end is None
        assert [p.id for p in first + second] == [1, 2, 5]
    finally:
        try:
            if await client.collection_exists(collection):
                await client.delete_collection(collection)
        finally:
            await client.close()
