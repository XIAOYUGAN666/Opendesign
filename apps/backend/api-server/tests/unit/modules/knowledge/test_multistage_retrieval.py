from types import SimpleNamespace
from uuid import uuid4

import pytest
from qdrant_client import models

from src.modules.knowledge.composition import EmbeddingBatch
from src.modules.knowledge.integrations.qdrant import QdrantKnowledgeStore
from src.modules.knowledge.retrieval.contracts import PageLocation
from src.modules.knowledge.retrieval.coordinator import _representation_bodies, _rerank_excerpt
from src.modules.knowledge.retrieval.profile import (
    production_representation_profile,
    text_embedding_token_bound,
)
from src.modules.knowledge.retrieval.query_embeddings import query_vectors
from src.modules.knowledge.retrieval.read_contracts import SearchQuery, SearchRequest
from tests.unit.modules.knowledge.test_canonical_representation import body


def test_rerank_window_preserves_the_matching_section_of_an_oversized_table():
    original = "没有命中的表格数据。" * 1200 + "使用环境对胶粘剂有要求。"
    query = SearchQuery(text="使用环境允许哪些胶粘剂")
    result = _rerank_excerpt(original, query)
    assert "使用环境对胶粘剂有要求" in result
    assert text_embedding_token_bound(result) <= 4000
    assert _rerank_excerpt("M / W <= f_m", query) == "M / W <= f_m"


@pytest.mark.asyncio
async def test_bm25_uses_full_bounded_chunk_not_excerpt():
    base, generation, canonical = uuid4(), uuid4(), uuid4()
    calls = []

    class Client:
        async def query_points(self, collection_name, **kwargs):
            calls.append((collection_name, kwargs))
            return SimpleNamespace(points=[])

    result = await QdrantKnowledgeStore(Client()).recall(
        generation_id=generation,
        profile_sha256="1" * 64,
        base_id=base,
        canonical_ids=(canonical,),
        branch="lexical",
        query="胶合木 计算",
        location=PageLocation(kind="page", physical_page=24),
        limit=50,
    )
    assert not result
    _, params = calls[0]
    assert params["using"] == "search_text"
    assert params["query"] == models.TextQuery(text="胶合木 计算")
    corpus = {
        condition.key: condition.match for condition in params["search_params"].idf.corpus.must
    }
    filters = {condition.key: condition.match for condition in params["query_filter"].must}
    assert corpus == {key: match for key, match in filters.items() if key != "physical_page"}
    assert filters["physical_page"].value == 24
    assert filters["canonical_revision_id"].any == [str(canonical)]
    assert filters["knowledge_base_id"].value == str(base)
    assert params["with_vectors"] is False


def test_page_score_not_copied_to_all_blocks():
    def image(caption):
        source = body()
        return source.model_copy(
            update={
                "block": source.block.model_copy(
                    update={"type": "image", "captions": (caption,), "text": None}
                ),
            }
        )

    unrelated, target = image("住宅"), image("办公楼")
    page = SimpleNamespace(
        representation_kind="page_visual",
        canonical_block_ids=(unrelated.block.block_id, target.block.block_id),
    )
    document = SimpleNamespace(bodies=(unrelated, target))
    assert _representation_bodies(document, page, SearchQuery(text="查看这页办公楼的建筑外观")) == (
        target,
    )


@pytest.mark.asyncio
async def test_image_query_uses_visual_encoder():
    profile = production_representation_profile()
    png = b"synthetic authorized image"
    observed = []

    class Provider:
        async def embed_text(self, items, *, query):
            pytest.fail("image-only input must not go to text encoder")

        async def embed_visual(self, items, *, query):
            assert query
            observed.extend(items)
            return EmbeddingBatch({items[0].id: (0.1,) * profile.visual_dimensions}, {})

    request = SearchRequest.model_validate(
        {
            "correlation": {
                "threadId": "test-thread",
                "runId": "test-run",
                "taskToolCallId": "test-task",
            },
            "queries": [{}],
            "image": {
                "attachmentId": str(uuid4()),
                "scope": {
                    "workspaceId": str(uuid4()),
                    "workspaceBindingVersion": 1,
                    "threadId": str(uuid4()),
                },
            },
        }
    )
    (result,) = await query_vectors(Provider(), request, 0, profile, ("image/png", png))
    assert result.branch == "visual_dense" and result.failure is None
    assert observed[0].image == png and observed[0].mime_type == "image/png"
