"""Durable source -> canonical -> global generation ingestion orchestration.

The operation claim spans all short transactions and external work. Canonical,
representation, embedding, indexing and publication remain their existing owners.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import PurePosixPath
from uuid import UUID, uuid5
from zipfile import BadZipFile

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.modules.knowledge import crud
from src.modules.knowledge.artifacts.manifest import (
    CanonicalManifest,
    SourceInventory,
    SourceObject,
)
from src.modules.knowledge.artifacts.store import (
    ArtifactIds,
    ArtifactReference,
    ArtifactStore,
    ArtifactStoreError,
)
from src.modules.knowledge.enums import (
    DocumentState,
    IngestionStage,
    KnowledgeErrorCategory,
    SourceKind,
)
from src.modules.knowledge.generation import GenerationConflict, GenerationCoordinator
from src.modules.knowledge.indexing.publication_events import retire_projection
from src.modules.knowledge.ingestion.checkpoints import (
    CheckpointArtifact,
    OperationCheckpoint,
    OperationCheckpointConflict,
    assert_transition,
    load_operation_checkpoint,
    require_processable_operation,
    write_operation_checkpoint,
)
from src.modules.knowledge.ingestion.chunking.registry import ChunkingPlan
from src.modules.knowledge.ingestion.compilation.contracts import CompilationPlan
from src.modules.knowledge.ingestion.errors import PipelineStageFailure
from src.modules.knowledge.ingestion.stages.chunk import ChunkingError
from src.modules.knowledge.ingestion.stages.compile import CompilationFailed
from src.modules.knowledge.ingestion.stages.coverage import inventory_pdf_pages, source_page_gaps
from src.modules.knowledge.ingestion.stages.embed import EmbeddingRecoveryCache
from src.modules.knowledge.ingestion.stages.enrich import EnrichmentFailed, EnrichmentPlan
from src.modules.knowledge.ingestion.stages.normalize import (
    AssetReference,
    MinerUNormalizationError,
    MinerUNormalizer,
    NormalizedBlock,
)
from src.modules.knowledge.ingestion.stages.parse import MinerUParseStage, MinerUStageError
from src.modules.knowledge.ingestion.worker import KnowledgeWorker, RevisionPublisherPort
from src.modules.knowledge.integrations.qdrant import QdrantIntegrationError
from src.modules.knowledge.models import (
    KnowledgeDocument,
    KnowledgeIngestionJob,
    SourceRevision,
)
from src.modules.knowledge.publication import (
    CatalogConflict,
    GenerationNotReady,
    PublicationService,
)
from src.modules.knowledge.representation.canonical import (
    CanonicalReader,
    CanonicalWriter,
    canonical_from_normalized,
)
from src.modules.knowledge.representation.formats import (
    FormatCapability,
    NativeSource,
    format_for_name,
)
from src.modules.knowledge.representation.html import read_html_source
from src.modules.knowledge.representation.images import read_image_inventory
from src.modules.knowledge.representation.mineru import MinerUArtifactLoader, MinerUSourceLoader
from src.modules.knowledge.representation.native import project_html_source, project_native_source
from src.modules.knowledge.representation.office import read_office_source
from src.modules.knowledge.retrieval.contracts import (
    ImageLocation,
    PageLocation,
    PageRegion,
    SourceLocation,
)
from src.modules.knowledge.retrieval.profile import RepresentationProfile

logger = logging.getLogger(__name__)

_TERMINAL = frozenset(
    {
        IngestionStage.PUBLISHED,
        IngestionStage.DUPLICATE,
        IngestionStage.ACTION_REQUIRED,
        IngestionStage.RETRYABLE_FAILED,
        IngestionStage.TERMINAL_FAILED,
        IngestionStage.CANCELED,
        IngestionStage.CANCEL_REQUESTED,
    }
)


@dataclass(frozen=True, slots=True)
class PipelineJob:
    id: UUID
    knowledge_base_id: UUID
    document_id: UUID
    source_revision_id: UUID | None
    candidate_canonical_id: UUID
    stage: IngestionStage
    attempt: int
    generation: UUID
    checkpoint_json: dict[str, object]
    source_kind: SourceKind
    display_name: str
    chunking: ChunkingPlan | None = None
    enrichment: EnrichmentPlan | None = None
    compilation: CompilationPlan | None = None

    @property
    def ids(self) -> ArtifactIds:
        return ArtifactIds(self.knowledge_base_id, self.document_id, self.candidate_canonical_id)


def _pipeline_job(job: KnowledgeIngestionJob) -> PipelineJob:
    if job.document_id is None or job.candidate_canonical_id is None:
        raise OperationCheckpointConflict("ingestion reservation unavailable")
    return PipelineJob(
        job.id,
        job.knowledge_base_id,
        job.document_id,
        job.source_revision_id,
        job.candidate_canonical_id,
        IngestionStage(job.stage),
        job.attempt,
        job.generation,
        dict(job.checkpoint_json),
        SourceKind(job.source_kind),
        job.display_name,
        ChunkingPlan.model_validate(job.chunking_plan) if job.chunking_plan is not None else None,
        EnrichmentPlan.model_validate(job.enrichment_plan)
        if job.enrichment_plan is not None
        else None,
        CompilationPlan.model_validate(job.compilation_plan)
        if job.compilation_plan is not None
        else None,
    )


class DefaultPipelineStageRunner:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        store: ArtifactStore,
        parse_stage: MinerUParseStage,
        writer: CanonicalWriter,
        reader: CanonicalReader,
        coordinator: GenerationCoordinator,
        publication: PublicationService,
        *,
        profile: RepresentationProfile,
    ) -> None:
        self.sessions, self.store, self.parse_stage = session_factory, store, parse_stage
        self.writer, self.reader, self.coordinator, self.publication = (
            writer,
            reader,
            coordinator,
            publication,
        )
        self.profile = profile
        self.sources = MinerUSourceLoader(store)
        self.artifacts = MinerUArtifactLoader(store, self.sources)

    async def _current(
        self, job: PipelineJob, session: AsyncSession, *, locked: bool = False
    ) -> OperationCheckpoint:
        if "pipelineStages" in job.checkpoint_json:
            raise PipelineStageFailure(
                KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED, retryable=False
            )
        loaded = await load_operation_checkpoint(session, job.id, for_update=locked)
        require_processable_operation(loaded)
        row = loaded.operation
        if not isinstance(row, KnowledgeIngestionJob) or (
            row.generation,
            row.source_revision_id,
            row.candidate_canonical_id,
        ) != (job.generation, job.source_revision_id, job.candidate_canonical_id):
            raise OperationCheckpointConflict("ingestion attempt changed")
        return loaded

    async def advance(self, job: PipelineJob) -> None:
        async with self.sessions() as session:
            await self._current(job, session)
        if job.stage in {
            IngestionStage.SOURCE_PREPARED,
            IngestionStage.MINERU_SUBMITTED,
            IngestionStage.MINERU_PROCESSING,
        }:
            if job.stage == IngestionStage.SOURCE_PREPARED:
                await self.parse_stage.run_files(
                    job.id, job.ids, self.sources.load_files(job), generation=job.generation
                )
            else:
                await self.parse_stage.resume(
                    job.id,
                    job.ids,
                    segments=self.sources.load_files(job),
                    generation=job.generation,
                )
            return
        if job.stage == IngestionStage.ARTIFACTS_SAVED:
            # The parser verifies its durable saved result; it never resubmits here.
            await self.parse_stage.resume(
                job.id, job.ids, segments=self.sources.load_files(job), generation=job.generation
            )
            await self._normalize(job)
            return
        assert job.source_revision_id is not None
        pending = await self.coordinator.prepare(
            operation_id=job.id,
            source_revision_id=job.source_revision_id,
            canonical_revision_id=job.candidate_canonical_id,
            profile=self.profile,
        )
        if job.stage == IngestionStage.NORMALIZED:
            await self.coordinator.prepare_representations(operation_id=job.id, manifest=pending)
            await self._advance(job, IngestionStage.CHUNKED, 75)
        elif job.stage == IngestionStage.CHUNKED:
            # G owns the durable per-partition embedding/cache/upsert boundary.
            # Combined completion certifies Qdrant staging directly.
            await self.coordinator.index(operation_id=job.id, manifest=pending)
            await self._advance(job, IngestionStage.QDRANT_STAGED, 90)
        elif job.stage in {IngestionStage.QDRANT_STAGED, IngestionStage.COVERAGE_VERIFIED}:
            final = await self.coordinator.finalize_index(operation_id=job.id, manifest=pending)
            if job.stage == IngestionStage.QDRANT_STAGED:
                await self._advance(job, IngestionStage.COVERAGE_VERIFIED, 95)
                return
            async with self.sessions.begin() as session:
                # Publication owns lock order and rechecks attempt/cancel/HWM after
                # full-file verification. No caller owner locks precede this call.
                loaded = await load_operation_checkpoint(session, job.id)
                reservation = loaded.checkpoint.generation_reservation
                if reservation is None or loaded.attempt_token != job.generation:
                    raise OperationCheckpointConflict("generation reservation unavailable")
                await self.publication.publish_generation_in_transaction(
                    session,
                    final,
                    expected_catalog_revision=reservation.expected_catalog_revision,
                    operation_id=job.id,
                )
                loaded = await load_operation_checkpoint(session, job.id, for_update=True)
                row = loaded.operation
                if not isinstance(row, KnowledgeIngestionJob) or row.generation != job.generation:
                    raise OperationCheckpointConflict("ingestion attempt changed")
                now = datetime.now(UTC)
                row.stage, row.progress = IngestionStage.PUBLISHED, 100
                row.safe_error_category = None
                row.finished_at = row.terminal_at = now
                write_operation_checkpoint(
                    row, loaded.checkpoint.model_copy(update={"stage": IngestionStage.PUBLISHED})
                )
                document = await session.get(KnowledgeDocument, job.document_id)
                if document is None:
                    raise OperationCheckpointConflict("ingestion document unavailable")
                document.state = DocumentState.ACTIVE
        else:
            raise OperationCheckpointConflict("ingestion stage unavailable")

    async def _advance(self, job: PipelineJob, stage: IngestionStage, progress: int) -> None:
        async with self.sessions.begin() as session:
            loaded = await self._current(job, session, locked=True)
            assert isinstance(loaded.operation, KnowledgeIngestionJob)
            if loaded.operation.stage != job.stage:
                raise OperationCheckpointConflict("ingestion stage changed")
            assert_transition(job.stage, stage)
            loaded.operation.stage = stage
            loaded.operation.progress = progress
            write_operation_checkpoint(
                loaded.operation, loaded.checkpoint.model_copy(update={"stage": stage})
            )

    async def _normalize(self, job: PipelineJob) -> None:
        async with self.sessions() as session:
            loaded = await self._current(job, session)
            source = await session.get(SourceRevision, job.source_revision_id)
            parent = await crud.current_canonical(session, job.document_id)
            if source is None or (source.knowledge_base_id, source.document_id) != (
                job.knowledge_base_id,
                job.document_id,
            ):
                raise ValueError("source reservation mismatch")
            reference = ArtifactReference(
                job.ids, PurePosixPath(source.artifact_ref), source.size_bytes, source.sha256
            )
        with self.store.open_verified(reference) as stream:
            original = stream.read(self.store.max_source_bytes + 1)
        capability = format_for_name(reference.relative_path.name)
        if capability is None:
            raise PipelineStageFailure(
                KnowledgeErrorCategory.MINERU_OUTPUT_UNSUPPORTED, retryable=False
            )
        pages: tuple[int, ...] = ()
        source_image = None
        if capability.family == "pdf":
            pages = await asyncio.to_thread(
                inventory_pdf_pages, original, max_bytes=self.store.max_source_bytes
            )
            inventory = SourceInventory(
                objects=tuple(
                    SourceObject(
                        object_key=f"page/{page}",
                        location=PageLocation(kind="page", physical_page=page),
                    )
                    for page in pages
                ),
                status="verified",
                gaps=(),
            )
        elif capability.family == "image":
            inventory = await asyncio.to_thread(read_image_inventory, original)
            source_image = AssetReference(
                relative_path=str(reference.relative_path),
                size_bytes=reference.size_bytes,
                sha256=reference.sha256,
            )
        inputs = await asyncio.to_thread(
            self.artifacts.load, job, loaded.checkpoint, source_name=reference.relative_path.name
        )
        normalizer = MinerUNormalizer(
            job.candidate_canonical_id, inputs.assets, source_image=source_image
        )
        blocks = (await asyncio.to_thread(normalizer.normalize, inputs.representations)).blocks
        if not blocks:
            raise PipelineStageFailure(
                KnowledgeErrorCategory.MINERU_OUTPUT_INVALID, retryable=False
            )
        assets = tuple(
            ArtifactReference(
                job.ids, PurePosixPath(item.relative_path), item.size_bytes, item.sha256
            )
            for item in loaded.checkpoint.artifacts
            if PurePosixPath(item.relative_path).parts[0] in {"mineru", "derived", "source"}
            and item.relative_path != str(reference.relative_path)
        )
        if capability.family in {"pdf", "image"}:
            if pages:
                source_page_gaps(pages, blocks)
            if source_image is not None and not any(source_image in b.asset_refs for b in blocks):
                original_image = NormalizedBlock(
                    block_id=uuid5(job.candidate_canonical_id, "native/source-image"),
                    source_format="native",
                    source_pointer="source/image",
                    type="image",
                    reading_order=len(blocks),
                    asset_refs=(source_image,),
                    raw_block={"type": "image", "source_sha256": reference.sha256},
                    raw_block_sha256=hashlib.sha256(
                        ("source/image/" + reference.sha256).encode()
                    ).hexdigest(),
                )
                blocks = (*blocks, original_image)
            bodies = tuple(
                canonical_from_normalized(block, location=_location(block, pdf=bool(pages)))
                for block in blocks
            )
        else:
            native, conversion_sha = await asyncio.to_thread(
                self._read_native, original, capability, assets
            )
            if capability.family == "html":
                inventory, bodies = project_html_source(native, blocks)
            else:
                inventory, bodies = project_native_source(
                    job.candidate_canonical_id,
                    native,
                    blocks,
                    converted_artifact_sha256=conversion_sha,
                )
        # Source/artifact loading and normalization can be expensive. Refresh
        # the authoritative attempt/cancellation before materializing files.
        async with self.sessions() as session:
            await self._current(job, session)
        manifest = self.writer.materialize(
            operation_id=job.id,
            canonical_revision_id=job.candidate_canonical_id,
            source_revision_id=source.id,
            source_reference=reference,
            parser_version=self.profile.parser_contract_version,
            normalizer_version=self.profile.normalizer_version,
            chunking=job.chunking,
            enrichment=job.enrichment,
            compilation=job.compilation,
            inventory=inventory,
            blocks=bodies,
            assets=(*self.sources.load_prepared_artifacts(job), *assets),
            parent_canonical_revision_id=parent.id if parent else None,
        )
        await self._persist_canonical(job, manifest)

    def _read_native(
        self, original: bytes, capability: FormatCapability, assets: tuple[ArtifactReference, ...]
    ) -> tuple[NativeSource, str | None]:
        if capability.family == "html":
            return read_html_source(original), None
        if capability.family not in {"word", "slides", "spreadsheet"}:
            raise ValueError("native office family expected")
        conversion_sha = None
        if capability.extension in {".doc", ".ppt", ".xls"}:
            converted = [
                asset
                for asset in assets
                if asset.relative_path.parts[:1] == ("mineru",)
                and asset.relative_path.parts[2:3] == ("extracted",)
                and asset.relative_path.suffix.casefold() == capability.extension + "x"
            ]
            if len(converted) != 1:
                return NativeSource((), ("mineru_conversion_unavailable",)), None
            with self.store.open_verified(converted[0]) as stream:
                original = stream.read(self.store.max_source_bytes + 1)
            conversion_sha = converted[0].sha256
        try:
            return read_office_source(original, family=capability.family), conversion_sha
        except (BadZipFile, KeyError, ValueError, OSError):
            return NativeSource((), ("office_native_source_unreadable",)), conversion_sha

    async def _persist_canonical(self, job: PipelineJob, manifest: CanonicalManifest) -> None:
        async with self.sessions.begin() as session:
            # Canonical owner locks base/document before operation metadata.
            await self.writer.persist(session, manifest=manifest)
            loaded = await self._current(job, session, locked=True)
            assert isinstance(loaded.operation, KnowledgeIngestionJob)
            if loaded.operation.stage != IngestionStage.ARTIFACTS_SAVED:
                raise OperationCheckpointConflict("normalization stage changed")
            loaded.operation.stage, loaded.operation.progress = IngestionStage.NORMALIZED, 70
            write_operation_checkpoint(
                loaded.operation,
                loaded.checkpoint.model_copy(
                    update={
                        "stage": IngestionStage.NORMALIZED,
                        "artifacts": (
                            *loaded.checkpoint.artifacts,
                            CheckpointArtifact(
                                relative_path="manifests/canonical.json",
                                size_bytes=len(manifest.to_bytes()),
                                sha256=manifest.sha256,
                            ),
                        ),
                        "counts": {**loaded.checkpoint.counts, "blockCount": len(manifest.blocks)},
                    }
                ),
            )


# No guessed PDF coordinate system is attached to unknown/native locations.
def _location(block: NormalizedBlock, *, pdf: bool) -> SourceLocation:
    region = None
    if block.bbox is not None and block.bbox_coordinate_space in {
        "normalized_1000",
        "normalized_1",
        "page_points",
    }:
        try:
            space = block.bbox_coordinate_space
            if space == "normalized_1000":
                region = PageRegion(bbox=block.bbox, coordinate_space="normalized_1000")
            elif space == "normalized_1":
                region = PageRegion(bbox=block.bbox, coordinate_space="normalized_1")
            else:
                region = PageRegion(bbox=block.bbox, coordinate_space="page_points")
        except ValueError:
            pass
    if pdf:
        if block.page_index is None:
            from src.modules.knowledge.retrieval.contracts import UnknownLocation

            return UnknownLocation(kind="unknown")
        return PageLocation(kind="page", physical_page=block.page_index + 1, region=region)
    return ImageLocation(kind="image", region=region)


class KnowledgePipeline:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        runner: DefaultPipelineStageRunner,
        *,
        resume_source_under_claim: Callable[[UUID], Awaitable[None]],
        cache: EmbeddingRecoveryCache,
    ) -> None:
        self.session_factory, self.runner = session_factory, runner
        self.resume_source_under_claim, self.cache = resume_source_under_claim, cache

    async def run(self, job_id: UUID) -> None:
        async with crud.operation_claim(self.session_factory, job_id) as acquired:
            if not acquired:
                return
            conflicts = 0
            for _ in range(32):
                async with self.session_factory.begin() as session:
                    row = await session.get(KnowledgeIngestionJob, job_id, with_for_update=True)
                    if row is None:
                        return
                    published = row.stage == IngestionStage.PUBLISHED
                    if not published and (
                        row.stage in _TERMINAL or row.cancel_requested_at is not None
                    ):
                        return
                    if not published and row.started_at is None:
                        row.started_at = datetime.now(UTC)
                    job = _pipeline_job(row)
                if published:
                    await self._cleanup(job_id)
                    return
                if job.stage == IngestionStage.ACCEPTED:
                    await self.resume_source_under_claim(job.id)
                    continue
                if job.stage == IngestionStage.STAGED:
                    # New intake uses ACCEPTED plus trusted measurements. An
                    # unprepared staged receipt has no recoverable C1 boundary.
                    await self._failure(
                        job,
                        PipelineStageFailure(
                            KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED, retryable=False
                        ),
                    )
                    return
                try:
                    await self.runner.advance(job)
                except (GenerationConflict, CatalogConflict):
                    conflicts += 1
                    if conflicts < 3:
                        continue
                    await self._failure(
                        job,
                        PipelineStageFailure(
                            KnowledgeErrorCategory.COVERAGE_INCOMPLETE, retryable=True
                        ),
                    )
                    return
                except OperationCheckpointConflict:
                    # A real cancellation or newer attempt wins inside _failure.
                    await self._failure(
                        job,
                        PipelineStageFailure(
                            KnowledgeErrorCategory.INGESTION_INTERRUPTED, retryable=True
                        ),
                    )
                    return
                except (PipelineStageFailure, MinerUStageError) as error:
                    failure = (
                        error
                        if isinstance(error, PipelineStageFailure)
                        else PipelineStageFailure(
                            error.category,
                            retryable=error.category
                            in {
                                KnowledgeErrorCategory.MINERU_UNAVAILABLE,
                                KnowledgeErrorCategory.MINERU_RATE_LIMITED,
                            },
                        )
                    )
                    await self._failure(job, failure)
                    return
                except QdrantIntegrationError as error:
                    await self._failure(
                        job,
                        PipelineStageFailure(
                            error.category,
                            retryable=error.category
                            in {
                                KnowledgeErrorCategory.QDRANT_UNAVAILABLE,
                                KnowledgeErrorCategory.QDRANT_WRITE_FAILED,
                            },
                        ),
                    )
                    return
                except MinerUNormalizationError as error:
                    await self._failure(job, PipelineStageFailure(error.category, retryable=False))
                    return
                except ChunkingError:
                    await self._failure(
                        job,
                        PipelineStageFailure(
                            KnowledgeErrorCategory.COVERAGE_INCOMPLETE, retryable=True
                        ),
                    )
                    return
                except (EnrichmentFailed, CompilationFailed):
                    await self._failure(
                        job,
                        PipelineStageFailure(
                            KnowledgeErrorCategory.COVERAGE_INCOMPLETE, retryable=True
                        ),
                    )
                    return
                except (ArtifactStoreError, OSError, ValueError, GenerationNotReady):
                    await self._failure(
                        job,
                        PipelineStageFailure(
                            KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED, retryable=False
                        ),
                    )
                    return
                except Exception as error:  # noqa: BLE001 -- persist an owned, safe retry outcome.
                    logger.error(
                        "Knowledge ingestion interrupted at %s (%s)",
                        job.stage.value,
                        type(error).__name__,
                    )
                    await self._failure(
                        job,
                        PipelineStageFailure(
                            KnowledgeErrorCategory.INGESTION_INTERRUPTED, retryable=True
                        ),
                    )
                    return
            await self._failure(
                job,
                PipelineStageFailure(KnowledgeErrorCategory.INGESTION_INTERRUPTED, retryable=True),
            )

    async def _failure(self, job: PipelineJob, error: PipelineStageFailure) -> None:
        async with self.session_factory.begin() as session:
            row = await session.get(
                KnowledgeIngestionJob, job.id, with_for_update=True, populate_existing=True
            )
            if (
                row is None
                or row.generation != job.generation
                or row.cancel_requested_at is not None
                or row.stage in _TERMINAL
            ):
                return
            stage = (
                IngestionStage.RETRYABLE_FAILED
                if error.retryable
                else IngestionStage.TERMINAL_FAILED
            )
            row.checkpoint_json = {**row.checkpoint_json, "resumeStage": row.stage}
            try:
                loaded = await load_operation_checkpoint(session, row.id)
            except ValueError:
                # Invalid/retired checkpoints fail closed without decoding or
                # rewriting their shape into a processable V2 checkpoint.
                pass
            else:
                write_operation_checkpoint(
                    row, loaded.checkpoint.model_copy(update={"stage": stage})
                )
            row.stage, row.safe_error_category = stage, error.category
            if row.chunking_plan is not None:
                await retire_projection(session, job.candidate_canonical_id)
            row.finished_at = datetime.now(UTC)
            if not error.retryable:
                row.terminal_at = row.finished_at

    async def _cleanup(self, job_id: UUID) -> None:
        # Exact trusted B records only. Orphans and canonical/parser files remain
        # owned for normal deletion. Cleanup cannot roll back a committed receipt.
        async with self.session_factory() as session:
            loaded = await load_operation_checkpoint(session, job_id)
        if (
            not isinstance(loaded.operation, KnowledgeIngestionJob)
            or loaded.operation.stage != IngestionStage.PUBLISHED
            or loaded.checkpoint.publication_receipt is None
        ):
            return
        reservations = (
            *loaded.checkpoint.generation_history,
            *(
                (loaded.checkpoint.generation_reservation,)
                if loaded.checkpoint.generation_reservation
                else ()
            ),
        )
        for reservation in reservations:
            for partition in reservation.partitions:
                for attempt in partition.attempts:
                    if (
                        attempt.cache_record is not None
                        and attempt.cache_record.operation_id == job_id
                    ):
                        try:
                            self.cache.clear(attempt.cache_record)
                        except (OSError, ValueError, ArtifactStoreError):
                            continue


def compose_knowledge_worker(
    session_factory: async_sessionmaker[AsyncSession],
    pipeline: KnowledgePipeline,
    *,
    concurrency: int,
    revision_publisher: RevisionPublisherPort,
    deletion_runner: Callable[[UUID], Awaitable[object]],
    document_batch_runner: Callable[[UUID], Awaitable[None]],
    profile_runner: Callable[[UUID], Awaitable[None]] | None = None,
    cleanup_runner: Callable[[], Awaitable[None]] | None = None,
    library_runner: Callable[[], Awaitable[None]] | None = None,
    shutdown_grace_seconds: float = 10.0,
) -> KnowledgeWorker:
    return KnowledgeWorker(
        pipeline,
        session_factory=session_factory,
        concurrency=concurrency,
        revision_publisher=revision_publisher,
        deletion_runner=deletion_runner,
        document_batch_runner=document_batch_runner,
        profile_runner=profile_runner,
        cleanup_runner=cleanup_runner,
        library_runner=library_runner,
        shutdown_grace_seconds=shutdown_grace_seconds,
    )
