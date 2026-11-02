from __future__ import annotations

import hashlib
import json
import mimetypes
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from io import BytesIO
from pathlib import PurePosixPath
from typing import Literal, Protocol
from uuid import UUID

from pydantic import SecretStr
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.modules.knowledge.artifacts.manifest import ArtifactRecord, write_publication_manifest
from src.modules.knowledge.artifacts.store import (
    ArtifactIds,
    ArtifactReference,
    ArtifactStore,
    ArtifactStoreError,
)
from src.modules.knowledge.composition import KnowledgeIntegrations
from src.modules.knowledge.deletion import KnowledgeDeletionCoordinator
from src.modules.knowledge.enums import (
    DocumentState,
    IngestionStage,
    KnowledgeErrorCategory,
    SourceKind,
    VersionPublishState,
)
from src.modules.knowledge.ingestion.checkpoints import (
    CheckpointArtifact,
    IngestionCheckpoint,
    assert_transition,
)
from src.modules.knowledge.ingestion.sources.url import PublicWebPageSource
from src.modules.knowledge.ingestion.stages.chunk import (
    ChunkArtifactWriter,
    ChunkingError,
    KnowledgeChunk,
    KnowledgeChunker,
    update_chunk_coverage,
)
from src.modules.knowledge.ingestion.stages.coverage import (
    CoverageLedger,
    NormalizationArtifactWriter,
    build_initial_coverage,
    coverage_json,
)
from src.modules.knowledge.ingestion.stages.embed import (
    EmbeddingBatch,
    EmbeddingCacheRecord,
    EmbeddingRecoveryCache,
    EmbeddingStage,
    EmbeddingStageResult,
    update_embedding_coverage,
)
from src.modules.knowledge.ingestion.stages.indexing import (
    IndexingResult,
    IndexingSource,
    KnowledgeIndexingStage,
    build_knowledge_points,
    update_indexing_coverage,
)
from src.modules.knowledge.ingestion.stages.normalize import (
    AssetReference,
    MinerUNormalizationError,
    MinerUNormalizer,
    NormalizedBlock,
    SegmentRepresentation,
    SourceFormat,
    is_empty_source_text,
)
from src.modules.knowledge.ingestion.stages.parse import MinerUParseStage, MinerUStageError
from src.modules.knowledge.ingestion.worker import KnowledgeWorker
from src.modules.knowledge.integrations.mineru import SourceSegmentInput
from src.modules.knowledge.integrations.qdrant import KnowledgePoint, PointVerification
from src.modules.knowledge.management import prepare_initial_snapshot, seed_initial_revision
from src.modules.knowledge.models import (
    KnowledgeDocument,
    KnowledgeDocumentVersion,
    KnowledgeIngestionJob,
)
from src.modules.knowledge.previews import prepare_preview_artifacts
from src.modules.knowledge.revisions import KnowledgeRevisionPublisher


class CoverageIncompleteError(RuntimeError):
    def __init__(self) -> None:
        self.category = KnowledgeErrorCategory.COVERAGE_INCOMPLETE
        super().__init__(self.category.value)


@dataclass(frozen=True, slots=True)
class CoverageSummary:
    block_count: int
    chunk_count: int
    point_count: int


class CoverageVerifier:
    def verify(
        self,
        *,
        version_id: UUID,
        ledger: CoverageLedger,
        blocks: tuple[NormalizedBlock, ...],
        chunks: tuple[KnowledgeChunk, ...],
        points: tuple[KnowledgePoint, ...],
        embeddings: EmbeddingBatch,
        verification: PointVerification,
        artifacts_verified: bool,
    ) -> CoverageSummary:
        try:
            self._verify(
                version_id,
                ledger,
                blocks,
                chunks,
                points,
                embeddings,
                verification,
                artifacts_verified,
            )
        except (KeyError, TypeError, ValueError):
            raise CoverageIncompleteError() from None
        logical_count = len(chunks) + len(
            {point.payload.block_id for point in points if point.payload.chunk_id is None}
        )
        return CoverageSummary(len(blocks), logical_count, len(points))

    @staticmethod
    def _verify(
        version_id: UUID,
        ledger: CoverageLedger,
        blocks: tuple[NormalizedBlock, ...],
        chunks: tuple[KnowledgeChunk, ...],
        points: tuple[KnowledgePoint, ...],
        embeddings: EmbeddingBatch,
        verification: PointVerification,
        artifacts_verified: bool,
    ) -> None:
        if not artifacts_verified or not blocks or not points:
            raise ValueError("missing coverage input")
        block_map = {block.block_id: block for block in blocks}
        chunk_map = {chunk.chunk_id: chunk for chunk in chunks}
        point_map = {point.point_id: point for point in points}
        if (
            len(block_map) != len(blocks)
            or len(chunk_map) != len(chunks)
            or len(point_map) != len(points)
            or set(verification.verified_ids) != set(point_map)
            or set(verification.vector_names) != set(point_map)
            or set(verification.version_ids) != set(point_map)
        ):
            raise ValueError("identity coverage mismatch")

        covered_blocks: set[UUID] = set()
        for entry in ledger.entries:
            if not entry.normalized_block_ids:
                raise ValueError("unindexed boundary")
            related_blocks = []
            for block_id in entry.normalized_block_ids:
                block = block_map[block_id]
                if block.raw_block_sha256 != entry.raw_block_sha256:
                    raise ValueError("raw hash mismatch")
                covered_blocks.add(block_id)
                related_blocks.append(block)
            if not entry.qdrant_point_ids:
                if (
                    len(related_blocks) != 1
                    or not is_empty_source_text(related_blocks[0])
                    or entry.coverage_status != "complete"
                    or "empty_source_text" not in entry.warnings
                    or entry.chunk_ids
                    or entry.vector_names
                    or entry.asset_refs
                ):
                    raise ValueError("unindexed boundary")
                continue
            if not set(entry.chunk_ids) <= set(chunk_map):
                raise ValueError("chunk coverage mismatch")
            actual_names: set[str] = set()
            for point_id in entry.qdrant_point_ids:
                point = point_map[point_id]
                if verification.version_ids[point_id] != version_id:
                    raise ValueError("version coverage mismatch")
                names = verification.vector_names[point_id]
                if names != frozenset(point.vectors):
                    raise ValueError("vector slot mismatch")
                actual_names.update(names)
            if not set(entry.vector_names) <= actual_names:
                raise ValueError("required vector coverage mismatch")
        if covered_blocks != set(block_map):
            raise ValueError("silently skipped block")

        chunk_ids = set(chunk_map)
        dense_ids = {item.attribution_id for item in embeddings.text_dense}
        sparse_ids = {item.attribution_id for item in embeddings.text_sparse}
        if dense_ids != chunk_ids or sparse_ids != chunk_ids:
            raise ValueError("embedding attribution mismatch")
        if any(
            item.model != "text-embedding-3-small" or item.dimensions != 1536
            for item in embeddings.text_dense
        ):
            raise ValueError("text embedding contract mismatch")
        if any(item.model != "Qdrant/bm25" for item in embeddings.text_sparse):
            raise ValueError("sparse embedding contract mismatch")
        if any(
            item.model != "google/gemini-embedding-2" or item.dimensions != 768
            for item in embeddings.multimodal_dense
        ):
            raise ValueError("multimodal embedding contract mismatch")


@dataclass(frozen=True, slots=True)
class PipelineJob:
    id: UUID
    knowledge_base_id: UUID
    document_id: UUID
    version_id: UUID
    stage: IngestionStage
    attempt: int
    checkpoint_json: dict[str, object]
    generation: UUID | None = None
    source_kind: SourceKind = SourceKind.LOCAL_FILE
    display_name: str = "source"
    source_url_sha256: str | None = None
    full_source_url_private: SecretStr | None = field(default=None, repr=False)


@dataclass(frozen=True, slots=True)
class PipelineAdvance:
    next_stage: IngestionStage
    progress: int
    checkpoint: IngestionCheckpoint
    publication: CoverageSummary | None = None

    def __post_init__(self) -> None:
        if not 0 <= self.progress <= 100 or self.checkpoint.stage != self.next_stage:
            raise ValueError("pipeline advance is inconsistent")
        if (self.next_stage == IngestionStage.PUBLISHED) != (self.publication is not None):
            raise ValueError("publication evidence is inconsistent")


class PipelineStageRunner(Protocol):
    async def advance(self, job: PipelineJob) -> PipelineAdvance: ...


