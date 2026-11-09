from __future__ import annotations

import asyncio
from dataclasses import replace
from types import SimpleNamespace
from uuid import uuid4

import pytest
from qdrant_client import models

from src.modules.knowledge.integrations.qdrant import (
    QdrantIntegrationError,
    QdrantKnowledgeStore,
    generation_collection,
)
from src.modules.knowledge.retrieval.profile import RepresentationProfile
from tests.support.representations import complete_embeddings, fixture_manifest


def profile():
    return RepresentationProfile(version="test", chunking_version="v1")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "text,category,lexical",
    [
        ("x" * 125000, "dense_payload_too_large", True),
        ("木" * 30000, "index_payload_too_large", False),
    ],
    ids=["dense-size", "lexical-size"],
)
async def test_oversize_point_is_attributed_without_losing_healthy_sibling(
    tmp_path,
    text,
    category,
    lexical,
):
    _, manifest = fixture_manifest(tmp_path, text=text)
    embeddings = complete_embeddings(manifest)
    client = Client()
    store = QdrantKnowledgeStore(client)
    generation = uuid4()
    await store.ensure_generation(generation_id=generation, profile=manifest.profile)
    coverage = await store.upsert_representations(manifest, embeddings, generation_id=generation)
    text_id, visual_id = (unit.representation_id for unit in manifest.units)
    assert coverage.failures == {str(text_id): category}
    assert coverage.indexed_representation_ids == (visual_id,)
    assert set(coverage.expected_representation_ids) == {text_id, visual_id}
    rows = [r for r in client.records.values() if r.payload["representation_id"] == str(text_id)]
    assert bool(rows) == lexical
    if lexical:
        assert rows[0].payload["search_text"] == text
        assert rows[0].vector == {}
    assert (
        await store.verify_representations(manifest, embeddings, generation_id=generation)
        == coverage
    )


class Client:
    def __init__(self):
        self.created = None
        self.indexes = {}
        self.events = []
        self.records = {}
        self.max_active = 0
        self.active = 0
        self.write_counts = []
        self.hnsw_m = 0

    async def collection_exists(self, name):
        return self.created is not None

    async def create_collection(self, **kwargs):
        self.created = kwargs
        self.events.append("create")

    async def create_payload_index(self, collection_name, field_name, field_schema, **kwargs):
        self.indexes[field_name] = field_schema
        self.events.append(field_name)
        return SimpleNamespace(status=models.UpdateStatus.COMPLETED)

    async def update_collection(self, **kwargs):
        self.events.append("hnsw")
        self.hnsw_m = kwargs["hnsw_config"].m
        return True

    async def get_collection(self, name):
        return SimpleNamespace(
            config=SimpleNamespace(
                params=SimpleNamespace(
                    vectors=self.created["vectors_config"],
                    sparse_vectors=None,
                ),
                hnsw_config=SimpleNamespace(m=self.hnsw_m, payload_m=None),
                quantization_config=None,
                metadata=self.created.get("metadata"),
            ),
            payload_schema={
                key: SimpleNamespace(
                    data_type=value if isinstance(value, models.PayloadSchemaType) else value.type,
                    params=None if isinstance(value, models.PayloadSchemaType) else value,
                )
                for key, value in self.indexes.items()
            },
        )

    async def upsert(self, name, points, *, wait):
        import asyncio

        assert wait is True
        self.active += 1
        self.max_active = max(self.active, self.max_active)
        await asyncio.sleep(0)
        self.write_counts.append(len(points))
        for point in points:
            self.records[str(point.id)] = SimpleNamespace(
                id=point.id, vector=point.vector, payload=point.payload
            )
        self.active -= 1
        return SimpleNamespace(status=models.UpdateStatus.COMPLETED)

    async def retrieve(self, name, ids, **kwargs):
        return [self.records[str(i)] for i in ids if str(i) in self.records]

    async def scroll(self, name, *, scroll_filter, limit, **kwargs):
        scope = {
            condition.key: condition.match.value
            for condition in scroll_filter.must
            if isinstance(condition, models.FieldCondition)
        }
        assert {
            "knowledge_base_id",
            "document_id",
            "generation_id",
            "profile_sha256",
            "canonical_revision_id",
            "effective",
        } == set(scope)
        ids = next(
            condition.has_id
            for condition in scroll_filter.must
            if isinstance(condition, models.HasIdCondition)
        )
        rows = await self.retrieve(name, ids)
        return [
            row for row in rows if all(row.payload[key] == value for key, value in scope.items())
        ][:limit], None


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "version,accepted",
    [("1.20.0", True), ("1.19.9", False), ("invalid", False), ("1.20.0-beta", False)],
)
async def test_readonly_server_capability_does_not_create_a_collection(version, accepted):
    client = Client()

    async def info():
        return models.VersionInfo(title="qdrant", version=version)

    client.info = info
    adapter = QdrantKnowledgeStore(client)
    if accepted:
        await adapter.verify_server_capability()
    else:
        with pytest.raises(QdrantIntegrationError):
            await adapter.verify_server_capability()
    assert client.created is None
    assert client.events == []


