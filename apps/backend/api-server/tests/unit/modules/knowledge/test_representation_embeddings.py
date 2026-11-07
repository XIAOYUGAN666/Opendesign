from __future__ import annotations

from dataclasses import replace
from uuid import uuid4

import pytest

from src.modules.knowledge.artifacts.store import ArtifactIds
from src.modules.knowledge.composition import EmbeddingBatch, ProviderObservation
from src.modules.knowledge.ingestion.stages.embed import EmbeddingRecoveryCache, EmbeddingStage
from tests.support.representations import fixture_manifest


async def allow_request():
    """Task-owned stand-in for a current operation in isolated artifact tests."""


@pytest.mark.asyncio
async def test_pure_image_uses_no_text_embedding_request(tmp_path):
    store, original = fixture_manifest(tmp_path)
    manifest = original.model_copy(update={"units": original.units[1:]})
    provider = Provider()
    result = await EmbeddingStage(provider, store, EmbeddingRecoveryCache(store)).embed(
        uuid4(), "pure_image", manifest, guard=allow_request
    )
    assert [call[0] for call in provider.calls] == ["visual"]
    assert provider.calls[0][1][0].text is None
    assert set(result.batch.failures) == {str(manifest.units[0].representation_id)}


class Provider:
    def __init__(self):
        self.calls = []

    async def embed_text(self, items, *, query, guard=None):
        self.calls.append(("text", items, query))
        return EmbeddingBatch(
            {i.id: (0.1,) * 2048 for i in items}, {}, (ProviderObservation("text-embedding-v4", 1),)
        )

    async def embed_visual(self, items, *, query, guard=None):
        self.calls.append(("visual", items, query))
        return EmbeddingBatch(
            {},
            {i.id: "provider_unavailable" for i in items},
            (ProviderObservation("qwen3-vl-embedding", 1),),
        )


@pytest.mark.asyncio
async def test_operation_guard_stops_visual_after_text_changed_attempt(tmp_path):
    store, manifest = fixture_manifest(tmp_path)
    active = True
    provider = Provider()
    text = provider.embed_text

    async def stop_after_text(*args, **kwargs):
        nonlocal active
        result = await text(*args, **kwargs)
        active = False
        return result

    provider.embed_text = stop_after_text

    async def guard():
        if not active:
            raise RuntimeError("operation stopped")

    with pytest.raises(RuntimeError, match="operation stopped"):
        await EmbeddingStage(provider, store, EmbeddingRecoveryCache(store)).embed(
            uuid4(), "guarded", manifest, guard=guard
        )
    assert [call[0] for call in provider.calls] == ["text"]


@pytest.mark.asyncio
async def test_exact_provider_input_partial_visual_and_cache_recovery(tmp_path):
    store, manifest = fixture_manifest(tmp_path)
    provider = Provider()
    cache = EmbeddingRecoveryCache(store)
    stage = EmbeddingStage(provider, store, cache)
    result = await stage.embed(uuid4(), "representations", manifest, guard=allow_request)
    assert provider.calls[0][1][0].text == manifest.units[0].searchable_text
    visual = provider.calls[1][1][0]
    assert (
        visual.text is None
        and visual.mime_type == "image/png"
        and visual.image.startswith(b"\x89PNG")
    )
    assert all(query is False for _, _, query in provider.calls)
    assert [o.model for o in result.batch.observations] == [
        "text-embedding-v4",
        "qwen3-vl-embedding",
    ]
    assert result.batch.failures == {
        str(manifest.units[1].representation_id): "provider_unavailable"
    }
    retry = await stage.embed(
        result.cache_record.operation_id,
        "representations",
        manifest,
        cached=result.cache_record,
        guard=allow_request,
    )
    assert retry.reused and len(provider.calls) == 2 and retry.batch == result.batch