class DefaultPipelineStageRunner:
    def __init__(
        self,
        mineru: PipelineStageRunner,
        normalization: PipelineStageRunner,
        chunking: PipelineStageRunner,
        embedding: PipelineStageRunner,
        indexing: PipelineStageRunner,
    ) -> None:
        self._owners = {
            IngestionStage.SOURCE_PREPARED: mineru,
            IngestionStage.MINERU_SUBMITTED: mineru,
            IngestionStage.MINERU_PROCESSING: mineru,
            IngestionStage.ARTIFACTS_SAVED: normalization,
            IngestionStage.NORMALIZED: chunking,
            IngestionStage.CHUNKED: embedding,
            IngestionStage.EMBEDDED: indexing,
            IngestionStage.QDRANT_STAGED: indexing,
            IngestionStage.COVERAGE_VERIFIED: indexing,
        }

    async def advance(self, job: PipelineJob) -> PipelineAdvance:
        owner = self._owners.get(job.stage)
        if owner is None:
            raise PipelineStageFailure(
                KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED,
                retryable=False,
            )
        return await owner.advance(job)


class PipelineStageFailure(RuntimeError):
    def __init__(self, category: KnowledgeErrorCategory, *, retryable: bool) -> None:
        self.category = category
        self.retryable = retryable
        super().__init__(category.value)


class MinerUPipelineStageRunner:
    def __init__(
        self,
        stage: MinerUParseStage,
        source_loader: MinerUSourceLoader | None = None,
    ) -> None:
        self.stage = stage
        self.source_loader = source_loader

    async def advance(self, job: PipelineJob) -> PipelineAdvance:
        if job.stage not in {
            IngestionStage.SOURCE_PREPARED,
            IngestionStage.MINERU_SUBMITTED,
            IngestionStage.MINERU_PROCESSING,
            IngestionStage.ARTIFACTS_SAVED,
        }:
            raise PipelineStageFailure(
                KnowledgeErrorCategory.MINERU_PARSE_FAILED,
                retryable=False,
            )
        ids = ArtifactIds(job.knowledge_base_id, job.document_id, job.version_id)
        try:
            if job.stage == IngestionStage.SOURCE_PREPARED:
                if job.source_kind == SourceKind.WEB_PAGE:
                    if job.full_source_url_private is None or job.source_url_sha256 is None:
                        raise PipelineStageFailure(
                            KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED,
                            retryable=False,
                        )
                    result = await self.stage.run_webpage(
                        job.id,
                        ids,
                        PublicWebPageSource(
                            job.full_source_url_private,
                            job.display_name,
                            job.source_url_sha256,
                        ),
                        generation=job.generation,
                    )
                else:
                    if self.source_loader is None:
                        raise PipelineStageFailure(
                            KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED,
                            retryable=False,
                        )
                    result = await self.stage.run_files(
                        job.id,
                        ids,
                        self.source_loader.load_files(job),
                        generation=job.generation,
                    )
            else:
                result = await self.stage.resume(job.id, ids, generation=job.generation)
        except MinerUStageError as error:
            raise PipelineStageFailure(
                error.category,
                retryable=error.category
                in {
                    KnowledgeErrorCategory.MINERU_RATE_LIMITED,
                    KnowledgeErrorCategory.MINERU_UNAVAILABLE,
                },
            ) from None
        artifacts = tuple(
            CheckpointArtifact(
                relative_path=str(record.relative_path),
                size_bytes=record.size_bytes,
                sha256=record.sha256,
            )
            for record in result.records
        )
        return PipelineAdvance(
            next_stage=IngestionStage.ARTIFACTS_SAVED,
            progress=60,
            checkpoint=IngestionCheckpoint(
                stage=IngestionStage.ARTIFACTS_SAVED,
                artifacts=artifacts,
                counts={"artifactCount": len(artifacts)},
            ),
        )


class MinerUSourceLoader:
    def __init__(self, store: ArtifactStore) -> None:
        self.store = store

    def load_files(self, job: PipelineJob) -> tuple[SourceSegmentInput, ...]:
        try:
            ids = ArtifactIds(job.knowledge_base_id, job.document_id, job.version_id)
            records = self._initial_records(ids, job.checkpoint_json)
            segment_record = records.get("derived/source-segments.json")
            if segment_record is not None:
                metadata = json.loads(self._read(ids, segment_record))
                raw_segments = metadata.get("segments") if isinstance(metadata, dict) else None
                if not isinstance(raw_segments, list) or not raw_segments:
                    raise ValueError("source segment manifest is empty")
                segments: list[SourceSegmentInput] = []
                for value in raw_segments:
                    if not isinstance(value, dict):
                        raise TypeError("source segment is invalid")
                    relative_path = value.get("artifact")
                    data_id = value.get("id")
                    if not isinstance(relative_path, str) or not isinstance(data_id, str):
                        raise TypeError("source segment identity is invalid")
                    record = records.get(relative_path)
                    if (
                        record is None
                        or value.get("sizeBytes") != record.size_bytes
                        or value.get("sha256") != record.sha256
                    ):
                        raise ValueError("source segment evidence mismatch")
                    self._read(ids, record)
                    segments.append(
                        SourceSegmentInput(
                            self.store.version_root(ids).joinpath(
                                *PurePosixPath(record.relative_path).parts
                            ),
                            data_id,
                        )
                    )
                return tuple(segments)
            sources = tuple(
                record for name, record in records.items() if name.startswith("source/original")
            )
            if len(sources) != 1:
                raise ValueError("source artifact identity is ambiguous")
            source = sources[0]
            self._read(ids, source)
            return (
                SourceSegmentInput(
                    self.store.version_root(ids).joinpath(
                        *PurePosixPath(source.relative_path).parts
                    ),
                    source.sha256[:32],
                    (
                        "html"
                        if PurePosixPath(source.relative_path).suffix.casefold()
                        in {".html", ".htm"}
                        else "vlm"
                    ),
                ),
            )
        except PipelineStageFailure:
            raise
        except (ArtifactStoreError, KeyError, OSError, TypeError, ValueError, json.JSONDecodeError):
            raise PipelineStageFailure(
                KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED,
                retryable=False,
            ) from None

    def load_page_ownership(
        self, job: PipelineJob
    ) -> dict[str, tuple[dict[int, int], frozenset[int]]]:
        try:
            if "artifactManifestSha256" not in job.checkpoint_json:
                return {}
            ids = ArtifactIds(job.knowledge_base_id, job.document_id, job.version_id)
            records = self._initial_records(ids, job.checkpoint_json)
            metadata_record = records.get("derived/source-segments.json")
            if metadata_record is None:
                return {}
            payload = json.loads(self._read(ids, metadata_record))
            raw_segments = payload.get("segments") if isinstance(payload, dict) else None
            if not isinstance(raw_segments, list):
                raise TypeError("source segment ownership is invalid")
            ownership: dict[str, tuple[dict[int, int], frozenset[int]]] = {}
            for segment in raw_segments:
                if not isinstance(segment, dict) or not isinstance(segment.get("id"), str):
                    raise TypeError("source segment identity is invalid")
                raw_page_map = segment.get("pageMap")
                if not isinstance(raw_page_map, list) or not raw_page_map:
                    raise TypeError("source segment page map is invalid")
                page_map: dict[int, int] = {}
                core_pages: set[int] = set()
                for row in raw_page_map:
                    if not isinstance(row, dict):
                        raise TypeError("source segment page row is invalid")
                    local = row.get("localPageIndex")
                    original = row.get("originalPageIndex")
                    core_owner = row.get("coreOwner")
                    if (
                        not isinstance(local, int)
                        or isinstance(local, bool)
                        or not isinstance(original, int)
                        or isinstance(original, bool)
                        or not isinstance(core_owner, bool)
                        or local in page_map
                    ):
                        raise TypeError("source segment page identity is invalid")
                    page_map[local] = original
                    if core_owner:
                        core_pages.add(original)
                segment_id = segment["id"]
                if segment_id in ownership:
                    raise ValueError("source segment ownership is duplicated")
                ownership[segment_id] = (page_map, frozenset(core_pages))
            return ownership
        except PipelineStageFailure:
            raise
        except (ArtifactStoreError, KeyError, OSError, TypeError, ValueError, json.JSONDecodeError):
            raise PipelineStageFailure(
                KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED,
                retryable=False,
            ) from None

    def _initial_records(
        self, ids: ArtifactIds, checkpoint_json: dict[str, object]
    ) -> dict[str, CheckpointArtifact]:
        expected_sha = checkpoint_json.get("artifactManifestSha256")
        if not isinstance(expected_sha, str) or len(expected_sha) != 64:
            raise ValueError("source artifact manifest checkpoint is invalid")
        path = self.store.version_root(ids) / "manifests" / "artifacts.json"
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected_sha:
            raise ValueError("source artifact manifest integrity check failed")
        payload = json.loads(data)
        raw_records = payload.get("artifacts") if isinstance(payload, dict) else None
        if not isinstance(raw_records, list):
            raise TypeError("source artifact manifest is invalid")
        records: dict[str, CheckpointArtifact] = {}
        for value in raw_records:
            if not isinstance(value, dict):
                raise TypeError("source artifact record is invalid")
            record = CheckpointArtifact(
                relative_path=str(value["relativePath"]),
                size_bytes=int(value["sizeBytes"]),
                sha256=str(value["sha256"]),
            )
            if record.relative_path in records:
                raise ValueError("source artifact record is duplicated")
            records[record.relative_path] = record
        return records

    def _read(self, ids: ArtifactIds, artifact: CheckpointArtifact) -> bytes:
        reference = ArtifactReference(
            ids,
            PurePosixPath(artifact.relative_path),
            artifact.size_bytes,
            artifact.sha256,
        )
        with self.store.open_verified(reference) as source:
            return source.read()