@pytest.mark.asyncio
async def test_named_spaces_2048_2560():
    client = Client()
    store = QdrantKnowledgeStore(client)
    generation = uuid4()
    await store.ensure_generation(generation_id=generation, profile=profile())
    assert client.created["collection_name"] == generation_collection(generation)
    vectors = client.created["vectors_config"]
    assert {k: v.size for k, v in vectors.items()} == {"text_dense": 2048, "visual_dense": 2560}
    assert all(v.distance == models.Distance.COSINE for v in vectors.values())
    assert "sparse_vectors_config" not in client.created


@pytest.mark.asyncio
async def test_multilingual_scoring_and_exact_indexes():
    client = Client()
    await QdrantKnowledgeStore(client).ensure_generation(generation_id=uuid4(), profile=profile())
    text = client.indexes["search_text"]
    assert text.tokenizer == models.TokenizerType.MULTILINGUAL
    assert text.scoring is not None
    assert client.indexes["knowledge_base_id"].is_tenant is True
    assert {
        "generation_id",
        "canonical_revision_id",
        "source_revision_id",
        "profile_sha256",
        "document_id",
        "entity_id",
        "parent_entity_id",
        "representation_id",
        "representation_kind",
        "entity_kind",
        "effective",
        "physical_page",
        "printed_label",
        "identifiers",
    } <= set(client.indexes)
    assert client.events[-1] == "hnsw"


@pytest.mark.asyncio
async def test_wrong_schema_refused():
    client = Client()
    store = QdrantKnowledgeStore(client)
    generation = uuid4()
    await store.ensure_generation(generation_id=generation, profile=profile())
    client.created["vectors_config"]["text_dense"] = models.VectorParams(size=8, distance="Cosine")
    with pytest.raises(QdrantIntegrationError):
        await store.ensure_generation(generation_id=generation, profile=profile())


