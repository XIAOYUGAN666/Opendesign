"""Cloud embeddings of verified representations, with operation-owned recovery files."""

from __future__ import annotations

import asyncio
import hashlib
import os
import re
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID, uuid4

from pydantic import Field

from src.modules.knowledge.artifacts.manifest import PrivateArtifactModel
from src.modules.knowledge.artifacts.store import (
    ArtifactStore,
    _filesystem_path,
    _require_private_regular_file,
)
from src.modules.knowledge.composition import (
    EmbeddingBatch,
    EmbeddingInput,
    EmbeddingPort,
    ProviderObservation,
    RequestGuard,
    validate_representation_embeddings,
)
from src.modules.knowledge.representation.builder import representation_input_sha256
from src.modules.knowledge.representation.canonical import _reference
from src.modules.knowledge.representation.types import RepresentationManifest

_CACHE_NAME = re.compile(r"^[a-zA-Z0-9_-]{1,80}$")
_MAX_CACHE_BYTES = 8_000_000
_MAX_INPUT_BYTES = 8_000_000


class EmbeddingCacheRecord(PrivateArtifactModel):
    operation_id: UUID
    batch_name: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,80}$")
    size_bytes: int = Field(gt=0, le=_MAX_CACHE_BYTES)
    content_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class _CacheEnvelope(PrivateArtifactModel):
    operation_id: UUID
    batch_name: str
    manifest_sha256: str
    batch: EmbeddingBatch = Field(repr=False)


class EmbeddingRecoveryCache:
    def __init__(self, store: ArtifactStore) -> None:
        self.store = store

    def _path(self, operation_id: UUID, batch_name: str) -> Path:
        if not isinstance(operation_id, UUID) or not _CACHE_NAME.fullmatch(batch_name):
            raise ValueError("invalid embedding operation identity")
        path = (
            self.store.root
            / "staging"
            / str(operation_id)
            / "embedding-batches"
            / f"{batch_name}.json"
        )
        self.store._guard_owned_path(path)
        return path

    def require_unused(self, operation_id: UUID, batch_name: str) -> None:
        path = self._path(operation_id, batch_name)
        if _filesystem_path(path).exists():
            raise ValueError(
                "embedding cache name already exists; trusted record or fresh reserved attempt required"
            )

    def write(
        self,
        operation_id: UUID,
        batch_name: str,
        manifest: RepresentationManifest,
        batch: EmbeddingBatch,
    ) -> EmbeddingCacheRecord:
        validate_representation_embeddings(manifest, batch)
        envelope = _CacheEnvelope(
            operation_id=operation_id,
            batch_name=batch_name,
            manifest_sha256=manifest.sha256,
            batch=batch,
        )
        data = envelope.to_bytes()
        if len(data) > _MAX_CACHE_BYTES:
            raise ValueError("embedding cache exceeds byte budget")
        path = self._path(operation_id, batch_name)
        directory = _filesystem_path(path.parent)
        directory.mkdir(parents=True, exist_ok=True)
        record = EmbeddingCacheRecord(
            operation_id=operation_id,
            batch_name=batch_name,
            size_bytes=len(data),
            content_sha256=hashlib.sha256(data).hexdigest(),
        )
        if _filesystem_path(path).exists():
            self.load(record, manifest)
            return record
        partial = directory / f".{batch_name}.{uuid4().hex}.partial"
        try:
            with partial.open("xb") as target:
                target.write(data)
                target.flush()
                os.fsync(target.fileno())
            partial.chmod(0o600)
            self.store._guard_owned_path(path)
            try:
                os.link(partial, _filesystem_path(path))
            except FileExistsError:
                self.load(record, manifest)
        finally:
            partial.unlink(missing_ok=True)
        self.load(record, manifest)
        return record

    def load(
        self, record: EmbeddingCacheRecord, manifest: RepresentationManifest
    ) -> EmbeddingBatch:
        path = self._path(record.operation_id, record.batch_name)
        _require_private_regular_file(self.store.root, path)
        with _filesystem_path(path).open("rb") as source:
            data = source.read(_MAX_CACHE_BYTES + 1)
        if (
            len(data) > _MAX_CACHE_BYTES
            or len(data) != record.size_bytes
            or hashlib.sha256(data).hexdigest() != record.content_sha256
        ):
            raise ValueError("embedding cache integrity check failed")
        envelope = _CacheEnvelope.model_validate_json(data)
        if (
            envelope.operation_id != record.operation_id
            or envelope.batch_name != record.batch_name
            or envelope.manifest_sha256 != manifest.sha256
        ):
            raise ValueError("embedding cache scope mismatch")
        validate_representation_embeddings(manifest, envelope.batch)
        _validate_observations(envelope.batch, manifest)
        return envelope.batch

    def clear(self, record: EmbeddingCacheRecord) -> None:
        # Caller clears only after its durable publication/coverage boundary.
        path = self._path(record.operation_id, record.batch_name)
        if _filesystem_path(path).exists():
            _require_private_regular_file(self.store.root, path)
            with _filesystem_path(path).open("rb") as source:
                data = source.read(_MAX_CACHE_BYTES + 1)
            if (
                len(data) != record.size_bytes
                or hashlib.sha256(data).hexdigest() != record.content_sha256
            ):
                raise ValueError("embedding cache integrity check failed")
            _filesystem_path(path).unlink()