@dataclass(frozen=True, slots=True)
class MinerUNormalizationInputs:
    representations: tuple[SegmentRepresentation, ...]
    assets: dict[str, AssetReference]


def _content_list_blocks(
    payload: object,
    filename: str,
) -> tuple[list[dict[str, object]], SourceFormat]:
    if not isinstance(payload, list) or not payload:
        raise TypeError("MinerU content list is invalid")
    if all(isinstance(item, dict) for item in payload):
        return list(payload), (
            "content_list_v2" if "content_list_v2" in filename else "content_list"
        )
    if not all(isinstance(page, list) for page in payload):
        raise TypeError("MinerU content list is invalid")
    blocks: list[dict[str, object]] = []
    for page_index, page in enumerate(payload):
        if not all(isinstance(item, dict) for item in page):
            raise TypeError("MinerU content list page is invalid")
        for item in page:
            block = dict(item)
            block.setdefault("page_idx", page_index)
            blocks.append(block)
    if not blocks:
        raise TypeError("MinerU content list is empty")
    return blocks, "content_list_v2"


def _middle_table_bbox(block: object, page: dict[str, object]) -> tuple[float, ...] | None:
    if not isinstance(block, dict):
        return None
    bbox = block.get("bbox")
    size = page.get("page_size")
    if (
        not isinstance(bbox, list)
        or len(bbox) != 4
        or not all(isinstance(value, (int, float)) for value in bbox)
        or not isinstance(size, list)
        or len(size) != 2
        or not all(isinstance(value, (int, float)) and value > 0 for value in size)
    ):
        return None
    return tuple(float(value) * 1000 / float(size[index % 2]) for index, value in enumerate(bbox))


def _matching_table_ordinal(
    blocks: list[dict[str, object]], page_index: int, bbox: tuple[float, ...] | None
) -> int | None:
    return _matching_block_ordinal(blocks, page_index, bbox, {"table"})


def _matching_block_ordinal(
    blocks: list[dict[str, object]],
    page_index: int,
    bbox: tuple[float, ...] | None,
    allowed_types: set[str],
) -> int | None:
    if bbox is None:
        return None
    matches = []
    for ordinal, block in enumerate(blocks):
        raw_bbox = block.get("bbox")
        if (
            block.get("type") in allowed_types
            and block.get("page_idx", block.get("page_index")) == page_index
            and isinstance(raw_bbox, list)
            and len(raw_bbox) == 4
            and all(
                isinstance(value, (int, float)) and abs(float(value) - expected) <= 2
                for value, expected in zip(raw_bbox, bbox, strict=True)
            )
        ):
            matches.append(ordinal)
    return matches[0] if len(matches) == 1 else None


def _table_merge_owner_ordinals(blocks: list[dict[str, object]], middle: object) -> dict[int, int]:
    if not isinstance(middle, dict) or not isinstance(middle.get("pdf_info"), list):
        raise TypeError("MinerU middle document is invalid")
    pages: dict[int, dict[str, object]] = {}
    for page in middle["pdf_info"]:
        if not isinstance(page, dict) or not isinstance(page.get("page_idx"), int):
            raise TypeError("MinerU middle page is invalid")
        page_index = page["page_idx"]
        if page_index in pages:
            raise ValueError("MinerU middle page is duplicated")
        pages[page_index] = page
    owners: dict[int, int] = {}
    for page_index in sorted(pages):
        if page_index < 1 or page_index - 1 not in pages:
            continue
        current_page = pages[page_index]
        previous_page = pages[page_index - 1]
        current_paras = current_page.get("para_blocks")
        previous_paras = previous_page.get("para_blocks")
        if (
            not isinstance(current_paras, list)
            or not current_paras
            or not isinstance(previous_paras, list)
            or not previous_paras
        ):
            continue
        current_table = current_paras[0]
        previous_table = previous_paras[-1]
        if (
            not isinstance(current_table, dict)
            or current_table.get("type") != "table"
            or not isinstance(previous_table, dict)
            or previous_table.get("type") != "table"
        ):
            continue
        children = current_table.get("blocks")
        if (
            not isinstance(children, list)
            or not children
            or not any(
                isinstance(child, dict) and child.get("type") == "table_body" for child in children
            )
            or not all(
                isinstance(child, dict)
                and child.get("lines_deleted") is True
                and child.get("lines") == []
                for child in children
            )
        ):
            continue
        continuation_ordinal = _matching_table_ordinal(
            blocks, page_index, _middle_table_bbox(current_table, current_page)
        )
        previous_ordinal = _matching_table_ordinal(
            blocks, page_index - 1, _middle_table_bbox(previous_table, previous_page)
        )
        if continuation_ordinal is None or previous_ordinal is None:
            continue
        owners[continuation_ordinal] = owners.get(previous_ordinal, previous_ordinal)
    return owners


def _text_merge_owner_ordinals(blocks: list[dict[str, object]], middle: object) -> dict[int, int]:
    if not isinstance(middle, dict) or not isinstance(middle.get("pdf_info"), list):
        raise TypeError("MinerU middle document is invalid")
    pages: dict[int, dict[str, object]] = {}
    for page in middle["pdf_info"]:
        if not isinstance(page, dict) or not isinstance(page.get("page_idx"), int):
            raise TypeError("MinerU middle page is invalid")
        page_index = page["page_idx"]
        if page_index in pages:
            raise ValueError("MinerU middle page is duplicated")
        pages[page_index] = page
    owners: dict[int, int] = {}
    for page_index in sorted(pages):
        if page_index < 1 or page_index - 1 not in pages:
            continue
        current_page = pages[page_index]
        previous_page = pages[page_index - 1]
        current_paras = current_page.get("para_blocks")
        previous_paras = previous_page.get("para_blocks")
        if (
            not isinstance(current_paras, list)
            or not current_paras
            or not isinstance(previous_paras, list)
            or not previous_paras
        ):
            continue
        current_text = current_paras[0]
        previous_text = previous_paras[-1]
        if (
            not isinstance(current_text, dict)
            or current_text.get("type") != "text"
            or current_text.get("lines_deleted") is not True
            or current_text.get("lines") != []
            or not isinstance(previous_text, dict)
            or previous_text.get("type") != "text"
            or not _has_cross_page_text_span(previous_text)
        ):
            continue
        continuation_ordinal = _matching_block_ordinal(
            blocks,
            page_index,
            _middle_table_bbox(current_text, current_page),
            {"text", "paragraph"},
        )
        previous_ordinal = _matching_block_ordinal(
            blocks,
            page_index - 1,
            _middle_table_bbox(previous_text, previous_page),
            {"text", "paragraph"},
        )
        if continuation_ordinal is None or previous_ordinal is None:
            continue
        owners[continuation_ordinal] = owners.get(previous_ordinal, previous_ordinal)
    return owners


def _has_cross_page_text_span(block: dict[str, object]) -> bool:
    lines = block.get("lines")
    return isinstance(lines, list) and any(
        isinstance(line, dict)
        and isinstance(line.get("spans"), list)
        and any(
            isinstance(span, dict) and span.get("cross_page") is True and bool(span.get("content"))
            for span in line["spans"]
        )
        for line in lines
    )


