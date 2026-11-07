"""Explicit opt-in synthetic primitive gate; no provider or product retrieval calls."""

from __future__ import annotations

import os
from dataclasses import replace
from uuid import uuid4

import pytest

if os.getenv("RUN_KNOWLEDGE_QDRANT_LIVE") != "1":
    pytest.skip("set RUN_KNOWLEDGE_QDRANT_LIVE=1", allow_module_level=True)

from dotenv import dotenv_values
from qdrant_client import AsyncQdrantClient, models

from src.modules.knowledge.integrations.qdrant import (
    QdrantIntegrationError,
    QdrantKnowledgeStore,
    generation_collection,
    generation_scope,
)
from tests.support.representations import complete_embeddings, fixture_manifest

pytestmark = [
    pytest.mark.compatibility,
    pytest.mark.qdrant_live,
    pytest.mark.skipif(
        os.getenv("RUN_KNOWLEDGE_QDRANT_LIVE") != "1",
        reason="live Qdrant is opt-in",
    ),
]


async def test_native_bm25_two_dense_immediate_search_and_scoped_delete(tmp_path, record_property):
    config = dotenv_values(".env")
    client = AsyncQdrantClient(
        url=config.get("QDRANT_URL") or "http://127.0.0.1:6333",
        api_key=config.get("QDRANT_API_KEY") or None,
    )
    store = QdrantKnowledgeStore(client)
    generation, other_generation = uuid4(), uuid4()
    candidates = [generation_collection(generation), generation_collection(other_generation)]
    owned: list[str] = []
    _, manifest = fixture_manifest(tmp_path / "one")
    _, other = fixture_manifest(tmp_path / "two")
    base = manifest.units[0].content_reference.knowledge_base_id
    document = manifest.units[0].content_reference.document_id
    try:
        assert not any([await client.collection_exists(name) for name in candidates])
        owned.extend(candidates)

        class InterruptedPreparation:
            def __init__(self, phase):
                self.phase = phase
                self.index_count = 0

            def __getattr__(self, name):
                return getattr(client, name)

            async def create_payload_index(self, *args, **kwargs):
                self.index_count += 1
                if self.phase == "indexes" and self.index_count == 3:
                    raise RuntimeError("synthetic interruption before third native index")
                return await client.create_payload_index(*args, **kwargs)

            async def update_collection(self, *args, **kwargs):
                if self.phase == "hnsw":
                    raise RuntimeError("synthetic interruption before native HNSW enable")
                return await client.update_collection(*args, **kwargs)

        for candidate, phase in ((generation, "indexes"), (other_generation, "hnsw")):
            with pytest.raises(QdrantIntegrationError):
                await QdrantKnowledgeStore(InterruptedPreparation(phase)).ensure_generation(
                    generation_id=candidate, profile=manifest.profile
                )
            interrupted = await client.get_collection(generation_collection(candidate))
            assert interrupted.config.hnsw_config.m == 0
            marker = interrupted.config.metadata["generation_preparation"]
            assert (
                marker["generation_id"] == str(candidate)
                and marker["profile_sha256"] == manifest.profile.sha256
            )
            assert len(marker["schema_sha256"]) == 64
            if phase == "indexes":
                assert len(interrupted.payload_schema) == 2
            # A fresh adapter proves restart recovery without volatile _profiles.
            await QdrantKnowledgeStore(client).ensure_generation(
                generation_id=candidate, profile=manifest.profile
            )
        store = QdrantKnowledgeStore(client)
        await store.ensure_generation(generation_id=generation, profile=manifest.profile)
        await store.ensure_generation(generation_id=other_generation, profile=manifest.profile)
        info = await client.get_collection(owned[0])
        params = info.payload_schema["search_text"].params
        assert params.scoring.type == models.TextScoringType.BM25
        assert params.min_token_len is None and params.max_token_len is None
        assert params.lowercase is None or params.lowercase is True
        assert params.ascii_folding is None or params.ascii_folding is False
        assert info.config.hnsw_config.m == 16
        for vector in info.config.params.vectors.values():
            assert vector.datatype in {None, models.Datatype.FLOAT32}
            assert vector.multivector_config is None and vector.quantization_config is None
        assert (
            info.payload_schema["search_text"].params.tokenizer == models.TokenizerType.MULTILINGUAL
        )
        coverage = await store.upsert_representations(
            manifest, complete_embeddings(manifest), generation_id=generation
        )
        assert len(coverage.indexed_representation_ids) == 2 and not coverage.failures
        await store.upsert_representations(
            other, complete_embeddings(other), generation_id=generation
        )
        await store.upsert_representations(
            manifest, complete_embeddings(manifest), generation_id=other_generation
        )
        scope = generation_scope(base, generation)
        # Retrieval authority and scoring corpus are independently scoped.
        lexical = await client.query_points(
            owned[0],
            query=models.TextQuery(text="胶合木"),
            using="search_text",
            query_filter=scope,
            search_params=models.SearchParams(idf=models.IdfCorpusParams(corpus=scope)),
            with_payload=True,
        )
        assert len(lexical.points) == 1 and lexical.points[0].score > 0
        assert lexical.points[0].payload["search_text"] == manifest.units[0].searchable_text
        assert lexical.points[0].payload["identifiers"] == ["E"]
        actual_recall = await store.recall(
            generation_id=generation,
            profile_sha256=manifest.profile.sha256,
            base_id=base,
            canonical_ids=(manifest.canonical_revision_id,),
            branch="lexical",
            query="胶合木",
            limit=50,
        )
        assert [point.representation_id for point in actual_recall] == [
            manifest.units[0].representation_id
        ]
        for slot, dimensions in (("text_dense", 2048), ("visual_dense", 2560)):
            result = await client.query_points(
                owned[0], query=[0.1] * dimensions, using=slot, query_filter=scope
            )
            assert len(result.points) == 1
        text_id = str(manifest.units[0].representation_id)
        complete = complete_embeddings(manifest)
        lexical_only = replace(
            complete,
            vectors={k: v for k, v in complete.vectors.items() if k != text_id},
            failures={text_id: "provider_unavailable"},
        )
        partial = await store.upsert_representations(
            manifest, lexical_only, generation_id=generation
        )
        assert partial.failures == {text_id: "provider_unavailable"}
        assert manifest.units[0].representation_id not in partial.indexed_representation_ids
        assert (
            await client.query_points(
                owned[0],
                query=models.TextQuery(text="胶合木"),
                using="search_text",
                query_filter=scope,
                search_params=models.SearchParams(idf=models.IdfCorpusParams(corpus=scope)),
            )
        ).points
        assert not (
            await client.query_points(
                owned[0], query=[0.1] * 2048, using="text_dense", query_filter=scope
            )
        ).points
        record_property("payload_only_bm25_after_dense_failure", True)
        wrong = generation_scope(uuid4(), generation)
        assert not (
            await client.query_points(
                owned[0],
                query=models.TextQuery(text="胶合木"),
                using="search_text",
                query_filter=wrong,
                search_params=models.SearchParams(idf=models.IdfCorpusParams(corpus=wrong)),
            )
        ).points
        await store.delete_document(base, document, generation_ids=(generation,))
        assert (await client.count(owned[0], count_filter=scope, exact=True)).count == 0
        assert (await client.count(owned[0], exact=True)).count == 2
        assert (await client.count(owned[1], exact=True)).count == 2
        await store.delete_document(base, document, generation_ids=(generation,))
        record_property("post_ack_search_without_optimizer_wait", True)
        record_property("owned_interrupted_preparation_restart_resumed", "missing_indexes_and_m0")
        record_property(
            "effective_text_defaults",
            "lowercase_true_ascii_false_unbounded_tokens_bm25_phrase_enabled",
        )
        record_property(
            "idf_statistics",
            "deletion may shift statistics until segment rebuild; retrieval filter is authority",
        )
        # A present incompatible index is refused even on an owned collection.
        await client.create_payload_index(
            owned[1],
            "search_text",
            field_schema=models.TextIndexParams(
                type=models.TextIndexType.TEXT,
                tokenizer=models.TokenizerType.MULTILINGUAL,
                scoring=True,
                min_token_len=128,
            ),
            wait=True,
        )
        with pytest.raises(QdrantIntegrationError):
            await QdrantKnowledgeStore(client).ensure_generation(
                generation_id=other_generation, profile=manifest.profile
            )
        assert (await client.get_collection(owned[1])).payload_schema[
            "search_text"
        ].params.min_token_len == 128
        # Foreign/unproven m=0 is never repaired just because vectors look right.
        assert await client.update_collection(
            owned[1], metadata={"foreign": True}, hnsw_config=models.HnswConfigDiff(m=0)
        )
        with pytest.raises(QdrantIntegrationError):
            await QdrantKnowledgeStore(client).ensure_generation(
                generation_id=other_generation, profile=manifest.profile
            )
        assert (await client.get_collection(owned[1])).config.hnsw_config.m == 0
        record_property("incompatible_present_index_and_foreign_marker_refused", True)
    finally:
        for name in owned:
            if await client.collection_exists(name):
                assert await client.delete_collection(name)
            assert not await client.collection_exists(name)
            record_property("cleaned_collection", name)
        await client.close()
