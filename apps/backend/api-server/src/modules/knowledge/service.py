"""Transactional owner for the global knowledge catalog and source acceptance."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from difflib import unified_diff
from functools import lru_cache
from io import BytesIO
from pathlib import PurePosixPath
from typing import TYPE_CHECKING, Any, Literal, Protocol
from uuid import UUID, uuid4, uuid5

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from starlette.concurrency import run_in_threadpool

from src.modules.knowledge.artifacts.manifest import GenerationManifest
from src.modules.knowledge.artifacts.store import (
    ArtifactIds,
    ArtifactReference,
    ArtifactStore,
    ArtifactStoreError,
    StagedSource,
)
from src.modules.knowledge.assets import (
    KnowledgeAssetNotFound,
    ResolvedKnowledgeAsset,
    original_reference,
    resolve_asset,
)

if TYPE_CHECKING:
    from src.modules.knowledge.deletion import KnowledgeDeletionCoordinator

from src.modules.knowledge.crud import (
    canonical_publication_state,
    current_canonical,
    operation_claim,
)
from src.modules.knowledge.enums import (
    DocumentState,
    IngestionStage,
    KnowledgeBaseState,
    KnowledgeErrorCategory,
    SourceKind,
)
from src.modules.knowledge.exceptions import (
    KnowledgeBaseNotFound,
    KnowledgeBaseNotWritable,
    KnowledgeChunkContentInvalid,
    KnowledgeDocumentNotFound,
    KnowledgeIngestionConfigurationRequired,
    KnowledgeIngestionNotFound,
    KnowledgeIngestionStateMismatch,
    KnowledgeMetadataInvalid,
    KnowledgeOperationNotFound,
    KnowledgeRevisionConflict,
)
from src.modules.knowledge.generation import MembershipAdmission
from src.modules.knowledge.indexing.profile import DenseEncoding, KnowledgeIndexProfile
from src.modules.knowledge.indexing.publication_events import (
    record_compilation_change,
    retire_projection,
)
from src.modules.knowledge.indexing.rebuild import IndexProfileCoordinator, IndexProfileView
from src.modules.knowledge.ingestion.checkpoints import (
    load_operation_checkpoint,
    write_operation_checkpoint,
)
from src.modules.knowledge.ingestion.chunking.registry import (
    ChunkTemplateName,
    compatible_templates,
    resolve_template,
)
from src.modules.knowledge.ingestion.compilation import CompilationKind
from src.modules.knowledge.ingestion.compilation.contracts import CompilationPlan
from src.modules.knowledge.ingestion.compilation.evidence import SourceScope
from src.modules.knowledge.ingestion.compilation.library import LibraryPublisher
from src.modules.knowledge.ingestion.compilation.library_products import LibraryKind
from src.modules.knowledge.ingestion.sources.local_file import LocalFileSource, LocalFileSourceError
from src.modules.knowledge.ingestion.sources.pdf_segments import (
    PdfSegmenter,
    PdfSegmentError,
    SourceSegment,
    non_pdf_oversize_category,
)
from src.modules.knowledge.ingestion.sources.url import (
    UrlSourceError,
    UrlSourceRouter,
)
from src.modules.knowledge.ingestion.stages.coverage import unverified_pdf_page_gaps
from src.modules.knowledge.ingestion.stages.enrich import (
    EnrichmentPlan,
    MetadataValue,
    validate_metadata,
)
from src.modules.knowledge.management import (
    AdmissionChanged,
    admit_chunk_mutation,
    command_hash,
    editable_fields,
    materialize_mutation_command,
    mutation_operation_id,
    prepare_chunk_mutation,
)
from src.modules.knowledge.models import (
    CanonicalRevision,
    IndexGeneration,
    KnowledgeBase,
    KnowledgeCitationRetention,
    KnowledgeCompilationChange,
    KnowledgeDeletionJob,
    KnowledgeDocument,
    KnowledgeGenerationCatalog,
    KnowledgeIngestionJob,
    KnowledgeLibraryArtifact,
    KnowledgeMutation,
    SourceRevision,
)
from src.modules.knowledge.previews import prepare_preview
from src.modules.knowledge.provider_policy import MINERU_POLICY
from src.modules.knowledge.reading import document_compilation_page, matches_location
from src.modules.knowledge.representation.builder import (
    read_enrichment_receipt,
    read_representation_metadata,
)
from src.modules.knowledge.representation.canonical import (
    CanonicalReader,
    CanonicalWriter,
    _reference,
)
from src.modules.knowledge.representation.formats import FORMATS
from src.modules.knowledge.retrieval.contracts import SourceLocation
from src.modules.knowledge.retrieval.read_contracts import DocumentArtifactsPage
from src.modules.knowledge.schemas import (
    DeletionView,
    DocumentChunkingView,
    DocumentDeletionView,
    DocumentMetadataBatch,
    DocumentMetadataView,
    DocumentReprocessingCommand,
    KnowledgeBaseCreate,
    KnowledgeBaseDetailView,
    KnowledgeBaseOrderCommand,
    KnowledgeBaseOrderView,
    KnowledgeBasePatch,
    KnowledgeBaseView,
    KnowledgeChunkMutationCommand,
    KnowledgeChunkPage,
    KnowledgeChunkPageSize,
    KnowledgeChunkQuery,
    KnowledgeChunkView,
    KnowledgeDocumentBatchCommand,
    KnowledgeDocumentDetailView,
    KnowledgeDocumentInfo,
    KnowledgeDocumentPatch,
    KnowledgeDocumentVersionView,
    KnowledgeDocumentView,
    KnowledgeDownloadView,
    KnowledgeFacet,
    KnowledgeFormatCapabilityView,
    KnowledgeImageIntakeRequest,
    KnowledgeImageIntakeView,
    KnowledgeIngestionPolicyView,
    KnowledgeIngestionView,
    KnowledgeOperationView,
    KnowledgePreviewView,
    KnowledgeSourcePage,
    LibraryArtifactDetail,
    LibraryArtifactDiff,
    LibraryArtifactPage,
    LibraryArtifactSummary,
    LocalFileIngestionRequest,
    UrlIngestionRequest,
    VersionedLocalFileIngestionRequest,
    WikiPublishCommand,
)


@lru_cache(maxsize=128)
def _verified_blank_pages(
    store: ArtifactStore, reference: ArtifactReference, pages: tuple[int, ...]
) -> bool:
    with store.open_verified(reference) as stream:
        return not unverified_pdf_page_gaps(stream, pages)


async def _has_document_coverage_gap(
    store: ArtifactStore, source: SourceRevision | None, version_id: UUID, gaps: list[str]
) -> bool:
    prefix = f"{version_id}:"
    attributed = [gap.removeprefix(prefix) for gap in gaps if gap.startswith(prefix)]
    if not attributed:
        return False
    if (
        source is None
        or source.source_mime_type != "application/pdf"
        or source.size_bytes > store.max_source_bytes
    ):
        return True
    pages: list[int] = []
    for gap in attributed:
        match = re.fullmatch(r"source_page_missing:([1-9][0-9]{0,4})", gap)
        if match is None:
            return True
        pages.append(int(match[1]))
    try:
        return not await run_in_threadpool(
            _verified_blank_pages, store, original_reference(source, version_id), tuple(pages)
        )
    except (ArtifactStoreError, OSError, ValueError):
        return True


class KnowledgeEnqueuer(Protocol):
    async def enqueue(self, job_id: UUID) -> None: ...

    async def enqueue_deletion(self, job_id: UUID) -> None: ...


@dataclass(frozen=True, slots=True)
class KnowledgeService:
    session_factory: async_sessionmaker[AsyncSession]
    store: ArtifactStore
    url_source_router_factory: Callable[[ArtifactStore], UrlSourceRouter] | None = None
    worker: KnowledgeEnqueuer | None = None
    deletion_coordinator: KnowledgeDeletionCoordinator | None = None
    index_profiles: IndexProfileCoordinator | None = None
    profile_enqueue: Callable[[UUID], Awaitable[None]] | None = None
    library: LibraryPublisher | None = None

    @staticmethod
    def _library_summary(item: KnowledgeLibraryArtifact) -> LibraryArtifactSummary:
        return LibraryArtifactSummary.model_validate(
            {
                "version_id": item.id,
                "key": item.key,
                "kind": item.kind,
                "title": item.title,
                "slug": item.slug,
                "active": item.active,
                "origin": item.origin,
                "note": item.note,
                "previous_version_id": item.previous_id,
                "published_at": item.published_at,
            }
        )

    async def browse_artifacts(
        self,
        base_id: UUID,
        kind: LibraryKind | None,
        key: str | None,
        offset: int,
        limit: int,
        *,
        slug: str | None = None,
    ) -> LibraryArtifactPage:
        async with self.session_factory() as session:
            await self._get_base_row(session, base_id)
            statement = select(KnowledgeLibraryArtifact).where(
                KnowledgeLibraryArtifact.knowledge_base_id == base_id,
                KnowledgeLibraryArtifact.published_at.is_not(None),
            )
            if kind:
                statement = statement.where(KnowledgeLibraryArtifact.kind == kind)
            if slug:
                statement = statement.where(KnowledgeLibraryArtifact.slug == slug)
            if key:
                statement = statement.where(KnowledgeLibraryArtifact.key == key)
            else:
                statement = statement.where(KnowledgeLibraryArtifact.active.is_(True))
            rows = tuple(
                await session.scalars(
                    statement.order_by(
                        KnowledgeLibraryArtifact.published_at.desc(), KnowledgeLibraryArtifact.id
                    )
                    .offset(offset)
                    .limit(limit + 1)
                )
            )
            pending = await session.scalar(
                select(func.count())
                .select_from(KnowledgeCompilationChange)
                .where(
                    KnowledgeCompilationChange.knowledge_base_id == base_id,
                    KnowledgeCompilationChange.processed_at.is_(None),
                )
            )
            return LibraryArtifactPage(
                items=tuple(self._library_summary(row) for row in rows[:limit]),
                pending=pending or 0,
                next_offset=offset + limit if len(rows) > limit else None,
            )

    async def get_library_artifact(self, base_id: UUID, version_id: UUID) -> LibraryArtifactDetail:
        if self.library is None:
            raise KnowledgeOperationNotFound()
        async with self.session_factory() as session:
            item = await session.get(KnowledgeLibraryArtifact, version_id)
            if item is None or item.knowledge_base_id != base_id or item.published_at is None:
                raise KnowledgeOperationNotFound()
            content = await run_in_threadpool(self.library.read, item)
            return LibraryArtifactDetail(
                version=self._library_summary(item), content=content, markdown=content.markdown
            )

    async def compare_library_artifacts(
        self,
        base_id: UUID,
        before: UUID,
        after: UUID,
    ) -> LibraryArtifactDiff:
        old = await self.get_library_artifact(base_id, before)
        new = await self.get_library_artifact(base_id, after)
        if old.version.key != new.version.key:
            raise KnowledgeRevisionConflict()
        return LibraryArtifactDiff(
            before=before,
            after=after,
            lines=tuple(
                unified_diff(
                    old.markdown.splitlines(),
                    new.markdown.splitlines(),
                    fromfile=str(before),
                    tofile=str(after),
                    lineterm="",
                )
            ),
        )

    async def publish_wiki(
        self,
        base_id: UUID,
        expected: UUID,
        command: WikiPublishCommand,
        key: UUID,
    ) -> LibraryArtifactDetail:
        if self.library is None:
            raise KnowledgeIngestionConfigurationRequired()
        version = await self.library.manual_publish(
            base_id, expected, key, command.markdown, command.note
        )
        return await self.get_library_artifact(base_id, version)

    async def get_index_profile(
        self, base_id: UUID, rebuild_id: UUID | None = None
    ) -> IndexProfileView:
        if self.index_profiles is None:
            async with self.session_factory() as session:
                base = await self._get_base_row(session, base_id)
                return IndexProfileView(
                    active=KnowledgeIndexProfile.model_validate(base.index_profile)
                )
        return await self.index_profiles.read(base_id, rebuild_id)

    async def set_index_profile(
        self,
        base_id: UUID,
        profile: KnowledgeIndexProfile,
        key: UUID,
    ) -> IndexProfileView:
        if self.index_profiles is None or self.profile_enqueue is None:
            raise KnowledgeIngestionConfigurationRequired()
        result = await self.index_profiles.request(base_id, profile, key)
        if result.rebuild_id is not None and result.state in {"queued", "running"}:
            await self.profile_enqueue(result.rebuild_id)
        return result

    async def _metadata_receipt(
        self,
        session: AsyncSession,
        base_id: UUID,
        document_id: UUID,
        key: UUID,
        command: dict[str, Any],
    ) -> tuple[KnowledgeMutation, bool]:
        await session.scalar(
            select(
                func.pg_advisory_xact_lock(int.from_bytes(base_id.bytes[:8], "big", signed=True))
            )
        )
        digest = command_hash(command)
        prior = await session.scalar(
            select(KnowledgeMutation).where(
                KnowledgeMutation.knowledge_base_id == base_id,
                KnowledgeMutation.idempotency_key == key,
            )
        )
        if prior is not None:
            if prior.command_sha256 != digest or prior.document_id != document_id:
                raise KnowledgeRevisionConflict()
            return prior, True
        base = await self._get_base_row(session, base_id)
        if base.state != KnowledgeBaseState.ACTIVE:
            raise KnowledgeBaseNotWritable(base_id)
        is_delete_batch = (
            command.get("scope") == "document_batch" and command.get("action") == "delete"
        )
        if is_delete_batch:
            document = await session.get(KnowledgeDocument, document_id)
            if document is None or document.knowledge_base_id != base_id:
                raise KnowledgeDocumentNotFound()
        else:
            document = await self._get_document_row(session, base_id, document_id)
        if not is_delete_batch and document.state in {
            DocumentState.DELETING,
            DocumentState.DELETE_FAILED,
            DocumentState.DELETED,
        }:
            raise KnowledgeRevisionConflict()
        if (
            command.get("scope") == "image_intake"
            and await current_canonical(session, document.id) is None
        ):
            raise KnowledgeRevisionConflict()
        operation = KnowledgeMutation(
            id=uuid4(),
            knowledge_base_id=base_id,
            document_id=document_id,
            idempotency_key=key,
            command_sha256=digest,
            command_json=command,
            expected_revisions_json={},
            state="queued",
        )
        session.add(operation)
        await session.flush()
        return operation, False

    async def patch_document(
        self,
        base_id: UUID,
        document_id: UUID,
        command: KnowledgeDocumentPatch,
        idempotency_key: UUID,
    ) -> KnowledgeDocumentDetailView:
        intent = {"scope": "document_patch", **command.model_dump(mode="json")}
        for _ in range(3):
            operation = await self._find_mutation_receipt(
                base_id, document_id, idempotency_key, command_hash(intent)
            )
            if operation is not None:
                receipt = (operation.result_json or {})["document"]
                pending, operation_id = operation.state in {"queued", "running"}, operation.id
                break
            # Full closure/history verification and response serialization have
            # no admission transaction or owner/catalog row locks.
            try:
                prepared = await self.get_document(base_id, document_id)
                if prepared.revision != command.expected_revision:
                    raise KnowledgeRevisionConflict()
            except (
                KnowledgeBaseNotFound,
                KnowledgeDocumentNotFound,
                KnowledgeRevisionConflict,
                ArtifactStoreError,
                OSError,
                ValueError,
            ):
                # Another same-key admission may have committed while this
                # reader was verifying. Its exact receipt wins over fresh reads.
                operation = await self._find_mutation_receipt(
                    base_id, document_id, idempotency_key, command_hash(intent)
                )
                if operation is None:
                    raise
                receipt = (operation.result_json or {})["document"]
                pending, operation_id = operation.state in {"queued", "running"}, operation.id
                break
            response = prepared.model_dump(mode="json")
            try:
                async with self.session_factory.begin() as session:
                    catalog = await session.get(KnowledgeGenerationCatalog, 1, with_for_update=True)
                    operation, replay = await self._metadata_receipt(
                        session, base_id, document_id, idempotency_key, intent
                    )
                    if replay:
                        receipt = (operation.result_json or {})["document"]
                    else:
                        document = await session.get(
                            KnowledgeDocument,
                            document_id,
                            with_for_update=True,
                            populate_existing=True,
                        )
                        if (
                            document is None
                            or document.state
                            in {
                                DocumentState.DELETING,
                                DocumentState.DELETE_FAILED,
                                DocumentState.DELETED,
                            }
                            or document.revision != command.expected_revision
                        ):
                            raise KnowledgeRevisionConflict()
                        canonical = await current_canonical(session, document.id)
                        if (canonical.id if canonical else None) != prepared.current_version_id:
                            raise AdmissionChanged()
                        if command.enabled is True and canonical is None:
                            raise KnowledgeRevisionConflict()
                        visibility_changed = (
                            command.enabled is not None and command.enabled != document.enabled
                        )
                        if visibility_changed and self.worker is None:
                            raise KnowledgeIngestionConfigurationRequired()
                        changed = False
                        for field in ("display_name", "enabled"):
                            value = getattr(command, field)
                            if value is not None and value != getattr(document, field):
                                setattr(document, field, value)
                                changed = True
                        if changed:
                            document.revision += 1
                        await session.flush()
                        await session.refresh(document)
                        # Only admitted scalar metadata changes under locks;
                        # the complete verified response was already prepared.
                        receipt = {
                            **response,
                            "display_name": document.display_name,
                            "enabled": document.enabled,
                            "revision": document.revision,
                            "state": document.state,
                            "updated_at": document.updated_at.isoformat(),
                        }
                        operation.state = "queued" if visibility_changed else "applied"
                        operation.result_json = {
                            "document": receipt,
                            "items": [
                                {
                                    "target_id": str(document_id),
                                    "state": "applied" if changed else "skipped",
                                }
                            ],
                        }
                        if visibility_changed:
                            if catalog is None:
                                raise KnowledgeRevisionConflict()
                            catalog.high_water_mark += 1
                            operation.result_json["membership"] = MembershipAdmission(
                                ready=True,
                                high_water_mark=catalog.high_water_mark,
                                document_revisions={str(document_id): document.revision},
                            ).model_dump(mode="json")
                    pending, operation_id = operation.state in {"queued", "running"}, operation.id
            except AdmissionChanged:
                continue
            break
        else:
            raise KnowledgeRevisionConflict()
        if pending:
            await self._enqueue(operation_id)
        return KnowledgeDocumentDetailView.model_validate(receipt)

    async def _find_mutation_receipt(
        self, base_id: UUID, document_id: UUID, key: UUID, digest: str
    ) -> KnowledgeMutation | None:
        async with self.session_factory() as session:
            prior = await session.scalar(
                select(KnowledgeMutation).where(
                    KnowledgeMutation.knowledge_base_id == base_id,
                    KnowledgeMutation.idempotency_key == key,
                )
            )
            if prior is not None and (
                prior.document_id != document_id or prior.command_sha256 != digest
            ):
                raise KnowledgeRevisionConflict()
            return prior

    async def get_document_info(self, base_id: UUID, document_id: UUID) -> KnowledgeDocumentInfo:
        document = await self.get_document(base_id, document_id)
        async with self.session_factory() as session:
            job = await session.scalar(
                select(KnowledgeIngestionJob)
                .where(
                    KnowledgeIngestionJob.document_id == document_id,
                    KnowledgeIngestionJob.stage != IngestionStage.DUPLICATE,
                )
                .order_by(KnowledgeIngestionJob.created_at.desc(), KnowledgeIngestionJob.id.desc())
                .limit(1)
            )
            return KnowledgeDocumentInfo(
                document=document,
                started_at=job.started_at if job else None,
                finished_at=job.finished_at if job else None,
                logs=tuple(job.checkpoint_json.get("processing_logs", ())) if job else (),
            )

    async def submit_document_batch(
        self, base_id: UUID, command: KnowledgeDocumentBatchCommand, key: UUID
    ) -> KnowledgeOperationView:
        if command.action == "delete":
            return await self._submit_document_deletions(base_id, command, key)
        if self.worker is None:
            raise KnowledgeIngestionConfigurationRequired()
        async with self.session_factory.begin() as session:
            catalog = await session.get(KnowledgeGenerationCatalog, 1, with_for_update=True)
            prior = await session.scalar(
                select(KnowledgeMutation).where(
                    KnowledgeMutation.knowledge_base_id == base_id,
                    KnowledgeMutation.idempotency_key == key,
                )
            )
            anchor = (
                prior.document_id
                if prior
                else await session.scalar(
                    select(KnowledgeDocument.id)
                    .where(
                        KnowledgeDocument.knowledge_base_id == base_id,
                        KnowledgeDocument.id.in_(
                            [target.document_id for target in command.targets]
                        ),
                        KnowledgeDocument.state.not_in(
                            [
                                DocumentState.DELETING,
                                DocumentState.DELETE_FAILED,
                                DocumentState.DELETED,
                            ]
                        ),
                    )
                    .order_by(KnowledgeDocument.id)
                    .limit(1)
                )
            )
            if anchor is None:
                raise KnowledgeDocumentNotFound()
            operation, replay = await self._metadata_receipt(
                session,
                base_id,
                anchor,
                key,
                {"scope": "document_batch", **command.model_dump(mode="json")},
            )
            if not replay and command.action in {"enable", "disable"}:
                if catalog is None:
                    raise KnowledgeRevisionConflict()
                await self._admit_visibility_batch(session, operation, command, catalog)
            view = self._operation_view(operation)
        if view.state in {"queued", "running"}:
            await self._enqueue(view.operation_id)
        return view

    async def _submit_document_deletions(
        self, base_id: UUID, command: KnowledgeDocumentBatchCommand, key: UUID
    ) -> KnowledgeOperationView:
        deletion = self._deletion_coordinator()
        worker = self.worker
        if worker is None:
            raise KnowledgeIngestionConfigurationRequired()
        pending: list[UUID] = []
        async with self.session_factory.begin() as session:
            await session.get(KnowledgeGenerationCatalog, 1, with_for_update=True)
            prior = await session.scalar(
                select(KnowledgeMutation).where(
                    KnowledgeMutation.knowledge_base_id == base_id,
                    KnowledgeMutation.idempotency_key == key,
                )
            )
            anchor = (
                prior.document_id
                if prior
                else await session.scalar(
                    select(KnowledgeDocument.id)
                    .where(
                        KnowledgeDocument.knowledge_base_id == base_id,
                        KnowledgeDocument.id.in_(
                            [target.document_id for target in command.targets]
                        ),
                    )
                    .order_by(KnowledgeDocument.id)
                    .limit(1)
                )
            )
            if anchor is None:
                raise KnowledgeDocumentNotFound()
            operation, replay = await self._metadata_receipt(
                session,
                base_id,
                anchor,
                key,
                {"scope": "document_batch", **command.model_dump(mode="json")},
            )
            if not replay:
                items = []
                jobs = []
                for target in sorted(command.targets, key=lambda value: value.document_id):
                    try:
                        async with session.begin_nested():
                            job_id = await deletion.admit_in_transaction(
                                session, base_id, target.document_id, target.expected_revision
                            )
                    except (KnowledgeDocumentNotFound, KnowledgeRevisionConflict):
                        items.append(
                            {
                                "target_id": str(target.document_id),
                                "state": "conflict",
                                "reason": "revision_conflict",
                            }
                        )
                    else:
                        items.append({"target_id": str(target.document_id), "state": "applied"})
                        jobs.append(str(job_id))
                operation.result_json = {"items": items, "deletionJobs": jobs}
                operation.state = (
                    "applied" if len(jobs) == len(items) else "partial" if jobs else "conflict"
                )
            for raw in (operation.result_json or {}).get("deletionJobs", ()):
                job = await session.get(KnowledgeDeletionJob, UUID(raw))
                if job is not None and (
                    job.state == "deleting" or (not replay and job.state == "delete_failed")
                ):
                    pending.append(job.id)
            view = self._operation_view(operation)
        for job_id in pending:
            await worker.enqueue_deletion(job_id)
        return view

    async def _admit_visibility_batch(
        self,
        session: AsyncSession,
        operation: KnowledgeMutation,
        command: KnowledgeDocumentBatchCommand,
        catalog: KnowledgeGenerationCatalog,
    ) -> None:
        # One catalog admission transaction owns every flag/revision and one HWM.
        documents = {
            row.id: row
            for row in (
                await session.scalars(
                    select(KnowledgeDocument)
                    .where(
                        KnowledgeDocument.knowledge_base_id == operation.knowledge_base_id,
                        KnowledgeDocument.id.in_(
                            [target.document_id for target in command.targets]
                        ),
                    )
                    .order_by(KnowledgeDocument.id)
                    .with_for_update()
                )
            ).all()
        }
        outcomes: list[dict[str, Any]] = []
        revisions: dict[str, int] = {}
        changed = False
        desired = command.action == "enable"
        for target in command.targets:
            document = documents.get(target.document_id)
            if (
                document is None
                or document.state
                in {DocumentState.DELETING, DocumentState.DELETE_FAILED, DocumentState.DELETED}
                or document.revision != target.expected_revision
                or (desired and await current_canonical(session, target.document_id) is None)
            ):
                outcomes.append(
                    {
                        "target_id": str(target.document_id),
                        "state": "conflict",
                        "reason": "revision_conflict",
                    }
                )
                continue
            applied = document.enabled != desired
            if applied:
                document.enabled = desired
                document.revision += 1
                changed = True
            revisions[str(document.id)] = document.revision
            outcomes.append(
                {"target_id": str(document.id), "state": "applied" if applied else "skipped"}
            )
        operation.result_json = {"items": outcomes}
        if changed:
            catalog.high_water_mark += 1
            operation.result_json["membership"] = MembershipAdmission(
                ready=True,
                high_water_mark=catalog.high_water_mark,
                document_revisions=revisions,
            ).model_dump(mode="json")
        else:
            operation.state = (
                "applied"
                if len(revisions) == len(outcomes)
                else "partial"
                if revisions
                else "conflict"
            )

    async def run_document_batch(self, operation_id: UUID) -> None:
        # The same worker dispatches this durable command; no second task runtime.
        key = int.from_bytes(operation_id.bytes[:8], "big", signed=True)
        async with self.session_factory() as claim:
            if not await claim.scalar(select(func.pg_try_advisory_lock(key))):
                return
            # Retain the physical connection owning this session advisory lock.
            # No document/catalog row is locked by this claim transaction.
            try:
                async with self.session_factory.begin() as session:
                    operation = await session.get(
                        KnowledgeMutation, operation_id, with_for_update=True
                    )
                    if operation is None or operation.state not in {"queued", "running"}:
                        return
                    payload = {k: v for k, v in operation.command_json.items() if k != "scope"}
                    command = KnowledgeDocumentBatchCommand.model_validate(payload)
                    base_id = operation.knowledge_base_id
                    operation.state = "running"
                    outcomes = list((operation.result_json or {}).get("items", []))
                for target in command.targets:
                    if any(item["target_id"] == str(target.document_id) for item in outcomes):
                        continue
                    state, reason = "applied", None
                    try:
                        if command.action in {"enable", "disable"}:
                            await self.patch_document(
                                base_id,
                                target.document_id,
                                KnowledgeDocumentPatch(
                                    expected_revision=target.expected_revision,
                                    enabled=command.action == "enable",
                                ),
                                uuid5(operation_id, str(target.document_id)),
                            )
                        else:
                            async with self.session_factory.begin() as session:
                                document = await session.get(
                                    KnowledgeDocument, target.document_id, with_for_update=True
                                )
                                if (
                                    document is None
                                    or document.knowledge_base_id != base_id
                                    or document.revision != target.expected_revision
                                ):
                                    raise KnowledgeRevisionConflict()
                            info = await self.get_document(base_id, target.document_id)
                            if not info.versions:
                                state, reason = "failed", "source_unavailable"
                            else:
                                await self.get_download(
                                    base_id,
                                    target.document_id,
                                    info.current_version_id or info.versions[0].id,
                                )
                    except KnowledgeRevisionConflict:
                        state, reason = "conflict", "revision_conflict"
                    except Exception:  # noqa: BLE001 -- per-target safe failure; never expose provider details.
                        state, reason = "failed", "operation_failed"
                    outcomes.append(
                        {"target_id": str(target.document_id), "state": state, "reason": reason}
                    )
                    async with self.session_factory.begin() as session:
                        operation = await session.get(
                            KnowledgeMutation, operation_id, with_for_update=True
                        )
                        assert operation is not None
                        operation.result_json = {"items": outcomes}
                async with self.session_factory.begin() as session:
                    operation = await session.get(
                        KnowledgeMutation, operation_id, with_for_update=True
                    )
                    assert operation is not None
                    successful = sum(item["state"] in {"applied", "skipped"} for item in outcomes)
                    operation.state = (
                        "applied"
                        if successful == len(outcomes)
                        else "partial"
                        if successful
                        else "conflict"
                        if all(item["state"] == "conflict" for item in outcomes)
                        else "failed"
                    )
            finally:
                await claim.scalar(select(func.pg_advisory_unlock(key)))

    async def get_download(
        self, base_id: UUID, document_id: UUID, version_id: UUID
    ) -> KnowledgeDownloadView:
        from src.modules.knowledge.management import asset_uuid

        async with self.session_factory() as session:
            document = await self._get_version_document(session, base_id, document_id, version_id)
            canonical = await session.get(CanonicalRevision, version_id)
            if canonical is None or canonical.document_id != document_id:
                raise KnowledgeAssetNotFound()
            manifest = await CanonicalReader(self.session_factory, self.store).load_read_manifest(
                canonical
            )
            source = await session.get(SourceRevision, canonical.source_revision_id)
            if source is None:
                raise KnowledgeAssetNotFound()
            asset_id = asset_uuid(document_id, manifest.source.relative_path)
            await resolve_asset(
                session,
                store=self.store,
                base_id=base_id,
                document_id=document_id,
                version_id=version_id,
                asset_id=asset_id,
            )
            return KnowledgeDownloadView(
                asset_id=asset_id,
                version_id=version_id,
                filename=document.display_name,
                media_type=source.source_mime_type,
                size_bytes=source.size_bytes,
                sha256=source.sha256,
            )

    async def accept_chunk_image(
        self, base_id: UUID, document_id: UUID, request: KnowledgeImageIntakeRequest
    ) -> KnowledgeImageIntakeView:
        from PIL import Image, UnidentifiedImageError

        from src.modules.knowledge.artifacts.manifest import ArtifactManifest, ArtifactRecord
        from src.modules.knowledge.management import asset_uuid

        async with self.session_factory.begin() as session:
            operation, replay = await self._metadata_receipt(
                session,
                base_id,
                document_id,
                request.idempotency_key,
                {
                    "scope": "image_intake",
                    "selectionHash": hashlib.sha256(request.selected_path.encode()).hexdigest(),
                },
            )
            if replay:
                return KnowledgeImageIntakeView.model_validate(
                    (operation.result_json or {})["asset"]
                )
            store = self.store
            ids = ArtifactIds(base_id, document_id, operation.id)

            def capture() -> tuple[ArtifactRecord, ArtifactRecord]:
                # LocalFileSource rejects links/non-files and captures one verified handle.
                source = LocalFileSource(store)
                staged = source.stage(operation.id, request.selected_path)
                try:
                    with staged.path.open("rb") as stream, Image.open(stream) as image:
                        if image.format not in {"PNG", "JPEG", "WEBP"}:
                            raise KnowledgeChunkContentInvalid()
                        image.load()
                        encoded = BytesIO()
                        image.convert("RGBA").save(encoded, format="PNG")
                        encoded.seek(0)
                    record = store.write_immutable(
                        ids, PurePosixPath(f"derived/manual/{operation.id}/image.png"), encoded
                    )
                    manifest = store.write_immutable(
                        ids,
                        PurePosixPath("manifests/artifacts.json"),
                        BytesIO(ArtifactManifest((record,)).to_bytes()),
                    )
                    return record, manifest
                except Exception:
                    store.delete_version_tree(ids)
                    raise
                finally:
                    store.discard_staged(staged)

            try:
                record, manifest = await run_in_threadpool(capture)
            except (
                LocalFileSourceError,
                UnidentifiedImageError,
                Image.DecompressionBombError,
                OSError,
                ValueError,
            ):
                raise KnowledgeChunkContentInvalid() from None
            view = KnowledgeImageIntakeView(
                asset_id=asset_uuid(document_id, str(record.relative_path)),
                intake_id=operation.id,
                media_type="image/png",
                size_bytes=record.size_bytes,
                sha256=record.sha256,
            )
            operation.state = "applied"
            operation.result_json = {
                "asset": view.model_dump(mode="json", by_alias=True),
                "manifestSha256": manifest.sha256,
                "record": record.as_json(),
            }
            return view

    async def get_preview(
        self, base_id: UUID, document_id: UUID, version_id: UUID
    ) -> KnowledgePreviewView:
        async with self.session_factory() as session:
            await self._get_version_document(session, base_id, document_id, version_id)
            canonical = await session.get(CanonicalRevision, version_id)
            if canonical is None or canonical.document_id != document_id:
                raise KnowledgeAssetNotFound()
            source = await session.get(SourceRevision, canonical.source_revision_id)
            if source is None or (source.knowledge_base_id, source.document_id) != (
                base_id,
                document_id,
            ):
                raise KnowledgeAssetNotFound()
            return await run_in_threadpool(
                prepare_preview,
                self.store,
                original_reference(source, version_id),
                source.source_mime_type,
            )

    async def get_document_artifacts(
        self,
        base_id: UUID,
        document_id: UUID,
        version_id: UUID,
        kind: CompilationKind | None,
        offset: int,
        limit: int,
    ) -> DocumentArtifactsPage:
        async with self.session_factory() as session:
            await self._get_version_document(session, base_id, document_id, version_id)
            members = await IndexProfileCoordinator.published_members(
                session, base_id, document_id=document_id
            )
        if not members or members[0].canonical_id != version_id:
            return DocumentArtifactsPage(kinds=(), items=())

        def read() -> DocumentArtifactsPage:
            try:
                with self.store.open_verified(_reference(members[0].manifest)) as stream:
                    manifest = read_representation_metadata(stream.read(8_000_001))
                if manifest.canonical_revision_id != version_id:
                    raise KnowledgeAssetNotFound()
                return document_compilation_page(
                    self.store, manifest, kind=kind, offset=offset, limit=limit
                )
            except (ArtifactStoreError, OSError, ValueError):
                raise KnowledgeAssetNotFound() from None

        return await run_in_threadpool(read)

    async def source_view(
        self,
        base_id: UUID,
        document_id: UUID,
        version_id: UUID,
        page_number: int | None,
        location: SourceLocation | None,
        page_size: KnowledgeChunkPageSize = 20,
    ) -> KnowledgeSourcePage:
        from src.modules.knowledge.management import body_view

        reader = CanonicalReader(self.session_factory, self.store)
        async with self.session_factory() as session:
            await self._get_version_document(session, base_id, document_id, version_id)
            canonical = await session.get(CanonicalRevision, version_id)
            if canonical is None or canonical.document_id != document_id:
                raise KnowledgeAssetNotFound()
            original = await session.scalar(
                select(CanonicalRevision)
                .where(
                    CanonicalRevision.document_id == document_id,
                    CanonicalRevision.source_revision_id == canonical.source_revision_id,
                    CanonicalRevision.revision_number <= canonical.revision_number,
                    CanonicalRevision.parent_canonical_revision_id.is_(None),
                )
                .order_by(CanonicalRevision.revision_number.desc())
                .limit(1)
            )
            if original is None:
                raise KnowledgeAssetNotFound()
            manifest = await reader.load_read_manifest(original)

        focused = next(
            (
                position
                for position, block in enumerate(manifest.blocks)
                if location is not None and matches_location(location, block.location)
            ),
            None,
        )
        pages = max(1, (len(manifest.blocks) + page_size - 1) // page_size)
        page = min(pages, page_number or (focused // page_size + 1 if focused is not None else 1))
        start = (page - 1) * page_size

        def render() -> tuple[KnowledgeChunkView, ...]:
            result = []
            for ordinal, block in enumerate(manifest.blocks[start : start + page_size], start):
                body = reader.read_body(block)
                if body.origin != "parsed":
                    continue
                view = body_view(body, document_id=document_id, ordinal=ordinal)
                inline = len(view.content.model_dump_json().encode()) <= 4096
                result.append(
                    KnowledgeChunkView(
                        chunk_id=view.chunk_id,
                        version_id=original.id,
                        revision=view.revision,
                        point_kind=view.content.kind,
                        enabled=True,
                        content=view.content if inline else None,
                        content_asset_id=None
                        if inline
                        else uuid5(original.id, f"chunk-content:{view.chunk_id}"),
                        location=view.location,
                        source_links=view.source_links,
                        origin="parsed",
                    )
                )
            return tuple(result)

        items = await run_in_threadpool(render)
        return KnowledgeSourcePage(
            version_id=version_id,
            page=page,
            pages=pages,
            page_size=page_size,
            items=items,
            located_chunk_id=manifest.blocks[focused].block_id
            if focused is not None and start <= focused < start + page_size
            else None,
        )

    async def get_asset(
        self, base_id: UUID, document_id: UUID, version_id: UUID, asset_id: UUID
    ) -> ResolvedKnowledgeAsset:
        async with self.session_factory() as session:
            return await resolve_asset(
                session,
                store=self.store,
                base_id=base_id,
                document_id=document_id,
                version_id=version_id,
                asset_id=asset_id,
            )

    async def list_chunks(
        self, base_id: UUID, document_id: UUID, query: KnowledgeChunkQuery
    ) -> KnowledgeChunkPage:
        from collections import Counter

        from src.modules.knowledge.management import RevisionChunk, body_view

        async with self.session_factory() as session:
            if query.version_id is None:
                await self._get_document_row(session, base_id, document_id)
                await self._get_base_row(session, base_id)
                canonical = await current_canonical(session, document_id)
                if canonical is None:
                    raise KnowledgeIngestionStateMismatch()
            else:
                await self._get_version_document(session, base_id, document_id, query.version_id)
                canonical = await session.get(CanonicalRevision, query.version_id)
                if canonical is None or canonical.document_id != document_id:
                    raise KnowledgeAssetNotFound()
            reader = CanonicalReader(self.session_factory, self.store)
            metadata = await reader.load_browse_metadata(session, canonical)
            manifest = await reader.load_read_manifest(canonical)

            def read_chunk(ordinal: int) -> RevisionChunk:
                return body_view(
                    reader.read_body(manifest.blocks[ordinal]),
                    document_id=document_id,
                    ordinal=ordinal,
                )

            content: dict[int, RevisionChunk] = {}
            searched = metadata.blocks
            if query.search:
                term = query.search.casefold()

                def search_content() -> dict[int, RevisionChunk]:
                    matches = {}
                    for block in metadata.blocks:
                        row = read_chunk(block.ordinal)
                        if term in row.content.model_dump_json().casefold():
                            matches[block.ordinal] = row
                    return matches

                content = await run_in_threadpool(search_content)
                searched = tuple(block for block in searched if block.ordinal in content)
            kinds = Counter(
                row.kind for row in searched if not query.enabled or row.enabled in query.enabled
            )
            states = Counter(
                row.enabled
                for row in searched
                if not query.point_kinds or row.kind in query.point_kinds
            )
            filtered = [
                row
                for row in searched
                if (not query.point_kinds or row.kind in query.point_kinds)
                and (not query.enabled or row.enabled in query.enabled)
            ]
            page = filtered[(query.page - 1) * query.page_size : query.page * query.page_size]
            rows = await run_in_threadpool(
                lambda: [content.get(block.ordinal) or read_chunk(block.ordinal) for block in page]
            )
            items = []
            for row in rows:
                inline = len(row.content.model_dump_json().encode()) <= 4096
                items.append(
                    KnowledgeChunkView(
                        chunk_id=row.chunk_id,
                        version_id=canonical.id,
                        revision=row.revision,
                        point_kind=row.content.kind,
                        enabled=row.enabled,
                        content=row.content if inline else None,
                        content_asset_id=None
                        if inline
                        else uuid5(canonical.id, f"chunk-content:{row.chunk_id}"),
                        location=row.location,
                        source_links=row.source_links,
                        editable_fields=editable_fields(row.content)
                        if query.version_id is None
                        else (),
                        origin=row.origin,
                    )
                )
            return KnowledgeChunkPage(
                knowledge_base_id=base_id,
                document_id=document_id,
                version_id=canonical.id,
                items=tuple(items),
                total=len(metadata.blocks),
                filtered_total=len(filtered),
                page=query.page,
                page_size=query.page_size,
                facets={
                    "type": tuple(
                        KnowledgeFacet(value=k, count=v) for k, v in sorted(kinds.items())
                    ),
                    "status": tuple(
                        KnowledgeFacet(value="enabled" if k else "disabled", count=v)
                        for k, v in sorted(states.items())
                    ),
                },
            )

    async def submit_chunk_mutation(
        self,
        base_id: UUID,
        document_id: UUID,
        command: KnowledgeChunkMutationCommand,
        idempotency_key: UUID,
    ) -> KnowledgeOperationView:
        if self.worker is None:
            raise KnowledgeIngestionConfigurationRequired()
        async with operation_claim(
            self.session_factory, mutation_operation_id(base_id, idempotency_key), wait=True
        ):
            store = self.store
            operation = await self._find_mutation_receipt(
                base_id, document_id, idempotency_key, command_hash(command.model_dump(mode="json"))
            )
            if operation is None:
                for _ in range(3):
                    prepared = await prepare_chunk_mutation(
                        self.session_factory,
                        base_id=base_id,
                        document_id=document_id,
                        command=command,
                        reader=CanonicalReader(self.session_factory, store),
                        store=store,
                    )
                    try:
                        async with self.session_factory.begin() as session:
                            operation = await admit_chunk_mutation(
                                session,
                                base_id=base_id,
                                document_id=document_id,
                                command=command,
                                idempotency_key=idempotency_key,
                                prepared=prepared,
                            )
                    except AdmissionChanged:
                        continue
                    break
                else:
                    raise KnowledgeRevisionConflict()
            if operation.state == "queued" and operation.command_json.get("ready") is not True:
                materialize_mutation_command(self.store, operation, command)
                async with self.session_factory.begin() as session:
                    refreshed = await session.get(
                        KnowledgeMutation, operation.id, with_for_update=True
                    )
                    assert refreshed is not None
                    operation = refreshed
                    operation.command_json = {**operation.command_json, "ready": True}
                    await session.flush()
                    await session.refresh(operation)
            view = self._operation_view(operation)
        if view.state in {"queued", "running"}:
            await self._enqueue(view.operation_id)
        return view

    async def get_operation(self, operation_id: UUID) -> KnowledgeOperationView:
        async with self.session_factory() as session:
            operation = await session.get(KnowledgeMutation, operation_id)
            if operation is None:
                raise KnowledgeOperationNotFound()
            return self._operation_view(operation)

    @staticmethod
    def _operation_view(operation: KnowledgeMutation) -> KnowledgeOperationView:
        result = operation.result_json or {}
        return KnowledgeOperationView.model_validate(
            {
                "operation_id": operation.id,
                "state": operation.state,
                "items": result.get("items", ())
                if operation.state not in {"queued", "running"}
                else (),
                "published_version_id": result.get("publishedVersionId"),
                "error_category": operation.error_category,
            }
        )

    def _deletion_coordinator(self) -> KnowledgeDeletionCoordinator:
        if self.deletion_coordinator is None:
            raise KnowledgeIngestionConfigurationRequired()
        return self.deletion_coordinator

    async def delete_document(self, knowledge_base_id: UUID, document_id: UUID) -> DeletionView:
        deletion = self._deletion_coordinator()
        if self.worker is None:
            return await deletion.request_document_delete(knowledge_base_id, document_id)
        result = await deletion.admit_document(knowledge_base_id, document_id)
        if result.state != "deleted":
            await self.worker.enqueue_deletion(result.id)
        return result

    async def list_document_deletions(self, base_id: UUID) -> list[DocumentDeletionView]:
        async with self.session_factory() as session:
            await self._get_base_row(session, base_id)
            rows = (
                await session.execute(
                    select(KnowledgeDeletionJob, KnowledgeDocument.display_name)
                    .join(
                        KnowledgeDocument, KnowledgeDocument.id == KnowledgeDeletionJob.document_id
                    )
                    .where(KnowledgeDeletionJob.knowledge_base_id == base_id)
                    .order_by(KnowledgeDeletionJob.created_at.desc(), KnowledgeDeletionJob.id)
                )
            ).all()
            return [
                DocumentDeletionView(
                    document_id=job.document_id, display_name=name, state=job.state
                )
                for job, name in rows
                if job.document_id is not None
            ]

    async def delete_base(self, knowledge_base_id: UUID) -> DeletionView:
        return await self._deletion_coordinator().request_knowledge_base_delete(knowledge_base_id)

    def get_ingestion_policy(self) -> KnowledgeIngestionPolicyView:
        return KnowledgeIngestionPolicyView(
            formats=tuple(
                KnowledgeFormatCapabilityView(
                    extension=capability.extension,
                    mime_type=capability.mime_type,
                    parser_route=capability.parser_route,
                    native_location_kind=capability.location_kind,
                    visual_capability=capability.visual_capability,
                )
                for capability in sorted(FORMATS, key=lambda item: item.extension)
            ),
            max_files_per_selection=20,
            max_local_source_bytes=self.store.max_source_bytes,
            provider_submission_bytes=MINERU_POLICY.max_submission_bytes,
            provider_submission_pages=MINERU_POLICY.max_submission_pages,
            pdf_auto_segmentation=True,
        )

    async def recover_stale_local_staging(self) -> int:
        store = self.store
        candidates = store.stale_staging_job_ids(datetime.now(UTC) - timedelta(hours=24))
        if not candidates:
            return 0
        async with self.session_factory() as session:
            owned = frozenset(
                (
                    await session.scalars(
                        select(KnowledgeIngestionJob.id).where(
                            KnowledgeIngestionJob.id.in_(candidates)
                        )
                    )
                ).all()
            )
        return store.quarantine_unowned_staging(candidates, owned)

    async def create_base(self, request: KnowledgeBaseCreate) -> KnowledgeBaseView:
        async with self.session_factory.begin() as session:
            item = KnowledgeBase(
                id=uuid4(),
                name=request.name,
                description=request.description,
                chunk_template=request.chunk_template,
                index_profile=KnowledgeIndexProfile(encoding=DenseEncoding()).model_dump(
                    mode="json"
                ),
                sort_order=0,
                state=KnowledgeBaseState.ACTIVE,
            )
            session.add(item)
            await session.flush()
            return self._base_view(item)

    async def list_bases(self, include_deleting: bool = False) -> list[KnowledgeBaseView]:
        async with self.session_factory() as session:
            query = select(KnowledgeBase).where(KnowledgeBase.state != KnowledgeBaseState.DELETED)
            if not include_deleting:
                query = query.where(KnowledgeBase.state != KnowledgeBaseState.DELETING)
            rows = (
                await session.scalars(
                    query.order_by(
                        KnowledgeBase.sort_order, KnowledgeBase.created_at, KnowledgeBase.id
                    )
                )
            ).all()
            return [await self._base_view_with_counts(session, item) for item in rows]

    @staticmethod
    def _order_view(rows: list[KnowledgeBase]) -> KnowledgeBaseOrderView:
        ids = tuple(row.id for row in rows)
        digest = hashlib.sha256("\n".join(map(str, ids)).encode()).hexdigest()
        return KnowledgeBaseOrderView(base_ids=ids, order_revision=digest)

    async def get_base_order(self) -> KnowledgeBaseOrderView:
        async with self.session_factory() as session:
            rows = list(
                (
                    await session.scalars(
                        select(KnowledgeBase)
                        .where(KnowledgeBase.state == KnowledgeBaseState.ACTIVE)
                        .order_by(
                            KnowledgeBase.sort_order, KnowledgeBase.created_at, KnowledgeBase.id
                        )
                    )
                ).all()
            )
            return self._order_view(rows)

    async def reorder_bases(
        self, command: KnowledgeBaseOrderCommand, idempotency_key: UUID
    ) -> KnowledgeBaseOrderView:
        del idempotency_key
        async with self.session_factory.begin() as session:
            # Short catalog lock also excludes phantom inserts; never spans external calls.
            await session.execute(text("LOCK TABLE knowledge_bases IN SHARE ROW EXCLUSIVE MODE"))
            rows = list(
                (
                    await session.scalars(
                        select(KnowledgeBase)
                        .where(KnowledgeBase.state == KnowledgeBaseState.ACTIVE)
                        .order_by(
                            KnowledgeBase.sort_order, KnowledgeBase.created_at, KnowledgeBase.id
                        )
                    )
                ).all()
            )
            current = self._order_view(rows)
            if command.base_ids == current.base_ids:
                return current
            if (
                command.expected_order_revision != current.order_revision
                or len(command.base_ids) != len(set(command.base_ids))
                or set(command.base_ids) != set(current.base_ids)
            ):
                raise KnowledgeRevisionConflict()
            by_id = {row.id: row for row in rows}
            for index, item_id in enumerate(command.base_ids):
                by_id[item_id].sort_order = index
            await session.flush()
            return self._order_view([by_id[item_id] for item_id in command.base_ids])

    async def get_base(self, knowledge_base_id: UUID) -> KnowledgeBaseDetailView:
        async with self.session_factory() as session:
            item = await self._get_base_row(session, knowledge_base_id)
            base = await self._base_view_with_counts(session, item)
            documents = await self._list_document_rows(session, knowledge_base_id)
            return KnowledgeBaseDetailView(
                **base.model_dump(),
                documents=tuple(
                    [await self._document_view(session, row, item) for row in documents]
                ),
            )

    async def patch_base(
        self, knowledge_base_id: UUID, request: KnowledgeBasePatch
    ) -> KnowledgeBaseView:
        async with self.session_factory.begin() as session:
            item = await session.scalar(
                select(KnowledgeBase).where(KnowledgeBase.id == knowledge_base_id).with_for_update()
            )
            if item is None or item.state == KnowledgeBaseState.DELETED:
                raise KnowledgeBaseNotFound()
            if item.state != KnowledgeBaseState.ACTIVE:
                raise KnowledgeBaseNotWritable(knowledge_base_id)
            for field in request.model_fields_set:
                setattr(item, field, getattr(request, field))
            await session.flush()
            await session.refresh(item)
            return await self._base_view_with_counts(session, item)

    async def get_document_chunking(self, base_id: UUID, document_id: UUID) -> DocumentChunkingView:
        async with self.session_factory() as session:
            base = await self._get_base_row(session, base_id)
            document = await self._get_document_row(session, base_id, document_id)
            return await self._document_chunking_view(session, base, document)

    async def set_document_chunking(
        self, base_id: UUID, document_id: UUID, template: ChunkTemplateName | None
    ) -> DocumentChunkingView:
        async with self.session_factory.begin() as session:
            base = await session.get(KnowledgeBase, base_id, with_for_update=True)
            if base is None or base.state == KnowledgeBaseState.DELETED:
                raise KnowledgeBaseNotFound()
            if base.state != KnowledgeBaseState.ACTIVE:
                raise KnowledgeBaseNotWritable(base_id)
            document = await self._get_document_row(session, base_id, document_id)
            document.chunk_template = template
            view = await self._document_chunking_view(session, base, document)
            if template is not None and template not in view.compatible:
                raise KnowledgeChunkContentInvalid()
            return view

    async def _document_chunking_view(
        self, session: AsyncSession, base: KnowledgeBase, document: KnowledgeDocument
    ) -> DocumentChunkingView:
        canonical = await current_canonical(session, document.id)
        published = None
        filename = document.display_name
        if canonical is not None:
            manifest = await CanonicalReader(self.session_factory, self.store).load_read_manifest(
                canonical
            )
            filename = PurePosixPath(manifest.source.relative_path).name
            published = manifest.chunking
        return DocumentChunkingView(
            template=document.chunk_template,
            compatible=compatible_templates(filename),
            effective=resolve_template(
                filename, base.chunk_template, document.chunk_template
            ).freeze(),
            published=published,
        )

    async def get_enrichment(self, base_id: UUID) -> EnrichmentPlan:
        async with self.session_factory() as session:
            base = await self._get_base_row(session, base_id)
            return EnrichmentPlan.model_validate(base.enrichment_plan)

    async def get_compilation(self, base_id: UUID) -> CompilationPlan:
        async with self.session_factory() as session:
            base = await self._get_base_row(session, base_id)
            return CompilationPlan.model_validate(base.compilation_plan)

    async def set_compilation(self, base_id: UUID, plan: CompilationPlan) -> CompilationPlan:
        async with self.session_factory.begin() as session:
            base = await self._lock_settings_base(session, base_id)
            base.compilation_plan = plan.model_dump(mode="json")
            return plan

    async def reprocess_documents(
        self,
        base_id: UUID,
        command: DocumentReprocessingCommand,
        idempotency_key: UUID,
    ) -> tuple[KnowledgeIngestionView, ...]:
        outcomes = []
        async with self.session_factory.begin() as session:
            catalog = await session.get(KnowledgeGenerationCatalog, 1, with_for_update=True)
            if catalog is None:
                raise KnowledgeRevisionConflict()
            base = await self._lock_settings_base(session, base_id)
            reader = CanonicalReader(self.session_factory, self.store)
            for document_id in command.document_ids:
                document = await self._get_document_row(session, base_id, document_id)
                job_key = uuid5(idempotency_key, f"reprocess:{document_id}")
                job = await session.scalar(
                    select(KnowledgeIngestionJob).where(
                        KnowledgeIngestionJob.knowledge_base_id == base_id,
                        KnowledgeIngestionJob.idempotency_key == job_key,
                    )
                )
                if job is None:
                    job = await session.scalar(
                        select(KnowledgeIngestionJob)
                        .where(
                            KnowledgeIngestionJob.document_id == document_id,
                            KnowledgeIngestionJob.stage.not_in(
                                (
                                    IngestionStage.PUBLISHED,
                                    IngestionStage.DUPLICATE,
                                    IngestionStage.ACTION_REQUIRED,
                                    IngestionStage.RETRYABLE_FAILED,
                                    IngestionStage.TERMINAL_FAILED,
                                    IngestionStage.CANCELED,
                                )
                            ),
                        )
                        .order_by(KnowledgeIngestionJob.created_at.desc())
                        .limit(1)
                    )
                if job is not None:
                    outcomes.append(self._ingestion_view(job))
                    continue
                canonical = await current_canonical(session, document_id)
                if canonical is None:
                    raise KnowledgeRevisionConflict()
                manifest = await reader.load_read_manifest(canonical)
                source = await reader.load_source(canonical)
                reference = original_reference(source, canonical.id)
                await run_in_threadpool(self.store.verified_path, reference)
                suffix = PurePosixPath(manifest.source.relative_path).suffix
                job = KnowledgeIngestionJob(
                    id=uuid4(),
                    knowledge_base_id=base_id,
                    document_id=document_id,
                    source_revision_id=source.id,
                    candidate_canonical_id=uuid4(),
                    source_kind=source.source_kind,
                    display_name=document.display_name,
                    idempotency_key=job_key,
                    stage=IngestionStage.ACCEPTED,
                    progress=0,
                    chunking_plan=resolve_template(
                        "source" + suffix,
                        base.chunk_template,
                        document.chunk_template,
                    )
                    .freeze()
                    .model_dump(mode="json"),
                    enrichment_plan=base.enrichment_plan,
                    compilation_plan=base.compilation_plan,
                    checkpoint_json={
                        "intake": {
                            "sha256": source.sha256,
                            "sizeBytes": source.size_bytes,
                            "mediaType": source.source_mime_type,
                            "suffix": suffix,
                            "sourceIdentitySha256": document.source_identity_sha256,
                            "reuseCanonicalId": str(canonical.id),
                        }
                    },
                )
                session.add(job)
                if document.withdrawn_revision_id != canonical.id:
                    document.withdrawn_revision_id = canonical.id
                    catalog.revision += 1
                    await retire_projection(session, canonical.id)
                    await record_compilation_change(
                        session,
                        job.id,
                        base_id=base_id,
                        document_id=document.id,
                        previous=canonical.id,
                        current=None,
                    )
                await session.flush()
                await session.refresh(job)
                outcomes.append(self._ingestion_view(job))
        for outcome in outcomes:
            if outcome.stage in {IngestionStage.ACCEPTED, IngestionStage.SOURCE_PREPARED}:
                await self._enqueue(outcome.id)
        return tuple(outcomes)

    async def set_enrichment(self, base_id: UUID, plan: EnrichmentPlan) -> EnrichmentPlan:
        async with self.session_factory.begin() as session:
            base = await self._lock_settings_base(session, base_id)
            index = KnowledgeIndexProfile.model_validate(base.index_profile)
            if index.vector_input != "body" and not plan.option(index.vector_input).enabled:
                raise KnowledgeMetadataInvalid()
            base.enrichment_plan = plan.model_dump(mode="json")
            return plan

    async def get_document_metadata(self, base_id: UUID, document_id: UUID) -> DocumentMetadataView:
        async with self.session_factory() as session:
            base = await self._get_base_row(session, base_id)
            document = await self._get_document_row(session, base_id, document_id)
            return await self._metadata_view(
                document, base, await self._metadata_generation(session)
            )

    async def patch_document_metadata(
        self, base_id: UUID, command: DocumentMetadataBatch
    ) -> tuple[DocumentMetadataView, ...]:
        async with self.session_factory.begin() as session:
            catalog = await session.get(KnowledgeGenerationCatalog, 1, with_for_update=True)
            base = await self._lock_settings_base(session, base_id)
            manifest = await self._metadata_generation(session)
            plan = EnrichmentPlan.model_validate(base.enrichment_plan)
            updated = {}
            for item in sorted(command.documents, key=lambda item: item.document_id):
                document = await self._get_document_row(session, base_id, item.document_id)
                if item.expected_revision not in (None, document.metadata_revision):
                    raise KnowledgeRevisionConflict()
                try:
                    changes = validate_metadata(
                        plan.metadata_fields,
                        {key: value for key, value in item.values.items() if value is not None},
                    )
                except (KeyError, ValueError) as error:
                    raise KnowledgeMetadataInvalid() from error
                metadata = {
                    name: value
                    for name, value in document.manual_metadata.items()
                    if name not in item.values or item.values[name] is not None
                } | changes
                previous_revision = document.metadata_revision
                if document.manual_metadata != metadata:
                    document.manual_metadata = metadata
                    document.metadata_revision += 1
                view = await self._metadata_view(document, base, manifest)
                if (
                    self.index_profiles is not None
                    and view.canonical_revision_id is not None
                    and previous_revision != document.metadata_revision
                ):
                    canonical = await session.get(CanonicalRevision, view.canonical_revision_id)
                    if canonical is None:
                        raise KnowledgeRevisionConflict()
                    profile = KnowledgeIndexProfile.model_validate(base.index_profile)
                    await self.index_profiles.stage.publish_metadata(
                        session,
                        SourceScope(
                            base.id, document.id, canonical.source_revision_id, canonical.id
                        ),
                        profile,
                        previous_revision,
                        document.metadata_revision,
                        plan.metadata_fields,
                        view.values,
                    )
                    if catalog is not None:
                        catalog.revision += 1
                updated[document.id] = view
            return tuple(updated[item.document_id] for item in command.documents)

    async def _lock_settings_base(self, session: AsyncSession, base_id: UUID) -> KnowledgeBase:
        base = await session.get(KnowledgeBase, base_id, with_for_update=True)
        if base is None or base.state == KnowledgeBaseState.DELETED:
            raise KnowledgeBaseNotFound()
        if base.state != KnowledgeBaseState.ACTIVE:
            raise KnowledgeBaseNotWritable(base_id)
        return base

    async def _metadata_generation(self, session: AsyncSession) -> GenerationManifest | None:
        publication = await session.scalar(
            select(IndexGeneration.manifest_json)
            .join(
                KnowledgeGenerationCatalog,
                KnowledgeGenerationCatalog.current_generation_id == IndexGeneration.id,
            )
            .where(KnowledgeGenerationCatalog.id == 1, IndexGeneration.state == "published")
        )
        return GenerationManifest.model_validate(publication) if publication else None

    async def _metadata_view(
        self, document: KnowledgeDocument, base: KnowledgeBase, manifest: GenerationManifest | None
    ) -> DocumentMetadataView:
        canonical_id = None
        values: dict[str, MetadataValue] = {}
        if manifest is not None:
            artifacts = tuple(
                ref
                for ref in manifest.asset_refs
                if (ref.knowledge_base_id, ref.document_id) == (base.id, document.id)
                and ref.version_id in manifest.indexed_canonical_revision_ids
                and ref.relative_path.startswith(f"representations/{manifest.profile.sha256}/")
            )
            representation = next(
                (ref for ref in artifacts if ref.relative_path.endswith("/manifest.json")), None
            )
            canonical_id = representation.version_id if representation else None
            enrichment = next(
                (
                    ref
                    for ref in artifacts
                    if ref.version_id == canonical_id
                    and ref.relative_path.endswith("/enrichment.json")
                ),
                None,
            )
            if enrichment is not None and canonical_id is not None:
                receipt = await run_in_threadpool(
                    read_enrichment_receipt, self.store, enrichment, canonical_id
                )
                values.update(receipt.document_metadata)
        fields = EnrichmentPlan.model_validate(base.enrichment_plan).metadata_fields
        manual = {}
        for name, value in document.manual_metadata.items():
            if name in fields:
                try:
                    manual[name] = fields[name].normalize(value)
                except ValueError:
                    continue
        return DocumentMetadataView(
            document_id=document.id,
            canonical_revision_id=canonical_id,
            revision=document.metadata_revision,
            values=values | manual,
            manual_fields=tuple(sorted(manual)),
        )

    async def list_documents(self, knowledge_base_id: UUID) -> list[KnowledgeDocumentView]:
        async with self.session_factory() as session:
            base = await self._get_base_row(session, knowledge_base_id)
            return [
                await self._document_view(session, row, base)
                for row in await self._list_document_rows(session, knowledge_base_id)
            ]

    async def list_recoverable_ingestions(
        self, knowledge_base_id: UUID
    ) -> list[KnowledgeIngestionView]:
        async with self.session_factory() as session:
            await self._get_base_row(session, knowledge_base_id)
            rows = (
                await session.scalars(
                    select(KnowledgeIngestionJob)
                    .where(
                        KnowledgeIngestionJob.knowledge_base_id == knowledge_base_id,
                        KnowledgeIngestionJob.terminal_at.is_(None),
                    )
                    .order_by(
                        KnowledgeIngestionJob.created_at.desc(),
                        KnowledgeIngestionJob.id.desc(),
                    )
                    .limit(100)
                )
            ).all()
            return [self._ingestion_view(row) for row in rows]

    async def get_document(
        self, knowledge_base_id: UUID, document_id: UUID
    ) -> KnowledgeDocumentDetailView:
        async with self.session_factory() as session:
            # Head, version rows and scalar metadata belong to one observation.
            # This read snapshot acquires no owner/catalog row locks; patch
            # admission later rechecks its exact head and expected revision.
            await session.connection(execution_options={"isolation_level": "REPEATABLE READ"})
            document = await self._get_document_row(session, knowledge_base_id, document_id)
            versions = await self._list_version_rows(session, document_id)
            base = await self._get_base_row(session, knowledge_base_id)
            return KnowledgeDocumentDetailView(
                **(await self._document_view(session, document, base)).model_dump(),
                versions=tuple([await self._version_view(session, row) for row in versions]),
            )

    async def list_versions(
        self, knowledge_base_id: UUID, document_id: UUID
    ) -> list[KnowledgeDocumentVersionView]:
        async with self.session_factory() as session:
            await self._get_document_row(session, knowledge_base_id, document_id)
            return [
                await self._version_view(session, row)
                for row in await self._list_version_rows(session, document_id)
            ]

    async def accept_local_files(
        self, knowledge_base_id: UUID, request: LocalFileIngestionRequest
    ) -> tuple[KnowledgeIngestionView, ...]:
        async with self.session_factory() as session:
            base = await self._get_base_row(session, knowledge_base_id)
            if base.state != KnowledgeBaseState.ACTIVE:
                raise KnowledgeBaseNotWritable(knowledge_base_id)

        store = self.store
        source_adapter = LocalFileSource(store)
        outcomes: list[KnowledgeIngestionView] = []
        try:
            for selection in request.files:
                job_key = uuid5(request.idempotency_key, f"local-file:{selection.ordinal}")
                existing = await self._find_ingestion_by_key(knowledge_base_id, job_key)
                if existing is not None:
                    outcomes.append(existing)
                    continue
                job_id = uuid4()
                try:
                    staged = source_adapter.stage(job_id, selection.selected_path)
                except LocalFileSourceError as error:
                    outcomes.append(
                        await self._record_rejected_local_file(
                            knowledge_base_id,
                            job_id,
                            job_key,
                            source_adapter.safe_display_name(selection.selected_path),
                            error.category,
                        )
                    )
                    continue
                accepted = await self._commit_staged_source(
                    knowledge_base_id,
                    job_id,
                    job_key,
                    staged,
                    store,
                    source_kind=SourceKind.LOCAL_FILE,
                    display_url=None,
                    admission=request
                    if isinstance(request, VersionedLocalFileIngestionRequest)
                    else None,
                )
                outcomes.append(accepted)
        finally:
            for accepted in outcomes:
                if accepted.stage == IngestionStage.SOURCE_PREPARED:
                    await self._enqueue(accepted.id)
        return tuple(outcomes)

    async def accept_url(
        self,
        knowledge_base_id: UUID,
        request: UrlIngestionRequest,
        idempotency_key: UUID,
    ) -> KnowledgeIngestionView:
        async with self.session_factory() as session:
            base = await self._get_base_row(session, knowledge_base_id)
            if base.state != KnowledgeBaseState.ACTIVE:
                raise KnowledgeBaseNotWritable(knowledge_base_id)

        existing = await self._find_ingestion_by_key(knowledge_base_id, idempotency_key)
        if existing is not None:
            if existing.stage == IngestionStage.SOURCE_PREPARED:
                await self._enqueue(existing.id)
            return existing
        job_id = uuid4()
        store = self.store
        router = (
            self.url_source_router_factory(store)
            if self.url_source_router_factory is not None
            else UrlSourceRouter(store=store)
        )
        try:
            prepared = await router.prepare(request.url, job_id)
        except UrlSourceError as error:
            return await self._record_rejected_url(
                knowledge_base_id,
                job_id,
                idempotency_key,
                error.category,
            )
        accepted = await self._commit_staged_source(
            knowledge_base_id,
            job_id,
            idempotency_key,
            prepared.staged,
            store,
            source_kind=prepared.source_kind,
            display_url=prepared.display_url,
            versioned=True,
        )
        if accepted.stage == IngestionStage.SOURCE_PREPARED:
            await self._enqueue(accepted.id)
        return accepted

    async def get_ingestion(self, job_id: UUID) -> KnowledgeIngestionView:
        async with self.session_factory() as session:
            item = await session.get(KnowledgeIngestionJob, job_id)
            if item is None:
                raise KnowledgeIngestionNotFound()
            return self._ingestion_view(item)

    async def cancel_ingestion(self, job_id: UUID, idempotency_key: UUID) -> KnowledgeIngestionView:
        del idempotency_key
        async with self.session_factory.begin() as session:
            item = await session.scalar(
                select(KnowledgeIngestionJob)
                .where(KnowledgeIngestionJob.id == job_id)
                .with_for_update()
            )
            if item is None:
                raise KnowledgeIngestionNotFound()
            if item.stage in {
                IngestionStage.CANCELED,
                IngestionStage.PUBLISHED,
                IngestionStage.DUPLICATE,
                IngestionStage.TERMINAL_FAILED,
            }:
                return self._ingestion_view(item)
            now = datetime.now(UTC)
            item.cancel_requested_at = now
            item.checkpoint_json = {**item.checkpoint_json, "resumeStage": str(item.stage)}
            try:
                loaded = await load_operation_checkpoint(session, item.id)
            except ValueError:
                # Cancellation still applies to malformed/retired private state;
                # never translate it into a new processable checkpoint.
                pass
            else:
                write_operation_checkpoint(
                    item, loaded.checkpoint.model_copy(update={"stage": IngestionStage.CANCELED})
                )
            item.stage = IngestionStage.CANCELED
            item.safe_error_category = None
            item.finished_at = now
            item.terminal_at = now
            if item.candidate_canonical_id is not None:
                await retire_projection(session, item.candidate_canonical_id)
            await session.flush()
            await session.refresh(item)
            view = self._ingestion_view(item)
        await self._enqueue(view.id)
        return view

    async def retry_ingestion(self, job_id: UUID, idempotency_key: UUID) -> KnowledgeIngestionView:
        resumable = {
            IngestionStage.ACCEPTED,
            IngestionStage.SOURCE_PREPARED,
            IngestionStage.MINERU_SUBMITTED,
            IngestionStage.MINERU_PROCESSING,
            IngestionStage.ARTIFACTS_SAVED,
            IngestionStage.NORMALIZED,
            IngestionStage.CHUNKED,
            IngestionStage.EMBEDDED,
            IngestionStage.QDRANT_STAGED,
            IngestionStage.COVERAGE_VERIFIED,
        }
        async with self.session_factory.begin() as session:
            item = await session.scalar(
                select(KnowledgeIngestionJob)
                .where(KnowledgeIngestionJob.id == job_id)
                .with_for_update()
            )
            if item is None:
                raise KnowledgeIngestionNotFound()
            if item.checkpoint_json.get("retryKey") == str(idempotency_key):
                return self._ingestion_view(item)
            saved_batches = item.provider_request_ids_json.get("mineru")
            recoverable_normalization = (
                item.stage == IngestionStage.TERMINAL_FAILED
                and item.safe_error_category == KnowledgeErrorCategory.MINERU_OUTPUT_UNSUPPORTED
                and isinstance(item.checkpoint_json.get("mineruArtifactManifestSha256"), str)
            )
            recoverable_archive = (
                item.stage == IngestionStage.TERMINAL_FAILED
                and (
                    item.safe_error_category == KnowledgeErrorCategory.MINERU_OUTPUT_INVALID
                    or (
                        item.safe_error_category == KnowledgeErrorCategory.MINERU_PARSE_FAILED
                        and item.source_kind == SourceKind.LOCAL_FILE
                        and item.display_name.lower().endswith(".pdf")
                    )
                )
                and item.source_revision_id is not None
                and item.candidate_canonical_id is not None
                and isinstance(saved_batches, dict)
                and bool(saved_batches)
            )
            raw_resume = item.checkpoint_json.get("resumeStage")
            recoverable_index = (
                item.stage == IngestionStage.TERMINAL_FAILED
                and item.safe_error_category == KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED
                and raw_resume
                in {
                    IngestionStage.CHUNKED,
                    IngestionStage.QDRANT_STAGED,
                    IngestionStage.COVERAGE_VERIFIED,
                }
                and item.candidate_canonical_id is not None
            )
            if recoverable_index:
                canonical = await session.get(CanonicalRevision, item.candidate_canonical_id)
                if canonical is None or (
                    canonical.document_id != item.document_id
                    or canonical.source_revision_id != item.source_revision_id
                ):
                    raise KnowledgeIngestionStateMismatch()
                try:
                    await CanonicalReader(self.session_factory, self.store).load_manifest(canonical)
                except (ArtifactStoreError, OSError, ValueError):
                    raise KnowledgeIngestionStateMismatch() from None
            if not (
                recoverable_archive or recoverable_normalization or recoverable_index
            ) and item.stage not in {
                IngestionStage.RETRYABLE_FAILED,
                IngestionStage.ACTION_REQUIRED,
                IngestionStage.CANCELED,
            }:
                raise KnowledgeIngestionStateMismatch()
            # An explicit retry may revalidate the same immutable vendor result.
            # The parse stage checks every saved batch/source identity again.
            if recoverable_normalization:
                raw_resume = IngestionStage.ARTIFACTS_SAVED
            elif recoverable_archive:
                raw_resume = IngestionStage.MINERU_PROCESSING
            try:
                resume = IngestionStage(str(raw_resume))
            except ValueError:
                raise KnowledgeIngestionStateMismatch() from None
            if resume not in resumable:
                raise KnowledgeIngestionStateMismatch()
            if item.chunking_plan is not None and resume in {
                IngestionStage.QDRANT_STAGED,
                IngestionStage.COVERAGE_VERIFIED,
            }:
                resume = IngestionStage.CHUNKED
            try:
                loaded = await load_operation_checkpoint(session, item.id)
            except ValueError:
                raise KnowledgeIngestionStateMismatch() from None
            write_operation_checkpoint(item, loaded.checkpoint.model_copy(update={"stage": resume}))
            item.stage = resume
            item.attempt += 1
            item.generation = uuid4()
            item.checkpoint_json = {**item.checkpoint_json, "retryKey": str(idempotency_key)}
            item.cancel_requested_at = None
            item.finished_at = None
            item.started_at = None
            item.safe_error_category = None
            item.terminal_at = None
            await session.flush()
            await session.refresh(item)
            view = self._ingestion_view(item)
        await self._enqueue(view.id)
        return view

    async def _enqueue(self, job_id: UUID) -> None:
        if self.worker is not None:
            await self.worker.enqueue(job_id)

    async def _find_ingestion_by_key(
        self, knowledge_base_id: UUID, job_key: UUID
    ) -> KnowledgeIngestionView | None:
        async with self.session_factory() as session:
            item = await session.scalar(
                select(KnowledgeIngestionJob).where(
                    KnowledgeIngestionJob.knowledge_base_id == knowledge_base_id,
                    KnowledgeIngestionJob.idempotency_key == job_key,
                )
            )
            if item is None:
                return None
            view = self._ingestion_view(item)
        if item.stage == IngestionStage.ACCEPTED:
            async with operation_claim(self.session_factory, item.id) as acquired:
                if acquired:
                    return await self._finish_source_intake(item.id, self.store)
        return view

    async def _record_rejected_local_file(
        self,
        knowledge_base_id: UUID,
        job_id: UUID,
        job_key: UUID,
        display_name: str,
        category: KnowledgeErrorCategory,
    ) -> KnowledgeIngestionView:
        now = datetime.now(UTC)
        async with self.session_factory.begin() as session:
            item = KnowledgeIngestionJob(
                id=job_id,
                knowledge_base_id=knowledge_base_id,
                document_id=None,
                source_kind=SourceKind.LOCAL_FILE,
                idempotency_key=job_key,
                display_name=display_name,
                stage=IngestionStage.TERMINAL_FAILED,
                progress=0,
                attempt=1,
                safe_error_category=category,
                terminal_at=now,
            )
            session.add(item)
            await session.flush()
            return self._ingestion_view(item)

    async def _record_rejected_url(
        self,
        knowledge_base_id: UUID,
        job_id: UUID,
        job_key: UUID,
        category: KnowledgeErrorCategory,
    ) -> KnowledgeIngestionView:
        now = datetime.now(UTC)
        async with self.session_factory.begin() as session:
            item = KnowledgeIngestionJob(
                id=job_id,
                knowledge_base_id=knowledge_base_id,
                document_id=None,
                source_kind=SourceKind.WEB_PAGE,
                idempotency_key=job_key,
                display_name="URL source",
                stage=IngestionStage.TERMINAL_FAILED,
                progress=0,
                attempt=1,
                safe_error_category=category,
                terminal_at=now,
            )
            session.add(item)
            await session.flush()
            return self._ingestion_view(item)

    async def _commit_staged_local_file(
        self,
        knowledge_base_id: UUID,
        job_id: UUID,
        job_key: UUID,
        staged: StagedSource,
        store: ArtifactStore,
    ) -> KnowledgeIngestionView:
        return await self._commit_staged_source(
            knowledge_base_id,
            job_id,
            job_key,
            staged,
            store,
            source_kind=SourceKind.LOCAL_FILE,
            display_url=None,
        )

    async def _commit_staged_source(
        self,
        knowledge_base_id: UUID,
        job_id: UUID,
        job_key: UUID,
        staged: StagedSource,
        store: ArtifactStore,
        *,
        source_kind: SourceKind,
        display_url: str | None,
        admission: VersionedLocalFileIngestionRequest | None = None,
        versioned: bool = False,
    ) -> KnowledgeIngestionView:
        async with operation_claim(self.session_factory, job_id, wait=True):
            return await self._reserve_staged_source(
                knowledge_base_id,
                job_id,
                job_key,
                staged,
                store,
                source_kind=source_kind,
                display_url=display_url,
                admission=admission,
                versioned=versioned or admission is not None,
            )

    async def _reserve_staged_source(
        self,
        knowledge_base_id: UUID,
        job_id: UUID,
        job_key: UUID,
        staged: StagedSource,
        store: ArtifactStore,
        *,
        source_kind: SourceKind,
        display_url: str | None,
        admission: VersionedLocalFileIngestionRequest | None = None,
        versioned: bool = False,
    ) -> KnowledgeIngestionView:
        async with self.session_factory.begin() as session:
            base = await session.scalar(
                select(KnowledgeBase).where(KnowledgeBase.id == knowledge_base_id).with_for_update()
            )
            if base is None:
                store.discard_staged(staged)
                raise KnowledgeBaseNotFound()
            if base.state != KnowledgeBaseState.ACTIVE:
                store.discard_staged(staged)
                raise KnowledgeBaseNotWritable(knowledge_base_id)

            # Same-key retries are checked again under the base admission lock.
            prior = await session.scalar(
                select(KnowledgeIngestionJob).where(
                    KnowledgeIngestionJob.knowledge_base_id == knowledge_base_id,
                    KnowledgeIngestionJob.idempotency_key == job_key,
                )
            )
            if prior is not None:
                store.discard_staged(staged)
                return self._ingestion_view(prior)
            duplicate_source = (
                await session.scalar(
                    select(SourceRevision)
                    .join(KnowledgeDocument, KnowledgeDocument.id == SourceRevision.document_id)
                    .where(
                        SourceRevision.knowledge_base_id == knowledge_base_id,
                        SourceRevision.sha256 == staged.sha256,
                        KnowledgeDocument.source_kind == source_kind,
                        KnowledgeDocument.state != DocumentState.DELETED,
                    )
                    .order_by(SourceRevision.created_at, SourceRevision.id)
                    .limit(1)
                )
                if not versioned
                else None
            )
            if duplicate_source is not None:
                store.discard_staged(staged)
                prior_root = await session.scalar(
                    select(KnowledgeIngestionJob.candidate_canonical_id)
                    .where(
                        KnowledgeIngestionJob.source_revision_id == duplicate_source.id,
                        KnowledgeIngestionJob.candidate_canonical_id.is_not(None),
                    )
                    .order_by(KnowledgeIngestionJob.created_at)
                    .limit(1)
                )
                job = KnowledgeIngestionJob(
                    id=job_id,
                    knowledge_base_id=knowledge_base_id,
                    document_id=duplicate_source.document_id,
                    source_revision_id=duplicate_source.id,
                    candidate_canonical_id=prior_root,
                    source_kind=source_kind,
                    idempotency_key=job_key,
                    display_name=staged.display_name,
                    stage=IngestionStage.DUPLICATE,
                    progress=100,
                    safe_error_category=KnowledgeErrorCategory.DUPLICATE_CONTENT,
                    terminal_at=datetime.now(UTC),
                    checkpoint_json={"sourceSha256": staged.sha256},
                )
                session.add(job)
                await session.flush()
                return self._ingestion_view(job)
            document = None
            if not versioned:
                document = await session.scalar(
                    select(KnowledgeDocument)
                    .where(
                        KnowledgeDocument.knowledge_base_id == knowledge_base_id,
                        KnowledgeDocument.source_identity_sha256 == staged.source_identity_sha256,
                        KnowledgeDocument.state != DocumentState.DELETED,
                    )
                    .with_for_update()
                )
            elif admission is not None and admission.replace_document_id is not None:
                try:
                    document = await self._get_document_row(
                        session, knowledge_base_id, admission.replace_document_id
                    )
                except KnowledgeDocumentNotFound:
                    store.discard_staged(staged)
                    raise
            if document is None:
                document_id = uuid4()
                display_name = staged.display_name
                if versioned:
                    names = set(
                        await session.scalars(
                            select(KnowledgeDocument.display_name).where(
                                KnowledgeDocument.knowledge_base_id == knowledge_base_id,
                                KnowledgeDocument.state != DocumentState.DELETED,
                            )
                        )
                    )
                    filename = PurePosixPath(display_name)
                    ordinal = 1
                    while display_name in names:
                        ending = f" ({ordinal}){filename.suffix}"
                        display_name = filename.stem[: 255 - len(ending)] + ending
                        ordinal += 1
                document = KnowledgeDocument(
                    id=document_id,
                    knowledge_base_id=knowledge_base_id,
                    source_kind=source_kind,
                    source_identity_sha256=(
                        hashlib.sha256(document_id.bytes).hexdigest()
                        if versioned
                        else staged.source_identity_sha256
                    ),
                    display_name=display_name,
                    display_url=display_url,
                    state=DocumentState.PROCESSING,
                )
                session.add(document)
                await session.flush()
            elif admission is None:
                document.display_name = staged.display_name
                document.display_url = display_url
            candidate_id = uuid4()
            # Persist discoverable root reservation before touching immutable files.
            job = KnowledgeIngestionJob(
                id=job_id,
                knowledge_base_id=knowledge_base_id,
                document_id=document.id,
                candidate_canonical_id=candidate_id,
                source_kind=source_kind,
                idempotency_key=job_key,
                display_name=document.display_name,
                chunking_plan=resolve_template(
                    "source" + staged.suffix, base.chunk_template, document.chunk_template
                )
                .freeze()
                .model_dump(mode="json")
                if versioned
                else None,
                enrichment_plan=base.enrichment_plan if versioned else None,
                compilation_plan=base.compilation_plan if versioned else None,
                stage=IngestionStage.ACCEPTED,
                progress=0,
                checkpoint_json={
                    "intake": {
                        "sha256": staged.sha256,
                        "sizeBytes": staged.size_bytes,
                        "mediaType": staged.source_mime_type,
                        "suffix": staged.suffix,
                        "sourceIdentitySha256": staged.source_identity_sha256,
                    }
                },
            )
            session.add(job)
            await session.flush()
        return await self._finish_source_intake(job_id, store, staged=staged)

    async def _finish_source_intake(
        self, job_id: UUID, store: ArtifactStore, *, staged: StagedSource | None = None
    ) -> KnowledgeIngestionView:
        return await _finish_source_intake(self.session_factory, store, job_id, staged=staged)

    @staticmethod
    def _segment_metadata(page_count: int, segments: tuple[SourceSegment, ...]) -> bytes:
        payload = {
            "pageCount": page_count,
            "schemaVersion": 1,
            "segments": [
                {
                    "artifact": f"derived/segments/{item.id}.pdf",
                    "corePageEnd": item.core_page_end,
                    "corePageStart": item.core_page_start,
                    "id": str(item.id),
                    "kind": (
                        "full"
                        if len(segments) == 1
                        and item.core_page_start == 0
                        and item.core_page_end == page_count - 1
                        else "range"
                    ),
                    "pageMap": [
                        {
                            "coreOwner": page in item.core_pages,
                            "localPageIndex": item.local_page_index(page),
                            "originalPageIndex": page,
                        }
                        for page in range(item.submitted_page_start, item.submitted_page_end + 1)
                    ],
                    "sha256": item.sha256,
                    "sizeBytes": item.size_bytes,
                    "submittedPageEnd": item.submitted_page_end,
                    "submittedPageStart": item.submitted_page_start,
                }
                for item in segments
            ],
        }
        return (
            json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n"
        ).encode()

    async def _get_base_row(self, session: AsyncSession, item_id: UUID) -> KnowledgeBase:
        item = await session.get(KnowledgeBase, item_id)
        if item is None or item.state == KnowledgeBaseState.DELETED:
            raise KnowledgeBaseNotFound()
        return item

    async def _get_document_row(
        self, session: AsyncSession, base_id: UUID, document_id: UUID
    ) -> KnowledgeDocument:
        item = await session.scalar(
            select(KnowledgeDocument).where(
                KnowledgeDocument.id == document_id,
                KnowledgeDocument.knowledge_base_id == base_id,
                KnowledgeDocument.state.not_in(
                    (DocumentState.DELETING, DocumentState.DELETE_FAILED, DocumentState.DELETED)
                ),
            )
        )
        if item is None:
            raise KnowledgeDocumentNotFound()
        return item

    async def _get_version_document(
        self,
        session: AsyncSession,
        base_id: UUID,
        document_id: UUID,
        version_id: UUID,
    ) -> KnowledgeDocument:
        retained = await session.get(KnowledgeCitationRetention, version_id)
        if retained is not None:
            item = await session.get(KnowledgeDocument, document_id)
            if item is not None and item.knowledge_base_id == base_id:
                return item
            raise KnowledgeAssetNotFound()
        await self._get_base_row(session, base_id)
        return await self._get_document_row(session, base_id, document_id)

    async def _list_document_rows(
        self, session: AsyncSession, base_id: UUID
    ) -> list[KnowledgeDocument]:
        return list(
            (
                await session.scalars(
                    select(KnowledgeDocument)
                    .where(
                        KnowledgeDocument.knowledge_base_id == base_id,
                        KnowledgeDocument.state.not_in(
                            (
                                DocumentState.DELETING,
                                DocumentState.DELETE_FAILED,
                                DocumentState.DELETED,
                            )
                        ),
                    )
                    .order_by(KnowledgeDocument.created_at, KnowledgeDocument.id)
                )
            ).all()
        )

    async def _list_version_rows(
        self, session: AsyncSession, document_id: UUID
    ) -> list[CanonicalRevision]:
        return list(
            (
                await session.scalars(
                    select(CanonicalRevision)
                    .where(CanonicalRevision.document_id == document_id)
                    .order_by(CanonicalRevision.revision_number.desc())
                )
            ).all()
        )

    async def _base_view_with_counts(
        self, session: AsyncSession, item: KnowledgeBase
    ) -> KnowledgeBaseView:
        counts = (
            await session.execute(
                select(
                    func.count(KnowledgeDocument.id),
                    func.count(KnowledgeDocument.id).filter(
                        KnowledgeDocument.state == DocumentState.PROCESSING
                    ),
                    func.count(KnowledgeDocument.id).filter(
                        KnowledgeDocument.state.in_(
                            (DocumentState.FAILED, DocumentState.DELETE_FAILED)
                        )
                    ),
                ).where(
                    KnowledgeDocument.knowledge_base_id == item.id,
                    KnowledgeDocument.state.not_in(
                        (DocumentState.DELETING, DocumentState.DELETE_FAILED, DocumentState.DELETED)
                    ),
                )
            )
        ).one()
        return self._base_view(item, *(int(value) for value in counts))

    @staticmethod
    def _base_view(
        item: KnowledgeBase,
        document_count: int = 0,
        processing_count: int = 0,
        failed_count: int = 0,
    ) -> KnowledgeBaseView:
        return KnowledgeBaseView(
            id=item.id,
            name=item.name,
            description=item.description,
            chunk_template=item.chunk_template,
            sort_order=item.sort_order,
            state=item.state,
            document_count=document_count,
            processing_count=processing_count,
            failed_count=failed_count,
            created_at=item.created_at,
            updated_at=item.updated_at,
        )

    async def _document_view(
        self, session: AsyncSession, item: KnowledgeDocument, base: KnowledgeBase
    ) -> KnowledgeDocumentView:
        version = await current_canonical(session, item.id)
        source = (
            await session.get(SourceRevision, version.source_revision_id)
            if version
            else await session.scalar(
                select(SourceRevision)
                .where(SourceRevision.document_id == item.id)
                .order_by(SourceRevision.created_at.desc())
                .limit(1)
            )
        )
        chunk_count = None
        filename = item.display_name
        published_template = None
        index_coverage: Literal["complete", "partial", "unverified"] | None = None
        if version is not None:
            metadata = await CanonicalReader(self.session_factory, self.store).load_browse_metadata(
                session, version
            )
            chunk_count = len(metadata.blocks)
            filename = "source" + metadata.source_suffix
            published_template = metadata.published_template
            manifest = await session.scalar(
                select(IndexGeneration.manifest_json)
                .join(
                    KnowledgeGenerationCatalog,
                    KnowledgeGenerationCatalog.current_generation_id == IndexGeneration.id,
                )
                .where(
                    KnowledgeGenerationCatalog.id == 1,
                    IndexGeneration.manifest_json["indexed_canonical_revision_ids"].contains(
                        [str(version.id)]
                    ),
                )
            )
            if manifest is None or metadata.inventory_status == "unknown":
                index_coverage = "unverified"
            elif metadata.inventory_status == "partial" or await _has_document_coverage_gap(
                self.store, source, version.id, manifest["coverage_gaps"]
            ):
                index_coverage = "partial"
            else:
                index_coverage = "complete"
        job = await session.scalar(
            select(KnowledgeIngestionJob)
            .where(
                KnowledgeIngestionJob.document_id == item.id,
                KnowledgeIngestionJob.stage != IngestionStage.DUPLICATE,
            )
            .order_by(KnowledgeIngestionJob.created_at.desc(), KnowledgeIngestionJob.id.desc())
            .limit(1)
        )
        return KnowledgeDocumentView(
            effective_template=resolve_template(
                filename, base.chunk_template, item.chunk_template
            ).name,
            published_template=published_template,
            id=item.id,
            knowledge_base_id=item.knowledge_base_id,
            source_kind=item.source_kind,
            display_name=item.display_name,
            display_url=item.display_url,
            current_version_id=version.id if version else None,
            state=item.state,
            enabled=item.enabled,
            revision=item.revision,
            index_coverage=index_coverage,
            chunk_count=chunk_count,
            source_mime_type=source.source_mime_type if source else None,
            source_size_bytes=source.size_bytes if source else None,
            latest_ingestion=self._ingestion_view(job) if job else None,
            created_at=item.created_at,
            updated_at=item.updated_at,
        )

    async def _version_view(
        self, session: AsyncSession, item: CanonicalRevision
    ) -> KnowledgeDocumentVersionView:
        reader = CanonicalReader(self.session_factory, self.store)
        manifest = await reader.load_read_manifest(item)
        source = await session.get(SourceRevision, item.source_revision_id)
        assert source is not None
        browse = await reader.load_browse_metadata(session, item)
        return KnowledgeDocumentVersionView(
            id=item.id,
            version_number=item.revision_number,
            source_revision_id=source.id,
            source_sha256=source.sha256,
            canonical_manifest_sha256=item.manifest_sha256,
            parser_version=item.parser_version,
            normalizer_version=item.normalizer_version,
            source_mime_type=source.source_mime_type,
            source_size_bytes=source.size_bytes,
            segmented=None,
            segment_count=None,
            block_count=len(manifest.blocks),
            chunk_count=len(browse.blocks),
            point_count=None,
            publish_state=await canonical_publication_state(session, item),
            created_at=item.created_at,
            published_at=None,
        )

    @staticmethod
    def _ingestion_view(item: KnowledgeIngestionJob) -> KnowledgeIngestionView:
        segment_count = item.expected_counts_json.get("segmentCount")
        return KnowledgeIngestionView(
            id=item.id,
            knowledge_base_id=item.knowledge_base_id,
            document_id=item.document_id,
            source_kind=item.source_kind,
            display_name=item.display_name,
            stage=item.stage,
            progress=item.progress,
            attempt=item.attempt,
            segment_count=segment_count if isinstance(segment_count, int) else None,
            error_category=item.safe_error_category,
            created_at=item.created_at,
            updated_at=item.updated_at,
        )


async def resume_source_under_claim(
    session_factory: async_sessionmaker[AsyncSession], store: ArtifactStore, job_id: UUID
) -> None:
    """Recover only committed owned bytes; caller already holds operation_claim.

    This stateless entry shares the service's source-intake implementation and
    never acquires another physical-connection claim or reopens a native path.
    """
    await _finish_source_intake(session_factory, store, job_id)


async def _finish_source_intake(
    session_factory: async_sessionmaker[AsyncSession],
    store: ArtifactStore,
    job_id: UUID,
    *,
    staged: StagedSource | None = None,
) -> KnowledgeIngestionView:
    from src.modules.knowledge.artifacts.manifest import ArtifactRecord
    from src.modules.knowledge.artifacts.store import ArtifactStoreError

    async with session_factory.begin() as session:
        reserved = await session.get(KnowledgeIngestionJob, job_id)
        if (
            reserved is None
            or reserved.document_id is None
            or reserved.candidate_canonical_id is None
        ):
            raise KnowledgeIngestionNotFound()
        knowledge_base_id, document_id = reserved.knowledge_base_id, reserved.document_id
        ids = ArtifactIds(knowledge_base_id, document_id, reserved.candidate_canonical_id)
        base = await session.get(KnowledgeBase, knowledge_base_id, with_for_update=True)
        document = await session.get(KnowledgeDocument, document_id, with_for_update=True)
        job = await session.get(KnowledgeIngestionJob, job_id, with_for_update=True)
        if (
            base is None
            or base.state != KnowledgeBaseState.ACTIVE
            or document is None
            or document.state
            in {DocumentState.DELETING, DocumentState.DELETE_FAILED, DocumentState.DELETED}
            or job is None
        ):
            if staged is not None:
                store.discard_staged(staged)
            raise KnowledgeRevisionConflict()
        # Another owner may have finished between a retry's read and its claim.
        if job.stage != IngestionStage.ACCEPTED or job.cancel_requested_at is not None:
            if staged is not None:
                store.discard_staged(staged)
            return KnowledgeService._ingestion_view(job)
        expected = job.checkpoint_json.get("intake", {})
        try:
            suffix = expected["suffix"]
            if suffix not in MINERU_POLICY.accepted_extensions:
                raise ValueError("invalid source suffix")
            source_record = ArtifactRecord(
                PurePosixPath("source/original" + suffix),
                expected["mediaType"],
                "source",
                expected["sizeBytes"],
                expected["sha256"],
            )
            if staged is not None:
                actual = store.commit_source(ids, staged)
                if (actual.sha256, actual.size_bytes, actual.relative_path) != (
                    source_record.sha256,
                    source_record.size_bytes,
                    source_record.relative_path,
                ):
                    raise ValueError("source measurement mismatch")
            reuse = expected.get("reuseCanonicalId")
            if isinstance(reuse, str):
                previous = await session.get(CanonicalRevision, UUID(reuse))
                if (
                    previous is None
                    or previous.document_id != document.id
                    or previous.source_revision_id != job.source_revision_id
                ):
                    raise ValueError("reprocessing source ownership mismatch")
                previous_ids = ArtifactIds(knowledge_base_id, document_id, previous.id)

                def copy_source() -> None:
                    with store.open_verified(
                        store.reference(previous_ids, source_record)
                    ) as stream:
                        store.write_immutable(ids, source_record.relative_path, stream)

                await run_in_threadpool(copy_source)
            with store.open_verified(store.reference(ids, source_record)) as stream:
                stream.read(1)
        except (KeyError, TypeError, ValueError, OSError, ArtifactStoreError):
            job.stage = IngestionStage.TERMINAL_FAILED
            job.safe_error_category = KnowledgeErrorCategory.ARTIFACT_INTEGRITY_FAILED
            job.terminal_at = datetime.now(UTC)
            await session.flush()
            await session.refresh(job)
            return KnowledgeService._ingestion_view(job)
        staged = StagedSource(
            job_id=job_id,
            path=store.version_root(ids) / str(source_record.relative_path),
            suffix=suffix,
            size_bytes=source_record.size_bytes,
            sha256=source_record.sha256,
            display_name=job.display_name,
            source_identity_sha256=expected["sourceIdentitySha256"],
            source_mime_type=source_record.media_type,
        )
        source_kind = SourceKind(job.source_kind)
        source = await CanonicalWriter(session_factory, store).register_source(
            session,
            source_revision_id=uuid4(),
            ids=ids,
            source=source_record,
            media_type=staged.source_mime_type,
            source_kind=source_kind,
        )
        job.source_revision_id = source.id
        source_metadata = (
            json.dumps(
                {
                    "displayName": staged.display_name,
                    "mediaType": staged.source_mime_type,
                    "sha256": staged.sha256,
                    "sizeBytes": staged.size_bytes,
                },
                ensure_ascii=False,
                separators=(",", ":"),
                sort_keys=True,
            )
            + "\n"
        ).encode()
        metadata_record = store.write_immutable(
            ids, PurePosixPath("source/source.json"), BytesIO(source_metadata)
        )
        records = [source_record, metadata_record]
        stage = IngestionStage.SOURCE_PREPARED
        progress = 20
        error_category = non_pdf_oversize_category(staged.suffix, staged.size_bytes)
        segment_count = 0
        if staged.suffix == ".pdf":
            try:
                segmenter = PdfSegmenter(max_source_bytes=store.max_source_bytes)
                committed_source = store.version_root(ids).joinpath(
                    *source_record.relative_path.parts
                )
                plan = segmenter.plan(committed_source)
                segments = segmenter.materialize(
                    committed_source,
                    plan,
                    store.root / "staging" / str(job_id) / "segments",
                )
                for segment in segments:
                    with segment.path.open("rb") as stream:
                        records.append(
                            store.write_immutable(
                                ids,
                                PurePosixPath(f"derived/segments/{segment.id}.pdf"),
                                stream,
                            )
                        )
                segment_metadata = KnowledgeService._segment_metadata(plan.page_count, segments)
                records.append(
                    store.write_immutable(
                        ids,
                        PurePosixPath("derived/source-segments.json"),
                        BytesIO(segment_metadata),
                    )
                )
                segment_count = len(segments)
            except PdfSegmentError as error:
                error_category = error.category
            finally:
                store.discard_job_staging(job_id)

        terminal_at = None
        if error_category is not None:
            stage = (
                IngestionStage.ACTION_REQUIRED
                if error_category
                in {
                    KnowledgeErrorCategory.OVERSIZE_REQUIRES_PDF,
                    KnowledgeErrorCategory.PDF_SINGLE_PAGE_TOO_LARGE,
                }
                else IngestionStage.TERMINAL_FAILED
            )
            progress = 100
            terminal_at = datetime.now(UTC)
            document.state = DocumentState.FAILED

        manifest_record = store.write_manifest(ids, tuple(records))
        job.stage = stage
        job.progress = progress
        job.checkpoint_json = {
            **job.checkpoint_json,
            "artifactManifestSha256": manifest_record.sha256,
            "segmentCount": segment_count,
            "sourceSha256": staged.sha256,
            "sourceSizeBytes": staged.size_bytes,
        }
        job.expected_counts_json = {"segmentCount": segment_count}
        job.source_url_sha256 = (
            staged.source_identity_sha256 if source_kind != SourceKind.LOCAL_FILE else None
        )
        job.safe_error_category = error_category
        job.terminal_at = terminal_at
        await session.flush()
        await session.refresh(job)
        return KnowledgeService._ingestion_view(job)