class MinerUArtifactLoader:
    def __init__(
        self,
        store: ArtifactStore,
        source_loader: MinerUSourceLoader | None = None,
    ) -> None:
        self.store = store
        self.source_loader = source_loader or MinerUSourceLoader(store)

    def load(self, job: PipelineJob, checkpoint: IngestionCheckpoint) -> MinerUNormalizationInputs:
        try:
            ids = ArtifactIds(job.knowledge_base_id, job.document_id, job.version_id)
            page_ownership = self.source_loader.load_page_ownership(job)
            assets: dict[str, AssetReference] = {}
            middle_by_segment: dict[str, object] = {}
            for artifact in checkpoint.artifacts:
                path = PurePosixPath(artifact.relative_path)
                parts = path.parts
                filename = path.name.casefold()
                if (
                    len(parts) >= 4
                    and parts[0] == "mineru"
                    and parts[2] == "extracted"
                    and (
                        filename.endswith("_middle.json")
                        or filename in {"middle.json", "layout.json"}
                    )
                ):
                    if parts[1] in middle_by_segment:
                        raise ValueError("MinerU middle document is ambiguous across a segment")
                    middle_by_segment[parts[1]] = json.loads(self._read(ids, artifact))
                if "extracted" not in parts:
                    continue
                extracted_index = parts.index("extracted")
                relative = PurePosixPath(*parts[extracted_index + 1 :])
                if relative.suffix.casefold() not in {".png", ".jpg", ".jpeg", ".webp"}:
                    continue
                reference = AssetReference(
                    relative_path=artifact.relative_path,
                    size_bytes=artifact.size_bytes,
                    sha256=artifact.sha256,
                )
                key = str(relative)
                previous = assets.get(key)
                if previous is not None and previous != reference:
                    raise ValueError("MinerU asset reference is ambiguous across segments")
                self._read(ids, artifact)
                assets[key] = reference

            representations: list[SegmentRepresentation] = []
            for artifact in checkpoint.artifacts:
                path = PurePosixPath(artifact.relative_path)
                parts = path.parts
                if len(parts) < 4 or parts[0] != "mineru" or parts[2] != "extracted":
                    continue
                filename = path.name.casefold()
                if not (
                    filename.endswith(("_content_list.json", "_content_list_v2.json"))
                    or filename in {"content_list.json", "content_list_v2.json"}
                ):
                    continue
                payload = json.loads(self._read(ids, artifact))
                blocks, source_format = _content_list_blocks(payload, filename)
                pages = {
                    page
                    for item in blocks
                    for page in (item.get("page_idx", item.get("page_index")),)
                    if isinstance(page, int)
                }
                segment_id = parts[1]
                ownership = page_ownership.get(segment_id)
                if page_ownership and ownership is None:
                    raise ValueError("MinerU segment has no source page ownership")
                page_map, core_pages = (
                    ownership
                    if ownership is not None
                    else ({page: page for page in pages}, frozenset(pages))
                )
                if not pages.issubset(page_map):
                    raise ValueError("MinerU block page is absent from source page ownership")
                representations.append(
                    SegmentRepresentation(
                        segment_id=segment_id,
                        source_format=source_format,
                        source_file=str(PurePosixPath(*parts[3:])),
                        blocks=blocks,
                        page_map=page_map,
                        core_original_pages=core_pages,
                        table_merge_owner_ordinals=(
                            _table_merge_owner_ordinals(blocks, middle_by_segment[segment_id])
                            if segment_id in middle_by_segment
                            else {}
                        ),
                        text_merge_owner_ordinals=(
                            _text_merge_owner_ordinals(blocks, middle_by_segment[segment_id])
                            if segment_id in middle_by_segment
                            else {}
                        ),
                    )
                )
            html_source = PurePosixPath(job.display_name).suffix.casefold() in {".html", ".htm"}
            if not representations and (job.source_kind == SourceKind.WEB_PAGE or html_source):
                markdown_records = tuple(
                    artifact
                    for artifact in checkpoint.artifacts
                    if PurePosixPath(artifact.relative_path).name.casefold() == "full.md"
                    and PurePosixPath(artifact.relative_path).parts[:1] == ("mineru",)
                )
                if len(markdown_records) != 1:
                    raise ValueError("MinerU webpage markdown identity is ambiguous")
                markdown_path = PurePosixPath(markdown_records[0].relative_path)
                markdown = self._read(ids, markdown_records[0]).decode("utf-8").strip()
                if not markdown:
                    raise ValueError("MinerU webpage markdown is empty")
                representations.append(
                    SegmentRepresentation(
                        segment_id=markdown_path.parts[1],
                        source_format="derived",
                        source_file="full.md",
                        blocks=[{"type": "text", "markdown": markdown}],
                        page_map={},
                        core_original_pages=frozenset(),
                    )
                )
            if not representations:
                raise ValueError("MinerU normalization input is missing")
            return MinerUNormalizationInputs(tuple(representations), assets)
        except PipelineStageFailure:
            raise
        except (ArtifactStoreError, OSError, TypeError, ValueError, json.JSONDecodeError):
            raise PipelineStageFailure(
                KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED,
                retryable=False,
            ) from None

    def _read(self, ids: ArtifactIds, artifact: CheckpointArtifact) -> bytes:
        reference = ArtifactReference(
            ids,
            PurePosixPath(artifact.relative_path),
            artifact.size_bytes,
            artifact.sha256,
        )
        with self.store.open_verified(reference) as source:
            return source.read()


class NormalizationPipelineStageRunner:
    def __init__(
        self,
        store: ArtifactStore,
        source_loader: MinerUSourceLoader | None = None,
    ) -> None:
        self.store = store
        self.loader = MinerUArtifactLoader(store, source_loader)

    async def advance(self, job: PipelineJob) -> PipelineAdvance:
        if job.stage != IngestionStage.ARTIFACTS_SAVED:
            raise PipelineStageFailure(
                KnowledgeErrorCategory.MINERU_OUTPUT_INVALID,
                retryable=False,
            )
        checkpoint = _stage_checkpoint(job, IngestionStage.ARTIFACTS_SAVED)
        try:
            inputs = self.loader.load(job, checkpoint)
            result = MinerUNormalizer(job.version_id, inputs.assets).normalize(
                inputs.representations
            )
            ledger = build_initial_coverage(result.blocks, result.overlap_observations)
            records = NormalizationArtifactWriter(self.store).write(
                ArtifactIds(job.knowledge_base_id, job.document_id, job.version_id),
                result.blocks,
                ledger,
            )
        except PipelineStageFailure:
            raise
        except MinerUNormalizationError as error:
            raise PipelineStageFailure(error.category, retryable=False) from None
        except (ArtifactStoreError, OSError, TypeError, ValueError):
            raise PipelineStageFailure(
                KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED,
                retryable=False,
            ) from None
        artifacts = _merge_checkpoint_artifacts(
            checkpoint.artifacts,
            records.normalized_blocks,
            records.coverage,
            records.manifest,
        )
        return PipelineAdvance(
            next_stage=IngestionStage.NORMALIZED,
            progress=70,
            checkpoint=IngestionCheckpoint(
                stage=IngestionStage.NORMALIZED,
                artifacts=artifacts,
                counts={
                    **checkpoint.counts,
                    "blockCount": len(result.blocks),
                },
            ),
        )


class ChunkingPipelineStageRunner:
    def __init__(self, store: ArtifactStore) -> None:
        self.store = store
        self.loader = PipelineArtifactLoader(store)

    async def advance(self, job: PipelineJob) -> PipelineAdvance:
        if job.stage != IngestionStage.NORMALIZED:
            raise PipelineStageFailure(KnowledgeErrorCategory.COVERAGE_INCOMPLETE, retryable=False)
        checkpoint = _stage_checkpoint(job, IngestionStage.NORMALIZED)
        try:
            state = self.loader.load_normalized(job, checkpoint)
            chunks = KnowledgeChunker(job.version_id).chunk(state.blocks)
            ledger = update_chunk_coverage(state.ledger, state.blocks, chunks)
            records = ChunkArtifactWriter(self.store).write(
                ArtifactIds(job.knowledge_base_id, job.document_id, job.version_id),
                chunks,
                ledger,
            )
        except PipelineStageFailure:
            raise
        except ChunkingError:
            raise PipelineStageFailure(
                KnowledgeErrorCategory.COVERAGE_INCOMPLETE,
                retryable=False,
            ) from None
        except (ArtifactStoreError, OSError, TypeError, ValueError):
            raise PipelineStageFailure(
                KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED,
                retryable=False,
            ) from None
        artifacts = _merge_checkpoint_artifacts(
            checkpoint.artifacts,
            records.chunks,
            records.coverage,
            records.manifest,
        )
        return PipelineAdvance(
            next_stage=IngestionStage.CHUNKED,
            progress=75,
            checkpoint=IngestionCheckpoint(
                stage=IngestionStage.CHUNKED,
                artifacts=artifacts,
                counts={**checkpoint.counts, "chunkCount": len(chunks)},
            ),
        )


class _EmbeddingStagePort(Protocol):
    async def embed(
        self,
        job_id: UUID,
        batch_name: str,
        chunks: tuple[KnowledgeChunk, ...],
        blocks: tuple[NormalizedBlock, ...],
        *,
        cached: EmbeddingCacheRecord | None = None,
    ) -> EmbeddingStageResult: ...


