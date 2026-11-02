from __future__ import annotations

import hashlib
import json
import os
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, cast
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict

from src.modules.knowledge.composition import (
    DenseEmbedding,
    MultimodalEmbeddingInput,
    MultimodalEmbeddingPort,
    SparseEmbedding,
    SparseEmbeddingPort,
    TextEmbeddingInput,
    TextEmbeddingPort,
)
from src.modules.knowledge.ingestion.stages.chunk import KnowledgeChunk
from src.modules.knowledge.ingestion.stages.coverage import CoverageLedger
from src.modules.knowledge.ingestion.stages.normalize import NormalizedBlock

_CACHE_NAME = re.compile(r"^[a-zA-Z0-9_-]{1,80}$")


class EmbeddingBatch(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: int = 1
    text_dense: tuple[DenseEmbedding, ...] = ()
    text_sparse: tuple[SparseEmbedding, ...] = ()
    multimodal_dense: tuple[DenseEmbedding, ...] = ()

    def to_bytes(self) -> bytes:
        return (
            json.dumps(
                self.model_dump(mode="json"),
                ensure_ascii=False,
                separators=(",", ":"),
                sort_keys=True,
            )
            + "\n"
        ).encode()


@dataclass(frozen=True, slots=True)
class EmbeddingCacheRecord:
    job_id: UUID
    batch_name: str
    path: Path
    size_bytes: int
    sha256: str


class EmbeddingRecoveryCache:
    def __init__(self, knowledge_root: Path) -> None:
        self.root = knowledge_root.resolve()
        if self.root.name.casefold() != "knowledge":
            raise ValueError("embedding cache requires the dedicated knowledge root")
        (self.root / "staging").mkdir(parents=True, exist_ok=True)

    def write(self, job_id: UUID, batch_name: str, batch: EmbeddingBatch) -> EmbeddingCacheRecord:
        if not _CACHE_NAME.fullmatch(batch_name):
            raise ValueError("invalid embedding cache name")
        directory = self.root / "staging" / str(job_id) / "embedding-batches"
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{batch_name}.json"
        data = batch.to_bytes()
        digest = hashlib.sha256(data).hexdigest()
        record = EmbeddingCacheRecord(job_id, batch_name, path, len(data), digest)
        if path.exists():
            self.load(record)
            return record
        partial = directory / f".{batch_name}.{uuid4().hex}.partial"
        try:
            with partial.open("xb") as target:
                target.write(data)
                target.flush()
                os.fsync(target.fileno())
            partial.chmod(0o600)
            try:
                os.link(partial, path)
                path.chmod(0o600)
            except FileExistsError:
                self.load(record)
            finally:
                partial.unlink(missing_ok=True)
        except Exception:
            partial.unlink(missing_ok=True)
            raise
        return record

    def discover(self, job_id: UUID, batch_name: str) -> EmbeddingCacheRecord | None:
        if not _CACHE_NAME.fullmatch(batch_name):
            raise ValueError("invalid embedding cache name")
        path = self.root / "staging" / str(job_id) / "embedding-batches" / f"{batch_name}.json"
        if not path.exists():
            return None
        if not path.is_file() or path.is_symlink():
            raise ValueError("embedding cache identity is invalid")
        data = path.read_bytes()
        record = EmbeddingCacheRecord(
            job_id,
            batch_name,
            path,
            len(data),
            hashlib.sha256(data).hexdigest(),
        )
        self.load(record)
        return record

    def load(self, record: EmbeddingCacheRecord) -> EmbeddingBatch:
        expected = (
            self.root
            / "staging"
            / str(record.job_id)
            / "embedding-batches"
            / f"{record.batch_name}.json"
        ).resolve()
        if record.path.resolve() != expected:
            raise ValueError("embedding cache path escaped its job")
        data = record.path.read_bytes()
        if len(data) != record.size_bytes or hashlib.sha256(data).hexdigest() != record.sha256:
            raise ValueError("embedding cache integrity check failed")
        return EmbeddingBatch.model_validate_json(data)


@dataclass(frozen=True, slots=True)
class EmbeddingStageResult:
    batch: EmbeddingBatch
    cache_record: EmbeddingCacheRecord
    reused: bool


class EmbeddingStage:
    def __init__(
        self,
        text_embeddings: TextEmbeddingPort,
        sparse_embeddings: SparseEmbeddingPort,
        multimodal_embeddings: MultimodalEmbeddingPort,
        cache: EmbeddingRecoveryCache,
        *,
        asset_loader: Callable[
            [NormalizedBlock],
            tuple[bytes, Literal["image/png", "image/jpeg", "image/webp"]],
        ],
    ) -> None:
        self.text_embeddings = text_embeddings
        self.sparse_embeddings = sparse_embeddings
        self.multimodal_embeddings = multimodal_embeddings
        self.cache = cache
        self.asset_loader = asset_loader

    async def embed(
        self,
        job_id: UUID,
        batch_name: str,
        chunks: tuple[KnowledgeChunk, ...],
        blocks: tuple[NormalizedBlock, ...],
        *,
        cached: EmbeddingCacheRecord | None = None,
    ) -> EmbeddingStageResult:
        text_inputs = tuple(
            TextEmbeddingInput.from_content(
                _text_embedding_content(chunk, blocks), attribution_id=chunk.chunk_id
            )
            for chunk in chunks
        )
        visual_inputs = tuple(self._visual_input(block) for block in blocks if _needs_visual(block))
        if cached is not None:
            batch = self.cache.load(cached)
            _verify_cached_batch(batch, text_inputs, visual_inputs)
            return EmbeddingStageResult(batch, cached, reused=True)

        dense_rows = await self.text_embeddings.embed_documents(text_inputs) if text_inputs else ()
        sparse_rows = (
            await self.sparse_embeddings.embed_documents(
                tuple(item.content for item in text_inputs)
            )
            if text_inputs
            else ()
        )
        visual_rows = (
            await self.multimodal_embeddings.embed_assets(visual_inputs) if visual_inputs else ()
        )
        if len(dense_rows) != len(text_inputs) or len(sparse_rows) != len(text_inputs):
            raise ValueError("partial text embedding stage")
        if len(visual_rows) != len(visual_inputs):
            raise ValueError("partial visual embedding stage")
        sparse_with_identity = tuple(
            row.model_copy(
                update={
                    "attribution_id": source.attribution_id,
                    "input_sha256": source.input_sha256,
                }
            )
            for source, row in zip(text_inputs, sparse_rows, strict=True)
        )
        batch = EmbeddingBatch(
            text_dense=dense_rows,
            text_sparse=sparse_with_identity,
            multimodal_dense=visual_rows,
        )
        _verify_cached_batch(batch, text_inputs, visual_inputs)
        record = self.cache.write(job_id, batch_name, batch)
        self.cache.load(record)
        return EmbeddingStageResult(batch, record, reused=False)

    def _visual_input(self, block: NormalizedBlock) -> MultimodalEmbeddingInput:
        if len(block.asset_refs) != 1:
            raise ValueError("visual boundary must resolve to exactly one asset")
        asset_bytes, media_type = self.asset_loader(block)
        asset = block.asset_refs[0]
        if (
            len(asset_bytes) != asset.size_bytes
            or hashlib.sha256(asset_bytes).hexdigest() != asset.sha256
        ):
            raise ValueError("visual asset integrity check failed")
        context = "\n\n".join(
            value
            for value in (
                " > ".join(block.section_path),
                block.text,
                "\n".join(block.captions),
            )
            if value
        )
        point_kind = cast(
            Literal["image", "chart", "table", "formula"],
            "formula" if block.type == "equation" else block.type,
        )
        return MultimodalEmbeddingInput.from_asset(
            block.block_id,
            point_kind,
            asset_bytes,
            media_type,
            text=context or None,
        )


def update_embedding_coverage(
    ledger: CoverageLedger,
    chunks: tuple[KnowledgeChunk, ...],
    blocks: tuple[NormalizedBlock, ...],
    batch: EmbeddingBatch,
) -> CoverageLedger:
    dense_ids = {item.attribution_id for item in batch.text_dense}
    sparse_ids = {item.attribution_id for item in batch.text_sparse}
    visual_ids = {item.attribution_id for item in batch.multimodal_dense}
    chunks_by_block: dict[UUID, set[UUID]] = {}
    for chunk in chunks:
        for block_id in chunk.block_ids:
            chunks_by_block.setdefault(block_id, set()).add(chunk.chunk_id)
    blocks_by_id = {block.block_id: block for block in blocks}
    entries = []
    for entry in ledger.entries:
        names: list[str] = list(entry.vector_names)
        related_chunk_ids = {
            chunk_id
            for block_id in entry.normalized_block_ids
            for chunk_id in chunks_by_block.get(block_id, set())
        }
        if related_chunk_ids:
            if not related_chunk_ids <= dense_ids or not related_chunk_ids <= sparse_ids:
                raise ValueError("text embedding coverage is incomplete")
            for name in ("text_dense", "text_sparse"):
                if name not in names:
                    names.append(name)
        visual_block_ids = {
            block_id
            for block_id in entry.normalized_block_ids
            if block_id in blocks_by_id and _needs_visual(blocks_by_id[block_id])
        }
        if visual_block_ids:
            if not visual_block_ids <= visual_ids:
                raise ValueError("visual embedding coverage is incomplete")
            if "multimodal_dense" not in names:
                names.append("multimodal_dense")
        entries.append(entry.model_copy(update={"vector_names": tuple(names)}))
    return ledger.model_copy(update={"entries": tuple(entries)})


def _text_embedding_content(chunk: KnowledgeChunk, blocks: tuple[NormalizedBlock, ...] = ()) -> str:
    section = " > ".join(chunk.section_path)
    actual_notes = tuple(
        value
        for block in blocks
        if block.block_id in chunk.block_ids
        for value in (*block.captions, *block.footnotes)
        if value and value not in chunk.content
    )
    return "\n\n".join(value for value in (section, chunk.content, *actual_notes) if value)


def _needs_visual(block: NormalizedBlock) -> bool:
    return block.type in {"image", "chart", "table", "formula", "equation"} and bool(
        block.asset_refs
    )


def _verify_cached_batch(
    batch: EmbeddingBatch,
    text_inputs: tuple[TextEmbeddingInput, ...],
    visual_inputs: tuple[MultimodalEmbeddingInput, ...],
) -> None:
    expected_text = {(item.attribution_id, item.input_sha256) for item in text_inputs}
    dense = {(item.attribution_id, item.input_sha256) for item in batch.text_dense}
    sparse = {(item.attribution_id, item.input_sha256) for item in batch.text_sparse}
    expected_visual = {(item.attribution_id, item.input_sha256) for item in visual_inputs}
    visual = {(item.attribution_id, item.input_sha256) for item in batch.multimodal_dense}
    if dense != expected_text or sparse != expected_text or visual != expected_visual:
        raise ValueError("embedding recovery cache does not match current inputs")