@pytest.mark.asyncio
@pytest.mark.parametrize("missing_indexes", [False, True])
@pytest.mark.parametrize(
    "update",
    [
        {"min_token_len": 128},
        {"max_token_len": 1},
        {"lowercase": False},
        {"ascii_folding": True},
        {"scoring": False},
        {"nested": "paragraphs"},
        {"enable_hnsw": False},
    ],
)
async def test_incompatible_present_text_settings_refused_without_repair(update, missing_indexes):
    client = Client()
    generation = uuid4()
    await QdrantKnowledgeStore(client).ensure_generation(
        generation_id=generation, profile=profile()
    )
    client.indexes["search_text"] = client.indexes["search_text"].model_copy(update=update)
    if missing_indexes:
        del client.indexes["document_id"]
        client.hnsw_m = 0
    events = list(client.events)
    with pytest.raises(QdrantIntegrationError):
        await QdrantKnowledgeStore(client).ensure_generation(
            generation_id=generation, profile=profile()
        )
    assert client.events == events


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "update",
    [
        {"datatype": models.Datatype.FLOAT16},
        {
            "multivector_config": models.MultiVectorConfig(
                comparator=models.MultiVectorComparator.MAX_SIM
            )
        },
        {"hnsw_config": models.HnswConfigDiff(m=0)},
    ],
)
async def test_incompatible_dense_representation_refused(update):
    client = Client()
    generation = uuid4()
    await QdrantKnowledgeStore(client).ensure_generation(
        generation_id=generation, profile=profile()
    )
    client.created["vectors_config"]["text_dense"] = client.created["vectors_config"][
        "text_dense"
    ].model_copy(update=update)
    with pytest.raises(QdrantIntegrationError):
        await QdrantKnowledgeStore(client).ensure_generation(
            generation_id=generation, profile=profile()
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("interruption", ["indexes", "hnsw"])
async def test_owned_interrupted_preparation_resumes_after_new_store(interruption):
    class InterruptedClient(Client):
        interrupted = True

        async def create_payload_index(self, *args, **kwargs):
            if self.interrupted and interruption == "indexes" and len(self.indexes) == 2:
                raise RuntimeError("synthetic interruption before third index")
            return await super().create_payload_index(*args, **kwargs)

        async def update_collection(self, **kwargs):
            if self.interrupted and interruption == "hnsw":
                raise RuntimeError("synthetic interruption before HNSW enable")
            return await super().update_collection(**kwargs)

    client = InterruptedClient()
    generation = uuid4()
    with pytest.raises(QdrantIntegrationError):
        await QdrantKnowledgeStore(client).ensure_generation(
            generation_id=generation, profile=profile()
        )
    assert client.hnsw_m == 0
    index_events = list(client.events[1:])
    client.interrupted = False
    await QdrantKnowledgeStore(client).ensure_generation(
        generation_id=generation, profile=profile()
    )
    assert client.hnsw_m == 16
    assert client.events.count("create") == 1
    assert all(client.events.count(field) == 1 for field in index_events)
    assert client.created["metadata"]["generation_preparation"]["generation_id"] == str(generation)


@pytest.mark.asyncio
@pytest.mark.parametrize("marker", [None, {"generation_preparation": {"generation_id": "foreign"}}])
async def test_unproven_interrupted_m0_refused_without_mutation(marker):
    client = Client()
    generation = uuid4()
    await QdrantKnowledgeStore(client).ensure_generation(
        generation_id=generation, profile=profile()
    )
    client.hnsw_m = 0
    client.created["metadata"] = marker
    events = list(client.events)
    with pytest.raises(QdrantIntegrationError):
        await QdrantKnowledgeStore(client).ensure_generation(
            generation_id=generation, profile=profile()
        )
    assert client.events == events and client.hnsw_m == 0


@pytest.mark.asyncio
async def test_official_semantically_equivalent_defaults_are_normalized():
    client = Client()
    generation = uuid4()
    await QdrantKnowledgeStore(client).ensure_generation(
        generation_id=generation, profile=profile()
    )
    client.indexes["search_text"] = client.indexes["search_text"].model_copy(
        update={
            "lowercase": True,
            "ascii_folding": False,
            "phrase_matching": True,
            "scoring": models.TextScoringParams(type=models.TextScoringType.BM25),
        }
    )
    for key, value in client.created["vectors_config"].items():
        client.created["vectors_config"][key] = value.model_copy(
            update={"datatype": models.Datatype.FLOAT32}
        )
    await QdrantKnowledgeStore(client).ensure_generation(
        generation_id=generation, profile=profile()
    )


@pytest.mark.asyncio
async def test_reuses_only_exact_published_payload_and_dense_slots(tmp_path):
    _, manifest = fixture_manifest(tmp_path)
    batch = complete_embeddings(manifest)
    client = Client()
    store = QdrantKnowledgeStore(client)
    generation = uuid4()
    await store.ensure_generation(generation_id=generation, profile=manifest.profile)
    await store.upsert_representations(manifest, batch, generation_id=generation)

    restored = await store.read_reusable_embeddings(manifest, generation_id=generation)
    assert restored == replace(batch, observations=())
    next(iter(client.records.values())).payload["input_sha256"] = "f" * 64
    assert await store.read_reusable_embeddings(manifest, generation_id=generation) is None


@pytest.mark.asyncio
async def test_deterministic_points_and_partial_visual_failure_not_complete(tmp_path):
    _, manifest = fixture_manifest(tmp_path)
    batch = complete_embeddings(manifest)
    visual = str(manifest.units[1].representation_id)
    batch = replace(
        batch,
        vectors={k: v for k, v in batch.vectors.items() if k != visual},
        failures={visual: "provider_unavailable"},
    )
    client = Client()
    store = QdrantKnowledgeStore(client)
    generation = uuid4()
    await store.ensure_generation(generation_id=generation, profile=manifest.profile)
    coverage = await store.upsert_representations(manifest, batch, generation_id=generation)
    assert coverage.indexed_representation_ids == (manifest.units[0].representation_id,)
    assert coverage.failures == {visual: "provider_unavailable"}
    ids = set(client.records)
    await store.upsert_representations(manifest, batch, generation_id=generation)
    assert set(client.records) == ids
    writes = len(client.write_counts)
    assert await store.verify_representations(manifest, batch, generation_id=generation) == coverage
    assert len(client.write_counts) == writes


@pytest.mark.asyncio
async def test_text_embedding_failure_keeps_complete_lexical_payload(tmp_path):
    _, manifest = fixture_manifest(tmp_path)
    batch = complete_embeddings(manifest)
    text_id = str(manifest.units[0].representation_id)
    batch = replace(
        batch,
        vectors={k: v for k, v in batch.vectors.items() if k != text_id},
        failures={text_id: "provider_unavailable"},
    )
    client = Client()
    store = QdrantKnowledgeStore(client)
    generation = uuid4()
    await store.ensure_generation(generation_id=generation, profile=manifest.profile)
    coverage = await store.upsert_representations(manifest, batch, generation_id=generation)
    lexical = [
        row for row in client.records.values() if row.payload["representation_id"] == text_id
    ]
    assert len(lexical) == 1
    assert (
        lexical[0].vector == {}
        and lexical[0].payload["search_text"] == manifest.units[0].searchable_text
    )
    assert coverage.failures == {text_id: "provider_unavailable"}
    assert manifest.units[0].representation_id not in coverage.indexed_representation_ids


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "corruption,reason",
    [
        ("missing", "point_missing"),
        ("slot", "vector_slot_mismatch"),
        ("scope", "point_payload_mismatch"),
        ("hash", "point_payload_mismatch"),
        ("zero", "vector_invalid"),
        ("nonfinite", "vector_invalid"),
        ("dimension", "vector_invalid"),
    ],
)
async def test_ack_verifies_actual_id_slot_scope_and_hash(tmp_path, corruption, reason):
    _, manifest = fixture_manifest(tmp_path)
    batch = complete_embeddings(manifest)
    client = Client()
    store = QdrantKnowledgeStore(client)
    generation = uuid4()
    await store.ensure_generation(generation_id=generation, profile=manifest.profile)
    await store.upsert_representations(manifest, batch, generation_id=generation)
    key = next(iter(client.records))
    row = client.records[key]
    representation = row.payload["representation_id"]
    if corruption == "missing":
        del client.records[key]
    elif corruption == "slot":
        row.vector = {"visual_dense": [0.1] * 2560}
    elif corruption in {"zero", "nonfinite", "dimension"}:
        row.vector = {
            "text_dense": [0.0] * 2048
            if corruption == "zero"
            else [float("nan")] * 2048
            if corruption == "nonfinite"
            else [0.1]
        }
    else:
        row.payload = dict(row.payload)
        row.payload["knowledge_base_id" if corruption == "scope" else "input_sha256"] = str(uuid4())
    coverage = await store.verify_representations(manifest, batch, generation_id=generation)
    assert coverage.failures == {representation: reason}