class EmbeddingPipelineStageRunner:
    def __init__(
        self,
        store: ArtifactStore,
        stage: _EmbeddingStagePort | None = None,
        *,
        stage_factory: Callable[[PipelineJob], _EmbeddingStagePort] | None = None,
    ) -> None:
        if (stage is None) == (stage_factory is None):
            raise ValueError("provide exactly one embedding stage owner")
        self.store = store
        self.stage = stage
        self.stage_factory = stage_factory
        self.loader = PipelineArtifactLoader(store)
        self.cache = EmbeddingRecoveryCache(store.root)

    async def advance(self, job: PipelineJob) -> PipelineAdvance:
        if job.stage != IngestionStage.CHUNKED:
            raise PipelineStageFailure(KnowledgeErrorCategory.COVERAGE_INCOMPLETE, retryable=False)
        checkpoint = _stage_checkpoint(job, IngestionStage.CHUNKED)
        try:
            state = self.loader.load_chunked(job, checkpoint)
            if self.stage is not None:
                stage = self.stage
            elif self.stage_factory is not None:
                stage = self.stage_factory(job)
            else:
                raise RuntimeError("embedding stage owner is unavailable")
            result = await stage.embed(
                job.id,
                "version",
                state.chunks,
                state.blocks,
                cached=self.cache.discover(job.id, "version"),
            )
            ledger = update_embedding_coverage(
                state.ledger,
                state.chunks,
                state.blocks,
                result.batch,
            )
            ids = ArtifactIds(job.knowledge_base_id, job.document_id, job.version_id)
            coverage_record = self.store.write_immutable(
                ids,
                PurePosixPath("manifests/coverage.embedded.json"),
                BytesIO(coverage_json(ledger)),
            )
            manifest_record = self.store.write_immutable(
                ids,
                PurePosixPath("manifests/embedding.json"),
                BytesIO(
                    (
                        json.dumps(
                            {
                                "artifacts": [coverage_record.as_json()],
                                "cacheSha256": result.cache_record.sha256,
                                "schemaVersion": 1,
                            },
                            ensure_ascii=False,
                            separators=(",", ":"),
                            sort_keys=True,
                        )
                        + "\n"
                    ).encode()
                ),
            )
        except PipelineStageFailure:
            raise
        except Exception as error:  # noqa: BLE001 -- provider details map to safe categories.
            raise _embedding_stage_failure(error) from None
        vector_names = tuple(
            name
            for name, values in (
                ("text_dense", result.batch.text_dense),
                ("text_sparse", result.batch.text_sparse),
                ("multimodal_dense", result.batch.multimodal_dense),
            )
            if values
        )
        return PipelineAdvance(
            next_stage=IngestionStage.EMBEDDED,
            progress=85,
            checkpoint=IngestionCheckpoint(
                stage=IngestionStage.EMBEDDED,
                artifacts=_merge_checkpoint_artifacts(
                    checkpoint.artifacts,
                    coverage_record,
                    manifest_record,
                ),
                counts=checkpoint.counts,
                vector_names=vector_names,
                embedding_cache_sha256=result.cache_record.sha256,
            ),
        )


class _IndexingStagePort(Protocol):
    async def index(
        self,
        source: IndexingSource,
        chunks: tuple[KnowledgeChunk, ...],
        blocks: tuple[NormalizedBlock, ...],
        embeddings: EmbeddingBatch,
    ) -> IndexingResult: ...


class _IndexingSourceLoaderPort(Protocol):
    async def load(self, job: PipelineJob) -> IndexingSource: ...


class IndexingSourceLoader:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self.session_factory = session_factory

    async def load(self, job: PipelineJob) -> IndexingSource:
        async with self.session_factory() as session:
            version = await session.scalar(
                select(KnowledgeDocumentVersion).where(
                    KnowledgeDocumentVersion.id == job.version_id,
                    KnowledgeDocumentVersion.document_id == job.document_id,
                )
            )
            document = await session.scalar(
                select(KnowledgeDocument).where(
                    KnowledgeDocument.id == job.document_id,
                    KnowledgeDocument.knowledge_base_id == job.knowledge_base_id,
                )
            )
        if version is None or document is None:
            raise PipelineStageFailure(
                KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED,
                retryable=False,
            )
        return IndexingSource(
            knowledge_base_id=job.knowledge_base_id,
            document_id=job.document_id,
            version_id=job.version_id,
            source_kind=job.source_kind,
            source_filename=job.display_name,
            source_mime_type=version.source_mime_type,
            source_sha256=version.source_sha256,
            mineru_model=version.mineru_model,
            mineru_output_version=version.mineru_output_version,
            created_at=version.created_at,
        )


class _VerificationStorePort(Protocol):
    async def verify_points(
        self, knowledge_base_id: UUID, point_ids: tuple[UUID, ...]
    ) -> PointVerification: ...


class IndexingPipelineStageRunner:
    def __init__(
        self,
        store: ArtifactStore,
        stage: _IndexingStagePort,
        source_loader: _IndexingSourceLoaderPort,
        *,
        vector_store: _VerificationStorePort | None = None,
    ) -> None:
        self.store = store
        self.stage = stage
        self.source_loader = source_loader
        self.vector_store = vector_store
        self.loader = PipelineArtifactLoader(store)
        self.cache = EmbeddingRecoveryCache(store.root)

    async def advance(self, job: PipelineJob) -> PipelineAdvance:
        if job.stage == IngestionStage.QDRANT_STAGED:
            return await self._verify_coverage(job)
        if job.stage == IngestionStage.COVERAGE_VERIFIED:
            checkpoint = _stage_checkpoint(job, IngestionStage.COVERAGE_VERIFIED)
            try:
                summary = CoverageSummary(
                    checkpoint.counts["blockCount"],
                    checkpoint.counts["chunkCount"],
                    checkpoint.counts["pointCount"],
                )
            except (KeyError, TypeError, ValueError):
                raise PipelineStageFailure(
                    KnowledgeErrorCategory.COVERAGE_INCOMPLETE,
                    retryable=False,
                ) from None
            return PipelineAdvance(
                next_stage=IngestionStage.PUBLISHED,
                progress=100,
                checkpoint=IngestionCheckpoint(stage=IngestionStage.PUBLISHED),
                publication=summary,
            )
        if job.stage != IngestionStage.EMBEDDED:
            raise PipelineStageFailure(KnowledgeErrorCategory.COVERAGE_INCOMPLETE, retryable=False)
        checkpoint = _stage_checkpoint(job, IngestionStage.EMBEDDED)
        try:
            state = self.loader.load_embedded(job, checkpoint)
            cache_record = _embedding_cache_record(self.store, job, checkpoint)
            embeddings = self.cache.load(cache_record)
            source = await self.source_loader.load(job)
            result = await self.stage.index(source, state.chunks, state.blocks, embeddings)
            ledger = update_indexing_coverage(state.ledger, result.points)
            ids = ArtifactIds(job.knowledge_base_id, job.document_id, job.version_id)
            management_record = prepare_initial_snapshot(
                self.store, ids, result.points, state.blocks
            )
            coverage_record = self.store.write_immutable(
                ids,
                PurePosixPath("manifests/coverage.indexed.json"),
                BytesIO(coverage_json(ledger)),
            )
            manifest_record = self.store.write_immutable(
                ids,
                PurePosixPath("manifests/indexing.json"),
                BytesIO(
                    (
                        json.dumps(
                            {
                                "artifacts": [coverage_record.as_json()],
                                "pointIds": [str(item.point_id) for item in result.points],
                                "schemaVersion": 1,
                            },
                            ensure_ascii=False,
                            separators=(",", ":"),
                            sort_keys=True,
                        )
                        + "\n"
                    ).encode()
                ),
            )
        except PipelineStageFailure:
            raise
        except Exception as error:  # noqa: BLE001 -- Qdrant details map to safe categories.
            raise _indexing_stage_failure(error) from None
        vector_names = tuple(sorted({name for point in result.points for name in point.vectors}))
        return PipelineAdvance(
            next_stage=IngestionStage.QDRANT_STAGED,
            progress=92,
            checkpoint=IngestionCheckpoint(
                stage=IngestionStage.QDRANT_STAGED,
                artifacts=_merge_checkpoint_artifacts(
                    checkpoint.artifacts,
                    coverage_record,
                    manifest_record,
                    management_record,
                ),
                counts={**checkpoint.counts, "pointCount": len(result.points)},
                vector_names=vector_names,
                point_ids=tuple(item.point_id for item in result.points),
                embedding_cache_sha256=checkpoint.embedding_cache_sha256,
            ),
        )

    async def _verify_coverage(self, job: PipelineJob) -> PipelineAdvance:
        if self.vector_store is None:
            raise PipelineStageFailure(
                KnowledgeErrorCategory.QDRANT_UNAVAILABLE,
                retryable=True,
            )
        checkpoint = _stage_checkpoint(job, IngestionStage.QDRANT_STAGED)
        try:
            state = self.loader.load_indexed(job, checkpoint)
            cache_record = _embedding_cache_record(self.store, job, checkpoint)
            embeddings = self.cache.load(cache_record)
            source = await self.source_loader.load(job)
            points = build_knowledge_points(source, state.chunks, state.blocks, embeddings)
            point_ids = tuple(item.point_id for item in points)
            if point_ids != checkpoint.point_ids:
                raise CoverageIncompleteError()
            verification = await self.vector_store.verify_points(
                job.knowledge_base_id,
                point_ids,
            )
            summary = CoverageVerifier().verify(
                version_id=job.version_id,
                ledger=state.ledger,
                blocks=state.blocks,
                chunks=state.chunks,
                points=points,
                embeddings=embeddings,
                verification=verification,
                artifacts_verified=True,
            )
            source_hash = job.checkpoint_json.get("artifactManifestSha256")
            if not isinstance(source_hash, str):
                raise CoverageIncompleteError()
            preview_records = prepare_preview_artifacts(
                self.store,
                ArtifactIds(job.knowledge_base_id, job.document_id, job.version_id),
                source_hash,
                tuple(
                    ArtifactRecord(
                        PurePosixPath(item.relative_path),
                        mimetypes.guess_type(item.relative_path)[0] or "application/octet-stream",
                        "pipeline",
                        item.size_bytes,
                        item.sha256,
                    )
                    for item in checkpoint.artifacts
                ),
            )
            publication_record = write_publication_manifest(
                self.store,
                ArtifactIds(job.knowledge_base_id, job.document_id, job.version_id),
                source_hash,
                preview_records
                + tuple(
                    ArtifactRecord(
                        PurePosixPath(item.relative_path),
                        mimetypes.guess_type(item.relative_path)[0] or "application/octet-stream",
                        "pipeline",
                        item.size_bytes,
                        item.sha256,
                    )
                    for item in checkpoint.artifacts
                ),
            )
            cache_record.path.unlink(missing_ok=True)
        except PipelineStageFailure:
            raise
        except CoverageIncompleteError:
            raise PipelineStageFailure(
                KnowledgeErrorCategory.COVERAGE_INCOMPLETE,
                retryable=False,
            ) from None
        except Exception as error:  # noqa: BLE001 -- Qdrant details map to safe categories.
            raise _indexing_stage_failure(error) from None
        return PipelineAdvance(
            next_stage=IngestionStage.COVERAGE_VERIFIED,
            progress=97,
            checkpoint=IngestionCheckpoint(
                stage=IngestionStage.COVERAGE_VERIFIED,
                artifacts=_merge_checkpoint_artifacts(
                    checkpoint.artifacts, *preview_records, publication_record
                ),
                counts={
                    "blockCount": summary.block_count,
                    "chunkCount": summary.chunk_count,
                    "pointCount": summary.point_count,
                },
                vector_names=checkpoint.vector_names,
                point_ids=checkpoint.point_ids,
            ),
        )