@pytest.mark.asyncio
async def test_tampered_recovery_cache_fails_before_provider(tmp_path):
    store, manifest = fixture_manifest(tmp_path)
    provider = Provider()
    stage = EmbeddingStage(provider, store, EmbeddingRecoveryCache(store))
    result = await stage.embed(uuid4(), "representations", manifest, guard=allow_request)
    path = (
        store.root
        / "staging"
        / str(result.cache_record.operation_id)
        / "embedding-batches"
        / "representations.json"
    )
    path.write_bytes(path.read_bytes().replace(b"0.1", b"0.2", 1))
    with pytest.raises(ValueError, match="integrity"):
        await stage.embed(
            result.cache_record.operation_id,
            "representations",
            manifest,
            cached=result.cache_record,
            guard=allow_request,
        )
    assert len(provider.calls) == 2


@pytest.mark.asyncio
async def test_corrupt_complete_input_fails_before_provider(tmp_path):
    store, manifest = fixture_manifest(tmp_path)
    ref = manifest.units[0].content_reference
    path = (
        store.version_root(ArtifactIds(ref.knowledge_base_id, ref.document_id, ref.version_id))
        / ref.relative_path
    )
    path.chmod(0o600)
    path.write_bytes(b"tampered")
    provider = Provider()
    with pytest.raises((ValueError, RuntimeError)):
        await EmbeddingStage(provider, store, EmbeddingRecoveryCache(store)).embed(
            uuid4(), "representations", manifest, guard=allow_request
        )
    assert provider.calls == []


@pytest.mark.asyncio
async def test_cache_operation_and_manifest_binding_and_exact_clear(tmp_path):
    store, manifest = fixture_manifest(tmp_path)
    provider = Provider()
    cache = EmbeddingRecoveryCache(store)
    stage = EmbeddingStage(provider, store, cache)
    operation = uuid4()
    result = await stage.embed(
        operation, "partition_0001_attempt_0001", manifest, guard=allow_request
    )
    with pytest.raises(ValueError, match="already exists"):
        await stage.embed(operation, "partition_0001_attempt_0001", manifest, guard=allow_request)
    assert len(provider.calls) == 2
    cache_bytes = (
        store.root
        / "staging"
        / str(operation)
        / "embedding-batches"
        / "partition_0001_attempt_0001.json"
    ).read_bytes()
    assert manifest.units[0].searchable_text.encode() not in cache_bytes
    with pytest.raises(ValueError, match="operation"):
        await stage.embed(
            uuid4(),
            "partition_0001_attempt_0001",
            manifest,
            cached=result.cache_record,
            guard=allow_request,
        )
    changed = manifest.model_copy(update={"source_revision_id": uuid4()})
    with pytest.raises(ValueError, match="scope"):
        cache.load(result.cache_record, changed)
    with pytest.raises(ValueError, match="integrity"):
        cache.write(
            operation,
            "partition_0001_attempt_0001",
            manifest,
            replace(result.batch, observations=()),
        )
    assert (
        store.root
        / "staging"
        / str(operation)
        / "embedding-batches"
        / "partition_0001_attempt_0001.json"
    ).read_bytes() == cache_bytes
    cache.clear(result.cache_record)
    cache.clear(result.cache_record)
    assert not (
        store.root
        / "staging"
        / str(operation)
        / "embedding-batches"
        / "partition_0001_attempt_0001.json"
    ).exists()


@pytest.mark.asyncio
async def test_cache_rejects_linked_operation_directory(tmp_path):
    import asyncio
    import os
    import subprocess

    store, manifest = fixture_manifest(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    operation = uuid4()
    target = store.root / "staging" / str(operation)
    if os.name == "nt":
        linked = await asyncio.to_thread(
            subprocess.run,
            ["cmd", "/c", "mklink", "/J", str(target), str(outside)],
            capture_output=True,
            check=False,
        )
        if linked.returncode:
            pytest.skip("junction creation unavailable")
    else:
        target.symlink_to(outside, target_is_directory=True)
    provider = Provider()
    try:
        with pytest.raises(RuntimeError, match="links"):
            await EmbeddingStage(provider, store, EmbeddingRecoveryCache(store)).embed(
                operation, "partition", manifest, guard=allow_request
            )
        assert provider.calls == []
        assert list(outside.iterdir()) == []
    finally:
        if os.name == "nt":
            os.rmdir(target)
        else:
            target.unlink()