@pytest.mark.asyncio
@pytest.mark.parametrize("bad", ["scope", "input", "dim", "nan", "zero"])
async def test_unbound_or_invalid_vectors_fail_before_write(tmp_path, bad):
    _, manifest = fixture_manifest(tmp_path)
    batch = complete_embeddings(manifest)
    key = str(manifest.units[0].representation_id)
    if bad == "scope":
        batch = replace(batch, canonical_revision_id=uuid4())
    elif bad == "input":
        batch = replace(batch, input_sha256={})
    else:
        vector = (
            (0.1,) if bad == "dim" else (float("nan"),) * 2048 if bad == "nan" else (0.0,) * 2048
        )
        batch = replace(batch, vectors=batch.vectors | {key: vector})
    client = Client()
    store = QdrantKnowledgeStore(client)
    generation = uuid4()
    await store.ensure_generation(generation_id=generation, profile=manifest.profile)
    with pytest.raises(ValueError):
        await store.upsert_representations(manifest, batch, generation_id=generation)
    assert client.write_counts == []


@pytest.mark.asyncio
async def test_manifest_payload_cannot_change_after_embedding(tmp_path):
    _, manifest = fixture_manifest(tmp_path)
    batch = complete_embeddings(manifest)
    changed = manifest.units[0].model_copy(update={"searchable_text": "unverified changed body"})
    manifest = manifest.model_copy(update={"units": (changed, *manifest.units[1:])})
    client = Client()
    store = QdrantKnowledgeStore(client)
    generation = uuid4()
    await store.ensure_generation(generation_id=generation, profile=manifest.profile)
    with pytest.raises(ValueError):
        await store.upsert_representations(manifest, batch, generation_id=generation)
    assert client.write_counts == []