@dataclass(frozen=True, slots=True)
class ChunkedPipelineState:
    blocks: tuple[NormalizedBlock, ...]
    chunks: tuple[KnowledgeChunk, ...]
    ledger: CoverageLedger


@dataclass(frozen=True, slots=True)
class NormalizedPipelineState:
    blocks: tuple[NormalizedBlock, ...]
    ledger: CoverageLedger


class PipelineArtifactLoader:
    def __init__(self, store: ArtifactStore) -> None:
        self.store = store

    def load_chunked(
        self, job: PipelineJob, checkpoint: IngestionCheckpoint
    ) -> ChunkedPipelineState:
        try:
            blocks = tuple(
                NormalizedBlock.model_validate(value)
                for value in self._json_lines(job, checkpoint, "derived/normalized-blocks.jsonl")
            )
            chunks = tuple(
                KnowledgeChunk.model_validate(value)
                for value in self._json_lines(job, checkpoint, "derived/chunks.jsonl")
            )
            raw_ledger = self._json(job, checkpoint, "manifests/coverage.chunked.json")
            if "schemaVersion" in raw_ledger:
                raw_ledger["schema_version"] = raw_ledger.pop("schemaVersion")
            ledger = CoverageLedger.model_validate(raw_ledger)
            if not blocks or not ledger.entries:
                raise ValueError("chunked recovery artifacts are empty")
            return ChunkedPipelineState(blocks, chunks, ledger)
        except PipelineStageFailure:
            raise
        except (json.JSONDecodeError, TypeError, ValueError):
            raise PipelineStageFailure(
                KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED,
                retryable=False,
            ) from None

    def load_normalized(
        self, job: PipelineJob, checkpoint: IngestionCheckpoint
    ) -> NormalizedPipelineState:
        try:
            blocks = tuple(
                NormalizedBlock.model_validate(value)
                for value in self._json_lines(job, checkpoint, "derived/normalized-blocks.jsonl")
            )
            raw_ledger = self._json(job, checkpoint, "manifests/coverage.json")
            if "schemaVersion" in raw_ledger:
                raw_ledger["schema_version"] = raw_ledger.pop("schemaVersion")
            ledger = CoverageLedger.model_validate(raw_ledger)
            if not blocks or not ledger.entries:
                raise ValueError("normalized recovery artifacts are empty")
            return NormalizedPipelineState(blocks, ledger)
        except PipelineStageFailure:
            raise
        except (json.JSONDecodeError, TypeError, ValueError):
            raise PipelineStageFailure(
                KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED,
                retryable=False,
            ) from None

    def load_embedded(
        self, job: PipelineJob, checkpoint: IngestionCheckpoint
    ) -> ChunkedPipelineState:
        try:
            blocks = tuple(
                NormalizedBlock.model_validate(value)
                for value in self._json_lines(job, checkpoint, "derived/normalized-blocks.jsonl")
            )
            chunks = tuple(
                KnowledgeChunk.model_validate(value)
                for value in self._json_lines(job, checkpoint, "derived/chunks.jsonl")
            )
            raw_ledger = self._json(job, checkpoint, "manifests/coverage.embedded.json")
            if "schemaVersion" in raw_ledger:
                raw_ledger["schema_version"] = raw_ledger.pop("schemaVersion")
            ledger = CoverageLedger.model_validate(raw_ledger)
            if not blocks or not ledger.entries:
                raise ValueError("embedded recovery artifacts are empty")
            return ChunkedPipelineState(blocks, chunks, ledger)
        except PipelineStageFailure:
            raise
        except (json.JSONDecodeError, TypeError, ValueError):
            raise PipelineStageFailure(
                KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED,
                retryable=False,
            ) from None

    def load_indexed(
        self, job: PipelineJob, checkpoint: IngestionCheckpoint
    ) -> ChunkedPipelineState:
        try:
            blocks = tuple(
                NormalizedBlock.model_validate(value)
                for value in self._json_lines(job, checkpoint, "derived/normalized-blocks.jsonl")
            )
            chunks = tuple(
                KnowledgeChunk.model_validate(value)
                for value in self._json_lines(job, checkpoint, "derived/chunks.jsonl")
            )
            raw_ledger = self._json(job, checkpoint, "manifests/coverage.indexed.json")
            if "schemaVersion" in raw_ledger:
                raw_ledger["schema_version"] = raw_ledger.pop("schemaVersion")
            ledger = CoverageLedger.model_validate(raw_ledger)
            if not blocks or not ledger.entries:
                raise ValueError("indexed recovery artifacts are empty")
            return ChunkedPipelineState(blocks, chunks, ledger)
        except PipelineStageFailure:
            raise
        except (json.JSONDecodeError, TypeError, ValueError):
            raise PipelineStageFailure(
                KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED,
                retryable=False,
            ) from None

    def _json_lines(
        self, job: PipelineJob, checkpoint: IngestionCheckpoint, relative_path: str
    ) -> tuple[object, ...]:
        data = self._read(job, checkpoint, relative_path)
        return tuple(json.loads(line) for line in data.splitlines() if line.strip())

    def _json(
        self, job: PipelineJob, checkpoint: IngestionCheckpoint, relative_path: str
    ) -> dict[str, object]:
        value = json.loads(self._read(job, checkpoint, relative_path))
        if not isinstance(value, dict):
            raise TypeError("pipeline artifact must be an object")
        return value

    def _read(self, job: PipelineJob, checkpoint: IngestionCheckpoint, relative_path: str) -> bytes:
        try:
            artifact = next(
                item for item in checkpoint.artifacts if item.relative_path == relative_path
            )
        except StopIteration:
            raise PipelineStageFailure(
                KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED,
                retryable=False,
            ) from None
        reference = ArtifactReference(
            ArtifactIds(job.knowledge_base_id, job.document_id, job.version_id),
            PurePosixPath(artifact.relative_path),
            artifact.size_bytes,
            artifact.sha256,
        )
        try:
            with self.store.open_verified(reference) as source:
                return source.read()
        except (ArtifactStoreError, OSError):
            raise PipelineStageFailure(
                KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED,
                retryable=False,
            ) from None


