import os
from uuid import uuid4

import pytest
from qdrant_client import AsyncQdrantClient, models

from src.modules.knowledge.composition import EmbeddingBatch
from src.modules.knowledge.indexing.dense import embed_points
from src.modules.knowledge.indexing.profile import DenseEncoding, KnowledgeIndexProfile
from src.modules.knowledge.indexing.projection import project_chunk, project_metadata
from src.modules.knowledge.indexing.qdrant import DENSE_VECTOR, KnowledgeQdrantIndex
from src.modules.knowledge.ingestion.compilation.evidence import SourceScope
from src.modules.knowledge.ingestion.stages.chunk import KnowledgeChunk
from src.modules.knowledge.ingestion.stages.enrich import ChunkEnhancement, MetadataField


class Encoder:
    async def embed_dense(self, items, *, encoding, query, guard=None):
        assert not query
        return EmbeddingBatch(
            {item.id: (0.0, 1.0) if item.text == "手册" else (1.0, 0.0) for item in items}, {}
        )


def chunk(text, ordinal=0):
    return KnowledgeChunk(
        chunk_id=uuid4(),
        block_ids=(uuid4(),),
        ordinal=ordinal,
        content=text,
        text_format="plain",
        token_count=42,
    )


def test_profile_compatibility_is_independent_of_the_physical_collection():
    first = KnowledgeIndexProfile(encoding=DenseEncoding(compatibility_space="certified"))
    alias = KnowledgeIndexProfile(
        encoding=DenseEncoding(model="official-alias", compatibility_space="certified")
    )
    incompatible = KnowledgeIndexProfile(encoding=DenseEncoding(model="another-model"))
    assert first.collection == alias.collection == incompatible.collection
    assert first.can_switch_without_rebuild(alias)
    assert first.encoding_id == alias.encoding_id
    assert not first.can_switch_without_rebuild(incompatible)
    assert first.encoding_id != incompatible.encoding_id


@pytest.mark.parametrize("selection", ["body", "questions", "summary"])
async def test_dense_title_weights_and_lexical_representation_are_independent(selection):
    profile = KnowledgeIndexProfile(encoding=DenseEncoding(dimensions=2), vector_input=selection)
    scope = SourceScope(uuid4(), uuid4(), uuid4(), uuid4())
    block = chunk("原文。GB 55001-2021 条文 2.1.1")
    enhanced = ChunkEnhancement(questions=("问题？",), summary="概要")
    named = project_chunk(scope, block, "手册", profile, enhanced)
    unnamed = project_chunk(scope, block, "", profile, enhanced)
    assert named.payload["search_text"] == block.content
    assert named.payload["standard_number"] == ["GB55001-2021"]
    assert named.payload["clause_number"] == ["2.1.1"]
    assert (
        named.embed_content
        == {"body": block.content, "questions": "问题？", "summary": "概要"}[selection]
    )
    (point,) = await embed_points(Encoder(), profile.encoding, (named,))
    assert point.vector[DENSE_VECTOR] == pytest.approx([0.9, 0.1])
    (point,) = await embed_points(Encoder(), profile.encoding, (unnamed,))
    assert point.vector[DENSE_VECTOR] == [1.0, 0.0]


@pytest.mark.compatibility
@pytest.mark.qdrant_live
@pytest.mark.skipif(os.getenv("RUN_KNOWLEDGE_QDRANT_LIVE") != "1", reason="live Qdrant is opt-in")
async def test_shared_qdrant_collection_supports_lexical_only_and_metadata_payloads():
    client = AsyncQdrantClient(
        url=os.getenv("KNOWLEDGE_TEST_QDRANT_URL", "http://127.0.0.1:6333"),
        api_key=os.getenv("QDRANT_API_KEY"),
    )
    # Use a random schema size against the disposable test instance so cleanup is scoped.
    profile = KnowledgeIndexProfile(vector_input="questions", encoding=DenseEncoding(dimensions=2))
    scope = SourceScope(uuid4(), uuid4(), uuid4(), uuid4())
    body = project_chunk(scope, chunk("胶合木规范"), "手册", profile)
    dense = project_chunk(
        scope, chunk("结构计算", 1), "手册", profile, ChunkEnhancement(questions=("怎样计算？",))
    )
    metadata = project_metadata(
        scope,
        profile,
        2,
        {"year": MetadataField(kind="integer")},
        {"year": 2025},
    )
    points = await embed_points(Encoder(), profile.encoding, (body, dense, metadata))
    assert points[0].vector == {} and points[1].vector and points[2].vector == {}
    index = KnowledgeQdrantIndex(client)

    def equals(key, value):
        return models.FieldCondition(key=key, match=models.MatchValue(value=value))

    owner = equals("knowledge_base_id", str(scope.knowledge_base_id))
    chunks = models.Filter(must=[owner, equals("kind", "chunk")])
    try:
        await index.put(profile, points)
        lexical = await client.query_points(
            profile.collection,
            query=models.TextQuery(text="胶合木"),
            using="search_text",
            query_filter=chunks,
            search_params=models.SearchParams(idf=models.IdfCorpusParams(corpus=chunks)),
        )
        assert [point.id for point in lexical.points] == [str(body.id)]
        vector = await client.query_points(
            profile.collection, query=[1.0, 0.0], using=DENSE_VECTOR, query_filter=chunks
        )
        assert [point.id for point in vector.points] == [str(dense.id)]
        result = await client.count(
            profile.collection,
            count_filter=models.Filter(
                must=[
                    owner,
                    equals("kind", "metadata"),
                    models.FieldCondition(
                        key="metadata.integer.year", range=models.Range(gte=2024)
                    ),
                ]
            ),
            exact=True,
        )
        assert result.count == 1
    finally:
        await index.remove(profile, tuple(point.id for point in (body, dense, metadata)))
        await client.close()