@pytest.mark.asyncio
async def test_payload_projects_only_allowlisted_metadata_and_complete_text(tmp_path):
    _, manifest = fixture_manifest(tmp_path)
    original = manifest.units[0]
    unit = original.model_copy(
        update={
            "exact_fields": {
                "identifiers": ("E",),
                "raw_block": ("private-provider-metadata",),
                "secret": ("private-provider-metadata",),
            }
        }
    )
    manifest = manifest.model_copy(update={"units": (unit, *manifest.units[1:])})
    client = Client()
    store = QdrantKnowledgeStore(client)
    generation = uuid4()
    await store.ensure_generation(generation_id=generation, profile=manifest.profile)
    await store.upsert_representations(
        manifest, complete_embeddings(manifest), generation_id=generation
    )
    row = next(
        r
        for r in client.records.values()
        if r.payload["representation_id"] == str(unit.representation_id)
    )
    assert row.payload["search_text"] == unit.searchable_text
    assert row.payload["identifiers"] == ["E"]
    assert "private-provider-metadata" not in repr(row.payload)
    assert "raw_block" not in row.payload and "secret" not in row.payload


@pytest.mark.asyncio
async def test_point_batches_have_at_most_64_points_and_two_writers(tmp_path):
    _, manifest = fixture_manifest(tmp_path)
    original = manifest.units[0]
    manifest = manifest.model_copy(
        update={
            "units": tuple(
                original.model_copy(update={"representation_id": uuid4()}) for _ in range(130)
            )
        }
    )
    client = Client()
    store = QdrantKnowledgeStore(client)
    generation = uuid4()
    await store.ensure_generation(generation_id=generation, profile=manifest.profile)
    coverage = await store.upsert_representations(
        manifest, complete_embeddings(manifest), generation_id=generation
    )
    assert len(coverage.indexed_representation_ids) == 130
    assert max(client.write_counts) == 64 and client.max_active == 2


@pytest.mark.asyncio
async def test_write_limit_is_shared_across_concurrent_generation_jobs(tmp_path):
    class MultiCollectionClient(Client):
        def __init__(self):
            super().__init__()
            self.collections = {}

        async def collection_exists(self, name):
            return name in self.collections

        async def create_collection(self, **kwargs):
            collection = Client()
            self.collections[kwargs["collection_name"]] = collection
            await collection.create_collection(**kwargs)

        async def create_payload_index(self, name, field, **kwargs):
            return await self.collections[name].create_payload_index(name, field, **kwargs)

        async def get_collection(self, name):
            return await self.collections[name].get_collection(name)

        async def update_collection(self, **kwargs):
            return await self.collections[kwargs["collection_name"]].update_collection(**kwargs)

    _, manifest = fixture_manifest(tmp_path)
    original = manifest.units[0]
    manifest = manifest.model_copy(
        update={
            "units": tuple(
                original.model_copy(update={"representation_id": uuid4()}) for _ in range(130)
            )
        }
    )
    client = MultiCollectionClient()
    store = QdrantKnowledgeStore(client)
    generations = (uuid4(), uuid4())
    for generation in generations:
        await store.ensure_generation(generation_id=generation, profile=manifest.profile)
    results = await asyncio.gather(
        *(
            store.upsert_representations(
                manifest, complete_embeddings(manifest), generation_id=generation
            )
            for generation in generations
        )
    )
    assert all(len(result.indexed_representation_ids) == 130 for result in results)
    assert client.max_active == 2
    assert len(client.records) == 260