class PipelineCheckpointVerifier:
    def __init__(self, store: ArtifactStore) -> None:
        self.store = store

    def validate(self, job: PipelineJob) -> None:
        try:
            raw_stages = job.checkpoint_json.get("pipelineStages", {})
            if not isinstance(raw_stages, dict):
                raise TypeError("pipeline checkpoints are invalid")
            raw_checkpoint = raw_stages.get(job.stage.value)
            if raw_checkpoint is None:
                return
            if not isinstance(raw_checkpoint, dict):
                raise TypeError("pipeline checkpoint is invalid")
            ids = ArtifactIds(job.knowledge_base_id, job.document_id, job.version_id)
            checkpoint = IngestionCheckpoint.model_validate(raw_checkpoint)
            if checkpoint.stage != job.stage:
                raise ValueError("pipeline checkpoint identity mismatch")
            for artifact in checkpoint.artifacts:
                reference = ArtifactReference(
                    ids,
                    PurePosixPath(artifact.relative_path),
                    artifact.size_bytes,
                    artifact.sha256,
                )
                with self.store.open_verified(reference) as source:
                    source.read(1)
            if checkpoint.embedding_cache_sha256 is not None:
                self._validate_embedding_cache(job.id, checkpoint.embedding_cache_sha256)
        except PipelineStageFailure:
            raise
        except (ArtifactStoreError, OSError, TypeError, ValueError):
            raise PipelineStageFailure(
                KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED,
                retryable=False,
            ) from None

    def _validate_embedding_cache(self, job_id: UUID, expected_sha256: str) -> None:
        directory = self.store.root / "staging" / str(job_id) / "embedding-batches"
        candidates = (
            tuple(item for item in directory.iterdir() if item.is_file() and not item.is_symlink())
            if directory.is_dir() and not directory.is_symlink()
            else ()
        )
        if len(candidates) != 1:
            raise ValueError("embedding cache identity is ambiguous")
        digest = hashlib.sha256(candidates[0].read_bytes()).hexdigest()
        if digest != expected_sha256:
            raise ValueError("embedding cache integrity check failed")


class KnowledgePipeline:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        runner: PipelineStageRunner,
        checkpoint_verifier: PipelineCheckpointVerifier,
    ) -> None:
        self.session_factory = session_factory
        self.runner = runner
        self.checkpoint_verifier = checkpoint_verifier

    async def run(self, job_id: UUID) -> None:
        lock_key = _advisory_lock_key(job_id)
        async with self.session_factory() as claim_session:
            acquired = bool(await claim_session.scalar(select(func.pg_try_advisory_lock(lock_key))))
            if not acquired:
                return
            try:
                # Keep the physical connection until this session-level claim
                # is unlocked. No document/catalog row is locked here.
                job = await self._claim(job_id)
                if job is None:
                    return
                try:
                    self.checkpoint_verifier.validate(job)
                except PipelineStageFailure as error:
                    await self._persist_failure(job, error)
                    return
                for _ in range(16):
                    if not await self._attempt_is_current(job):
                        return
                    try:
                        advance = await self.runner.advance(job)
                        job = await self._persist_advance(job, advance)
                    except PipelineStageFailure as error:
                        await self._persist_failure(job, error)
                        return
                    except Exception:
                        await self._persist_failure(
                            job,
                            PipelineStageFailure(
                                KnowledgeErrorCategory.COVERAGE_INCOMPLETE,
                                retryable=False,
                            ),
                        )
                        raise
                    if job.stage == IngestionStage.PUBLISHED:
                        return
                raise RuntimeError("knowledge pipeline exceeded its stage budget")
            finally:
                await claim_session.scalar(select(func.pg_advisory_unlock(lock_key)))

    async def _attempt_is_current(self, current: PipelineJob) -> bool:
        async with self.session_factory() as session:
            job = await session.get(KnowledgeIngestionJob, current.id)
            return bool(
                job is not None
                and job.generation == current.generation
                and job.cancel_requested_at is None
                and job.stage
                not in {
                    IngestionStage.CANCELED,
                    IngestionStage.CANCEL_REQUESTED,
                    IngestionStage.TERMINAL_FAILED,
                }
            )

    async def _claim(self, job_id: UUID) -> PipelineJob | None:
        async with self.session_factory.begin() as session:
            job = await session.scalar(
                select(KnowledgeIngestionJob)
                .where(KnowledgeIngestionJob.id == job_id)
                .with_for_update(skip_locked=True)
            )
            if (
                job is None
                or job.cancel_requested_at is not None
                or job.stage
                in {
                    IngestionStage.CANCEL_REQUESTED,
                    IngestionStage.CANCELED,
                    IngestionStage.PUBLISHED,
                    IngestionStage.DUPLICATE,
                    IngestionStage.ACTION_REQUIRED,
                    IngestionStage.RETRYABLE_FAILED,
                    IngestionStage.TERMINAL_FAILED,
                }
                or job.document_id is None
                or job.version_id is None
            ):
                return None
            if job.started_at is None:
                job.started_at = await session.scalar(select(func.now()))
            return _pipeline_job(job)

    async def _persist_advance(self, current: PipelineJob, advance: PipelineAdvance) -> PipelineJob:
        async with self.session_factory.begin() as session:
            job = await session.scalar(
                select(KnowledgeIngestionJob)
                .where(KnowledgeIngestionJob.id == current.id)
                .with_for_update()
            )
            if (
                job is None
                or job.generation != current.generation
                or job.cancel_requested_at is not None
            ):
                raise PipelineStageFailure(
                    KnowledgeErrorCategory.COVERAGE_INCOMPLETE, retryable=False
                )
            persisted_stage = IngestionStage(job.stage)
            if persisted_stage == current.stage:
                assert_transition(current.stage, advance.next_stage)
            elif persisted_stage != advance.next_stage:
                raise PipelineStageFailure(
                    KnowledgeErrorCategory.COVERAGE_INCOMPLETE, retryable=False
                )
            if advance.next_stage == IngestionStage.PUBLISHED:
                assert advance.publication is not None
                await self._publish(session, job, advance.publication)
            else:
                stages = job.checkpoint_json.get("pipelineStages", {})
                if not isinstance(stages, dict):
                    raise PipelineStageFailure(
                        KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED,
                        retryable=False,
                    )
                job.checkpoint_json = {
                    **job.checkpoint_json,
                    "pipelineStages": {
                        **stages,
                        advance.next_stage.value: advance.checkpoint.model_dump(mode="json"),
                    },
                }
                job.stage = advance.next_stage
                job.progress = max(job.progress, advance.progress)
                job.safe_error_category = None
            job.checkpoint_json = {
                **job.checkpoint_json,
                "processingLogs": [
                    *job.checkpoint_json.get("processingLogs", []),
                    {
                        "time": datetime.now(UTC).isoformat(),
                        "stage": advance.next_stage.value,
                        "attempt": job.attempt,
                    },
                ],
            }
            await session.flush()
            await session.refresh(job)
            return _pipeline_job(job)

    async def _publish(
        self,
        session: AsyncSession,
        job: KnowledgeIngestionJob,
        summary: CoverageSummary,
    ) -> None:
        if job.document_id is None or job.version_id is None:
            raise PipelineStageFailure(KnowledgeErrorCategory.COVERAGE_INCOMPLETE, retryable=False)
        document = await session.scalar(
            select(KnowledgeDocument)
            .where(
                KnowledgeDocument.id == job.document_id,
                KnowledgeDocument.knowledge_base_id == job.knowledge_base_id,
            )
            .with_for_update()
        )
        version = await session.scalar(
            select(KnowledgeDocumentVersion)
            .where(
                KnowledgeDocumentVersion.id == job.version_id,
                KnowledgeDocumentVersion.document_id == job.document_id,
            )
            .with_for_update()
        )
        if (
            document is None
            or version is None
            or version.publish_state != VersionPublishState.PENDING
        ):
            raise PipelineStageFailure(KnowledgeErrorCategory.COVERAGE_INCOMPLETE, retryable=False)
        now = await session.scalar(select(func.now()))
        if now is None:
            raise RuntimeError("database clock unavailable")
        current = _pipeline_job(job)
        checkpoint = _stage_checkpoint(current, IngestionStage.COVERAGE_VERIFIED)
        management_artifact = next(
            (
                item
                for item in checkpoint.artifacts
                if item.relative_path == "manifests/management.json"
            ),
            None,
        )
        if management_artifact is None:
            raise PipelineStageFailure(KnowledgeErrorCategory.COVERAGE_INCOMPLETE, retryable=False)
        publication_artifact = next(
            (
                item
                for item in checkpoint.artifacts
                if item.relative_path == "manifests/publication.json"
            ),
            None,
        )
        if publication_artifact is None:
            raise PipelineStageFailure(KnowledgeErrorCategory.COVERAGE_INCOMPLETE, retryable=False)
        await seed_initial_revision(
            session,
            self.checkpoint_verifier.store,
            ArtifactReference(
                ArtifactIds(job.knowledge_base_id, document.id, version.id),
                PurePosixPath(management_artifact.relative_path),
                management_artifact.size_bytes,
                management_artifact.sha256,
            ),
            summary.chunk_count,
        )
        if document.current_version_id is not None:
            previous = await session.get(
                KnowledgeDocumentVersion, document.current_version_id, with_for_update=True
            )
            if previous is not None and previous.publish_state == VersionPublishState.PUBLISHED:
                previous.publish_state = VersionPublishState.SUPERSEDED
        version.block_count = summary.block_count
        version.chunk_count = summary.chunk_count
        version.point_count = summary.point_count
        version.publish_state = VersionPublishState.PUBLISHED
        version.artifact_manifest_sha256 = publication_artifact.sha256
        version.published_at = now
        document.current_version_id = version.id
        document.state = DocumentState.ACTIVE
        job.stage = IngestionStage.PUBLISHED
        job.progress = 100
        job.safe_error_category = None
        job.full_source_url_private = None
        job.terminal_at = now
        job.finished_at = now

    async def _persist_failure(self, current: PipelineJob, error: PipelineStageFailure) -> None:
        async with self.session_factory.begin() as session:
            job = await session.scalar(
                select(KnowledgeIngestionJob)
                .where(KnowledgeIngestionJob.id == current.id)
                .with_for_update()
            )
            if (
                job is None
                or job.stage != current.stage
                or job.generation != current.generation
                or job.cancel_requested_at is not None
            ):
                return
            job.checkpoint_json = {
                **job.checkpoint_json,
                "resumeStage": current.stage.value,
            }
            job.stage = (
                IngestionStage.RETRYABLE_FAILED
                if error.retryable
                else IngestionStage.TERMINAL_FAILED
            )
            job.safe_error_category = error.category
            job.finished_at = datetime.now(UTC)
            job.checkpoint_json = {
                **job.checkpoint_json,
                "processingLogs": [
                    *job.checkpoint_json.get("processingLogs", []),
                    {
                        "time": job.finished_at.isoformat(),
                        "stage": job.stage.value,
                        "attempt": job.attempt,
                        "errorCategory": error.category.value,
                    },
                ],
            }
            if not error.retryable:
                now = await session.scalar(select(func.now()))
                job.terminal_at = now
                job.full_source_url_private = None