def _validate_observations(batch: EmbeddingBatch, manifest: RepresentationManifest) -> None:
    allowed = {manifest.profile.text_embedding_model, manifest.profile.visual_embedding_model}
    if len(batch.observations) > 2 or len({o.model for o in batch.observations}) != len(
        batch.observations
    ):
        raise ValueError("invalid provider observations")
    for observed in batch.observations:
        if observed.model not in allowed or any(
            v is not None and (isinstance(v, bool) or not isinstance(v, int) or v < 0 or v > 10**12)
            for v in (
                observed.request_count,
                observed.retry_count,
                observed.input_tokens,
                observed.image_tokens,
                observed.total_tokens,
            )
        ):
            raise ValueError("invalid safe provider observation")


def _inputs(
    store: ArtifactStore, manifest: RepresentationManifest
) -> tuple[tuple[EmbeddingInput, ...], tuple[EmbeddingInput, ...]]:
    if len(manifest.units) > 64:
        raise ValueError("embedding partition exceeds 64 representations")
    total_bytes = 0
    text: list[EmbeddingInput] = []
    visual: list[EmbeddingInput] = []
    for unit in manifest.units:
        ref = unit.content_reference
        total_bytes += ref.size_bytes
        if ref.size_bytes > _MAX_INPUT_BYTES or total_bytes > _MAX_INPUT_BYTES:
            raise ValueError("representation input exceeds byte budget")
        with store.open_verified(_reference(ref)) as source:
            data = source.read(_MAX_INPUT_BYTES + 1)
        digest = representation_input_sha256(
            data,
            profile=manifest.profile,
            canonical_revision_id=manifest.canonical_revision_id,
            kind=unit.representation_kind,
            content_reference=ref,
        )
        if digest != unit.input_sha256:
            raise ValueError("representation input digest mismatch")
        key = str(unit.representation_id)
        if unit.representation_kind in {"page_visual", "region_visual"}:
            if not data.startswith(b"\x89PNG\r\n\x1a\n"):
                raise ValueError("visual representation requires PNG")
            visual.append(EmbeddingInput(key, image=data, mime_type="image/png"))
        else:
            content = data.decode("utf-8")
            if content != unit.searchable_text:
                raise ValueError("complete searchable text does not match artifact")
            text.append(EmbeddingInput(key, text=content))
    return tuple(text), tuple(visual)


@dataclass(frozen=True, slots=True)
class EmbeddingStageResult:
    batch: EmbeddingBatch
    cache_record: EmbeddingCacheRecord
    reused: bool


class EmbeddingStage:
    def __init__(
        self, provider: EmbeddingPort, store: ArtifactStore, cache: EmbeddingRecoveryCache
    ) -> None:
        self.provider = provider
        self.store = store
        self.cache = cache

    async def embed(
        self,
        operation_id: UUID,
        batch_name: str,
        manifest: RepresentationManifest,
        *,
        guard: RequestGuard,
        cached: EmbeddingCacheRecord | None = None,
        reusable: EmbeddingBatch | None = None,
    ) -> EmbeddingStageResult:
        if not callable(guard):
            raise TypeError("embedding operation request guard required")
        # Verify every complete input before cache lookup or any provider call.
        text, visual = await asyncio.to_thread(_inputs, self.store, manifest)
        if cached is not None:
            if cached.operation_id != operation_id or cached.batch_name != batch_name:
                raise ValueError("embedding cache operation mismatch")
            batch = await asyncio.to_thread(self.cache.load, cached, manifest)
            return EmbeddingStageResult(batch, cached, True)
        await asyncio.to_thread(self.cache.require_unused, operation_id, batch_name)
        if reusable is not None:
            validate_representation_embeddings(manifest, reusable)
            await guard()
            record = await asyncio.to_thread(
                self.cache.write, operation_id, batch_name, manifest, reusable
            )
            return EmbeddingStageResult(reusable, record, True)
        vectors: dict[str, tuple[float, ...]] = {}
        failures: dict[str, str] = {}
        observations: list[ProviderObservation] = []
        for items, visual_space in ((text, False), (visual, True)):
            if not items:
                continue
            await guard()
            part = await (
                self.provider.embed_visual(items, query=False, guard=guard)
                if visual_space
                else self.provider.embed_text(items, query=False, guard=guard)
            )
            expected = {item.id for item in items}
            if (
                set(part.vectors) & set(part.failures)
                or not set(part.vectors) | set(part.failures) <= expected
            ):
                raise ValueError("provider returned an unrelated representation")
            model = (
                manifest.profile.visual_embedding_model
                if visual_space
                else manifest.profile.text_embedding_model
            )
            if len(part.observations) != 1 or part.observations[0].model != model:
                raise ValueError("provider observation model mismatch")
            vectors.update(part.vectors)
            failures.update(part.failures)
            for missing in expected - set(part.vectors) - set(part.failures):
                failures[missing] = "embedding_missing"
            observations.extend(part.observations)
        batch = EmbeddingBatch(
            vectors,
            failures,
            tuple(observations),
            {str(u.representation_id): u.input_sha256 for u in manifest.units},
            manifest.profile.sha256,
            manifest.canonical_revision_id,
            manifest.sha256,
        )
        validate_representation_embeddings(manifest, batch)
        _validate_observations(batch, manifest)
        record = await asyncio.to_thread(
            self.cache.write, operation_id, batch_name, manifest, batch
        )
        return EmbeddingStageResult(batch, record, False)