@pytest.mark.asyncio
async def test_delete_and_zero_verification_have_exact_tenant_and_generation_filters(tmp_path):
    class ScopedClient(Client):
        def __init__(self):
            super().__init__()
            self.deleted, self.counted = [], []
            self.remaining = 0

        async def delete(self, name, selector, *, wait):
            assert wait
            self.deleted.append((name, selector.filter))
            return SimpleNamespace(status=models.UpdateStatus.COMPLETED)

        async def count(self, name, *, count_filter, exact):
            assert exact
            self.counted.append((name, count_filter))
            return SimpleNamespace(count=self.remaining)

    client = ScopedClient()
    store = QdrantKnowledgeStore(client)
    generation, base, document = uuid4(), uuid4(), uuid4()
    await store.ensure_generation(generation_id=generation, profile=profile())
    await store.delete_document(base, document, generation_ids=(generation,))
    await store.delete_base(base, generation_ids=(generation,))
    assert client.deleted == client.counted
    filters = [
        {condition.key: condition.match.value for condition in scope.must}
        for _, scope in client.deleted
    ]
    assert filters == [
        {
            "knowledge_base_id": str(base),
            "generation_id": str(generation),
            "document_id": str(document),
        },
        {"knowledge_base_id": str(base), "generation_id": str(generation)},
    ]
    assert all(name == generation_collection(generation) for name, _ in client.deleted)
    with pytest.raises(TypeError):
        await store.delete_document(base, document)
    client.remaining = 1
    with pytest.raises(QdrantIntegrationError):
        await store.delete_document(base, document, generation_ids=(generation,))


@pytest.mark.asyncio
@pytest.mark.parametrize("cancel_caller", [False, True, "repeat"])
async def test_all_writers_cancel_and_drain_before_return(tmp_path, cancel_caller):
    _, manifest = fixture_manifest(tmp_path)
    original = manifest.units[0]
    manifest = manifest.model_copy(
        update={
            "units": tuple(
                original.model_copy(update={"representation_id": uuid4()}) for _ in range(130)
            )
        }
    )
    sibling_started = asyncio.Event()
    fail_first = asyncio.Event()
    sibling_cancelled = asyncio.Event()
    finish_cleanup = asyncio.Event()
    caller_returned = asyncio.Event()
    late_batch_sizes = []

    class FailingClient(Client):
        calls = 0

        async def upsert(self, name, points, *, wait):
            self.calls += 1
            if caller_returned.is_set():
                late_batch_sizes.append(len(points))
            if self.calls == 1:
                await fail_first.wait()
                raise RuntimeError("synthetic write failure")
            sibling_started.set()
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                sibling_cancelled.set()
                await finish_cleanup.wait()
                raise

    client = FailingClient()
    store = QdrantKnowledgeStore(client)
    generation = uuid4()
    await store.ensure_generation(generation_id=generation, profile=manifest.profile)

    async def call():
        try:
            return await store.upsert_representations(
                manifest, complete_embeddings(manifest), generation_id=generation
            )
        finally:
            caller_returned.set()

    task = asyncio.create_task(call())
    try:
        await asyncio.wait_for(sibling_started.wait(), timeout=1)
        if cancel_caller:
            task.cancel()
        else:
            fail_first.set()
        await asyncio.wait_for(sibling_cancelled.wait(), timeout=1)
        assert not task.done(), "adapter returned before sibling cleanup finished"
        if cancel_caller == "repeat":
            task.cancel()
            await asyncio.sleep(0)
            assert not task.done(), "repeated caller cancellation bypassed writer drain"
        finish_cleanup.set()
        with pytest.raises(asyncio.CancelledError if cancel_caller else QdrantIntegrationError):
            await task
        await asyncio.sleep(0)
        assert client.calls == 2 and late_batch_sizes == []
    finally:
        fail_first.set()
        finish_cleanup.set()
        if not task.done():
            task.cancel()
        await asyncio.gather(task, return_exceptions=True)