def _pipeline_job(job: KnowledgeIngestionJob) -> PipelineJob:
    if job.document_id is None or job.version_id is None:
        raise ValueError("pipeline job lacks ownership IDs")
    return PipelineJob(
        id=job.id,
        knowledge_base_id=job.knowledge_base_id,
        document_id=job.document_id,
        version_id=job.version_id,
        stage=IngestionStage(job.stage),
        attempt=job.attempt,
        generation=job.generation,
        checkpoint_json=dict(job.checkpoint_json),
        source_kind=SourceKind(job.source_kind),
        display_name=job.display_name,
        source_url_sha256=job.source_url_sha256,
        full_source_url_private=(
            SecretStr(job.full_source_url_private) if job.full_source_url_private else None
        ),
    )


def _advisory_lock_key(job_id: UUID) -> int:
    return int.from_bytes(job_id.bytes[:8], byteorder="big", signed=True)


def _stage_checkpoint(job: PipelineJob, stage: IngestionStage) -> IngestionCheckpoint:
    raw_stages = job.checkpoint_json.get("pipelineStages")
    raw = raw_stages.get(stage.value) if isinstance(raw_stages, dict) else None
    try:
        checkpoint = IngestionCheckpoint.model_validate(raw)
    except (TypeError, ValueError):
        raise PipelineStageFailure(
            KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED,
            retryable=False,
        ) from None
    if checkpoint.stage != stage:
        raise PipelineStageFailure(
            KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED,
            retryable=False,
        )
    return checkpoint


def _merge_checkpoint_artifacts(
    current: tuple[CheckpointArtifact, ...], *records: _ArtifactRecordPort
) -> tuple[CheckpointArtifact, ...]:
    values = {item.relative_path: item for item in current}
    for value in records:
        relative_path = value.relative_path
        size_bytes = value.size_bytes
        sha256 = value.sha256
        if not isinstance(relative_path, PurePosixPath):
            raise TypeError("stage artifact path is invalid")
        artifact = CheckpointArtifact(
            relative_path=str(relative_path),
            size_bytes=size_bytes,
            sha256=sha256,
        )
        previous = values.get(artifact.relative_path)
        if previous is not None and previous != artifact:
            raise ValueError("stage artifact changed across checkpoints")
        values[artifact.relative_path] = artifact
    return tuple(values[name] for name in sorted(values))


class _ArtifactRecordPort(Protocol):
    @property
    def relative_path(self) -> PurePosixPath: ...

    @property
    def size_bytes(self) -> int: ...

    @property
    def sha256(self) -> str: ...


def _embedding_stage_failure(error: Exception) -> PipelineStageFailure:
    category = getattr(error, "category", KnowledgeErrorCategory.COVERAGE_INCOMPLETE)
    if not isinstance(category, KnowledgeErrorCategory):
        category = KnowledgeErrorCategory.COVERAGE_INCOMPLETE
    return PipelineStageFailure(
        category,
        retryable=category
        in {
            KnowledgeErrorCategory.OPENAI_RATE_LIMITED,
            KnowledgeErrorCategory.OPENAI_UNAVAILABLE,
            KnowledgeErrorCategory.OPENROUTER_RATE_LIMITED,
            KnowledgeErrorCategory.OPENROUTER_UNAVAILABLE,
        },
    )


def _embedding_cache_record(
    store: ArtifactStore,
    job: PipelineJob,
    checkpoint: IngestionCheckpoint,
) -> EmbeddingCacheRecord:
    expected_sha = checkpoint.embedding_cache_sha256
    path = store.root / "staging" / str(job.id) / "embedding-batches" / "version.json"
    if expected_sha is None or not path.is_file() or path.is_symlink():
        raise PipelineStageFailure(
            KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED,
            retryable=False,
        )
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected_sha:
        raise PipelineStageFailure(
            KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED,
            retryable=False,
        )
    return EmbeddingCacheRecord(job.id, "version", path, len(data), expected_sha)


def _indexing_stage_failure(error: Exception) -> PipelineStageFailure:
    category = getattr(error, "category", KnowledgeErrorCategory.COVERAGE_INCOMPLETE)
    if not isinstance(category, KnowledgeErrorCategory):
        category = KnowledgeErrorCategory.COVERAGE_INCOMPLETE
    return PipelineStageFailure(
        category,
        retryable=category
        in {
            KnowledgeErrorCategory.QDRANT_UNAVAILABLE,
            KnowledgeErrorCategory.QDRANT_WRITE_FAILED,
        },
    )


def compose_knowledge_worker(
    session_factory: async_sessionmaker[AsyncSession],
    store: ArtifactStore,
    integrations: KnowledgeIntegrations,
    *,
    concurrency: int,
    shutdown_grace_seconds: float = 10.0,
) -> KnowledgeWorker:
    cache = EmbeddingRecoveryCache(store.root)

    def embedding_stage(job: PipelineJob) -> EmbeddingStage:
        ids = ArtifactIds(job.knowledge_base_id, job.document_id, job.version_id)

        def load_asset(
            block: NormalizedBlock,
        ) -> tuple[bytes, Literal["image/png", "image/jpeg", "image/webp"]]:
            if len(block.asset_refs) != 1:
                raise ValueError("visual boundary must resolve to exactly one asset")
            asset = block.asset_refs[0]
            reference = ArtifactReference(
                ids,
                PurePosixPath(asset.relative_path),
                asset.size_bytes,
                asset.sha256,
            )
            with store.open_verified(reference) as source:
                data = source.read()
            suffix = PurePosixPath(asset.relative_path).suffix.casefold()
            media_types: dict[str, Literal["image/png", "image/jpeg", "image/webp"]] = {
                ".png": "image/png",
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".webp": "image/webp",
            }
            media_type = media_types.get(suffix)
            if media_type is None:
                raise ValueError("visual asset media type is unsupported")
            return data, media_type

        return EmbeddingStage(
            integrations.text_embeddings,
            integrations.sparse_embeddings,
            integrations.multimodal_embeddings,
            cache,
            asset_loader=load_asset,
        )

    source_loader = MinerUSourceLoader(store)
    parse_stage = MinerUParseStage(session_factory, store, integrations.mineru)
    indexing_stage = KnowledgeIndexingStage(integrations.vector_store)
    runner = DefaultPipelineStageRunner(
        MinerUPipelineStageRunner(parse_stage, source_loader),
        NormalizationPipelineStageRunner(store, source_loader),
        ChunkingPipelineStageRunner(store),
        EmbeddingPipelineStageRunner(store, stage_factory=embedding_stage),
        IndexingPipelineStageRunner(
            store,
            indexing_stage,
            IndexingSourceLoader(session_factory),
            vector_store=integrations.vector_store,
        ),
    )
    pipeline = KnowledgePipeline(
        session_factory,
        runner,
        PipelineCheckpointVerifier(store),
    )
    deletion = KnowledgeDeletionCoordinator(session_factory, store, integrations.vector_store)
    from src.modules.knowledge.service import KnowledgeService

    document_commands = KnowledgeService(
        session_factory, store.root, integrations, max_source_bytes=store.max_source_bytes
    )
    return KnowledgeWorker(
        pipeline,
        session_factory=session_factory,
        concurrency=concurrency,
        deletion_recovery=deletion.resume_pending,
        shutdown_grace_seconds=shutdown_grace_seconds,
        revision_publisher=KnowledgeRevisionPublisher(session_factory, store.root, integrations),
        document_batch_runner=document_commands.run_document_batch,
    )
