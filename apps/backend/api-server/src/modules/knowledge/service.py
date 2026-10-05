"""Transactional owner for the global knowledge catalog and source acceptance."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from io import BytesIO
from pathlib import Path, PurePosixPath
from typing import Protocol
from uuid import UUID, uuid4, uuid5

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactStore, StagedSource
from src.modules.knowledge.composition import KnowledgeIntegrations
from src.modules.knowledge.deletion import KnowledgeDeletionCoordinator
from src.modules.knowledge.enums import (
    DocumentState,
    IngestionStage,
    KnowledgeBaseState,
    KnowledgeErrorCategory,
    SourceKind,
    VersionPublishState,
)
from src.modules.knowledge.exceptions import (
    KnowledgeBaseNotFound,
    KnowledgeBaseNotWritable,
    KnowledgeDocumentNotFound,
    KnowledgeIngestionConfigurationRequired,
    KnowledgeIngestionNotFound,
    KnowledgeIngestionStateMismatch,
)
from src.modules.knowledge.ingestion.sources.local_file import LocalFileSource, LocalFileSourceError
from src.modules.knowledge.ingestion.sources.pdf_segments import (
    PdfSegmenter,
    PdfSegmentError,
    SourceSegment,
    non_pdf_oversize_category,
)
from src.modules.knowledge.ingestion.sources.url import (
    DirectFileSource,
    PublicWebPageSource,
    UrlSourceError,
    UrlSourceRouter,
)
from src.modules.knowledge.models import (
    KnowledgeBase,
    KnowledgeDocument,
    KnowledgeDocumentVersion,
    KnowledgeIngestionJob,
)
from src.modules.knowledge.provider_policy import MINERU_POLICY
from src.modules.knowledge.schemas import (
    DeletionView,
    KnowledgeBaseCreate,
    KnowledgeBaseDetailView,
    KnowledgeBasePatch,
    KnowledgeBaseView,
    KnowledgeDocumentDetailView,
    KnowledgeDocumentVersionView,
    KnowledgeDocumentView,
    KnowledgeIngestionPolicyView,
    KnowledgeIngestionView,
    LocalFileIngestionRequest,
    UrlIngestionRequest,
)


class KnowledgeEnqueuer(Protocol):
    async def enqueue(self, job_id: UUID) -> None: ...


@dataclass(frozen=True, slots=True)
class KnowledgeService:
    session_factory: async_sessionmaker[AsyncSession]
    artifact_root: Path
    integrations: KnowledgeIntegrations | None
    max_source_bytes: int
    url_source_router_factory: Callable[[ArtifactStore], UrlSourceRouter] | None = None
    worker: KnowledgeEnqueuer | None = None

    def _deletion_coordinator(self) -> KnowledgeDeletionCoordinator:
        if self.integrations is None:
            raise KnowledgeIngestionConfigurationRequired()
        return KnowledgeDeletionCoordinator(
            self.session_factory,
            ArtifactStore(self.artifact_root, max_source_bytes=self.max_source_bytes),
            self.integrations.vector_store,
        )

    async def delete_document(self, knowledge_base_id: UUID, document_id: UUID) -> DeletionView:
        return await self._deletion_coordinator().request_document_delete(
            knowledge_base_id, document_id
        )

    async def delete_base(self, knowledge_base_id: UUID) -> DeletionView:
        return await self._deletion_coordinator().request_knowledge_base_delete(knowledge_base_id)

    def get_ingestion_policy(self) -> KnowledgeIngestionPolicyView:
        return KnowledgeIngestionPolicyView(
            accepted_extensions=tuple(sorted(MINERU_POLICY.accepted_extensions)),
            max_files_per_selection=20,
            max_local_source_bytes=self.max_source_bytes,
            provider_submission_bytes=MINERU_POLICY.max_submission_bytes,
            provider_submission_pages=MINERU_POLICY.max_submission_pages,
            pdf_auto_segmentation=True,
            segment_confirmation_threshold=5,
        )

    async def recover_stale_local_staging(self) -> int:
        store = ArtifactStore(self.artifact_root, max_source_bytes=self.max_source_bytes)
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

    async def get_base(self, knowledge_base_id: UUID) -> KnowledgeBaseDetailView:
        async with self.session_factory() as session:
            item = await self._get_base_row(session, knowledge_base_id)
            base = await self._base_view_with_counts(session, item)
            documents = await self._list_document_rows(session, knowledge_base_id)
            return KnowledgeBaseDetailView(
                **base.model_dump(), documents=tuple(self._document_view(row) for row in documents)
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

    async def list_documents(self, knowledge_base_id: UUID) -> list[KnowledgeDocumentView]:
        async with self.session_factory() as session:
            await self._get_base_row(session, knowledge_base_id)
            return [
                self._document_view(row)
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
            document = await self._get_document_row(session, knowledge_base_id, document_id)
            versions = await self._list_version_rows(session, document_id)
            return KnowledgeDocumentDetailView(
                **self._document_view(document).model_dump(),
                versions=tuple(self._version_view(row) for row in versions),
            )

    async def list_versions(
        self, knowledge_base_id: UUID, document_id: UUID
    ) -> list[KnowledgeDocumentVersionView]:
        async with self.session_factory() as session:
            await self._get_document_row(session, knowledge_base_id, document_id)
            return [
                self._version_view(row)
                for row in await self._list_version_rows(session, document_id)
            ]

    async def accept_local_files(
        self, knowledge_base_id: UUID, request: LocalFileIngestionRequest
    ) -> tuple[KnowledgeIngestionView, ...]:
        async with self.session_factory() as session:
            base = await self._get_base_row(session, knowledge_base_id)
            if base.state != KnowledgeBaseState.ACTIVE:
                raise KnowledgeBaseNotWritable(knowledge_base_id)

        store = ArtifactStore(self.artifact_root, max_source_bytes=self.max_source_bytes)
        source_adapter = LocalFileSource(store)
        outcomes: list[KnowledgeIngestionView] = []
        for selection in request.files:
            job_key = uuid5(request.idempotency_key, f"local-file:{selection.ordinal}")
            existing = await self._find_ingestion_by_key(knowledge_base_id, job_key)
            if existing is not None:
                outcomes.append(existing)
                if existing.stage == IngestionStage.SOURCE_PREPARED:
                    await self._enqueue(existing.id)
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
            accepted = await self._commit_staged_local_file(
                knowledge_base_id, job_id, job_key, staged, store
            )
            outcomes.append(accepted)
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
        store = ArtifactStore(self.artifact_root, max_source_bytes=self.max_source_bytes)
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
        if isinstance(prepared, DirectFileSource):
            accepted = await self._commit_staged_source(
                knowledge_base_id,
                job_id,
                idempotency_key,
                prepared.staged,
                store,
                source_kind=SourceKind.DIRECT_FILE_URL,
                display_url=prepared.display_url,
                full_source_url_private=None,
            )
        else:
            accepted = await self._commit_web_page(
                knowledge_base_id,
                job_id,
                idempotency_key,
                prepared,
                store,
            )
        if accepted.stage == IngestionStage.SOURCE_PREPARED:
            await self._enqueue(accepted.id)
        return accepted

    async def confirm_ingestion(self, job_id: UUID) -> KnowledgeIngestionView:
        should_enqueue = False
        async with self.session_factory.begin() as session:
            item = await session.scalar(
                select(KnowledgeIngestionJob)
                .where(KnowledgeIngestionJob.id == job_id)
                .with_for_update()
            )
            if item is None:
                raise KnowledgeIngestionNotFound()
            if item.confirmed_at is not None:
                return self._ingestion_view(item)
            if item.stage != IngestionStage.AWAITING_CONFIRMATION:
                raise KnowledgeIngestionStateMismatch()
            item.confirmed_at = datetime.now(UTC)
            item.confirmation_required = False
            item.stage = IngestionStage.SOURCE_PREPARED
            item.progress = 20
            await session.flush()
            await session.refresh(item)
            view = self._ingestion_view(item)
            should_enqueue = True
        if should_enqueue:
            await self._enqueue(view.id)
        return view

    async def get_ingestion(self, job_id: UUID) -> KnowledgeIngestionView:
        async with self.session_factory() as session:
            item = await session.get(KnowledgeIngestionJob, job_id)
            if item is None:
                raise KnowledgeIngestionNotFound()
            return self._ingestion_view(item)

    async def retry_ingestion(self, job_id: UUID) -> KnowledgeIngestionView:
        resumable = {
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
            if item.stage not in {
                IngestionStage.RETRYABLE_FAILED,
                IngestionStage.ACTION_REQUIRED,
            }:
                raise KnowledgeIngestionStateMismatch()
            raw_resume = item.checkpoint_json.get("resumeStage")
            try:
                resume = IngestionStage(str(raw_resume))
            except ValueError:
                raise KnowledgeIngestionStateMismatch() from None
            if resume not in resumable:
                raise KnowledgeIngestionStateMismatch()
            item.stage = resume
            item.attempt += 1
            item.safe_error_category = None
            item.terminal_at = None
            item.confirmation_required = False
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
            return None if item is None else self._ingestion_view(item)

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
                version_id=None,
                source_kind=SourceKind.LOCAL_FILE,
                idempotency_key=job_key,
                display_name=display_name,
                stage=IngestionStage.TERMINAL_FAILED,
                progress=0,
                attempt=1,
                safe_error_category=category,
                confirmation_required=False,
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
                version_id=None,
                source_kind=SourceKind.WEB_PAGE,
                idempotency_key=job_key,
                display_name="URL source",
                stage=IngestionStage.TERMINAL_FAILED,
                progress=0,
                attempt=1,
                safe_error_category=category,
                confirmation_required=False,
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
            full_source_url_private=None,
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
        full_source_url_private: str | None,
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

            identity_document = await session.scalar(
                select(KnowledgeDocument)
                .where(
                    KnowledgeDocument.knowledge_base_id == knowledge_base_id,
                    KnowledgeDocument.source_identity_sha256 == staged.source_identity_sha256,
                    KnowledgeDocument.state != DocumentState.DELETED,
                )
                .with_for_update()
            )
            duplicate_document = identity_document
            duplicate_version = None
            if identity_document is not None:
                duplicate_version = await session.scalar(
                    select(KnowledgeDocumentVersion)
                    .where(
                        KnowledgeDocumentVersion.document_id == identity_document.id,
                        KnowledgeDocumentVersion.source_sha256 == staged.sha256,
                    )
                    .order_by(KnowledgeDocumentVersion.version_number.desc())
                )
            else:
                matched = (
                    await session.execute(
                        select(KnowledgeDocumentVersion, KnowledgeDocument)
                        .join(
                            KnowledgeDocument,
                            KnowledgeDocument.id == KnowledgeDocumentVersion.document_id,
                        )
                        .where(
                            KnowledgeDocument.knowledge_base_id == knowledge_base_id,
                            KnowledgeDocument.source_kind == source_kind,
                            KnowledgeDocument.state != DocumentState.DELETED,
                            KnowledgeDocumentVersion.source_sha256 == staged.sha256,
                            KnowledgeDocumentVersion.publish_state == VersionPublishState.PUBLISHED,
                        )
                        .order_by(KnowledgeDocumentVersion.version_number.desc())
                        .limit(1)
                    )
                ).first()
                if matched is not None:
                    duplicate_version, duplicate_document = matched
                    duplicate_document.display_name = staged.display_name
                    duplicate_document.source_identity_sha256 = staged.source_identity_sha256
                    duplicate_document.display_url = display_url

            if duplicate_document is not None and duplicate_version is not None:
                store.discard_staged(staged)
                now = datetime.now(UTC)
                job = KnowledgeIngestionJob(
                    id=job_id,
                    knowledge_base_id=knowledge_base_id,
                    document_id=duplicate_document.id,
                    version_id=duplicate_version.id,
                    source_kind=source_kind,
                    idempotency_key=job_key,
                    display_name=staged.display_name,
                    stage=IngestionStage.DUPLICATE,
                    progress=100,
                    attempt=1,
                    safe_error_category=KnowledgeErrorCategory.DUPLICATE_CONTENT,
                    confirmation_required=False,
                    terminal_at=now,
                    checkpoint_json={"sourceSha256": staged.sha256},
                    source_url_sha256=(
                        staged.source_identity_sha256
                        if source_kind != SourceKind.LOCAL_FILE
                        else None
                    ),
                )
                session.add(job)
                await session.flush()
                return self._ingestion_view(job)

            if identity_document is None:
                document = KnowledgeDocument(
                    id=uuid4(),
                    knowledge_base_id=knowledge_base_id,
                    source_kind=source_kind,
                    source_identity_sha256=staged.source_identity_sha256,
                    display_name=staged.display_name,
                    display_url=display_url,
                    current_version_id=None,
                    state=DocumentState.PROCESSING,
                )
                session.add(document)
                version_number = 1
            else:
                document = identity_document
                document.display_name = staged.display_name
                document.display_url = display_url
                highest = await session.scalar(
                    select(func.max(KnowledgeDocumentVersion.version_number)).where(
                        KnowledgeDocumentVersion.document_id == document.id
                    )
                )
                version_number = int(highest or 0) + 1

            version = KnowledgeDocumentVersion(
                id=uuid4(),
                document_id=document.id,
                version_number=version_number,
                source_sha256=staged.sha256,
                content_fingerprint_sha256=staged.sha256,
                source_mime_type=staged.source_mime_type,
                source_size_bytes=staged.size_bytes,
                segmented=False,
                segment_count=0,
                mineru_model=("MinerU-HTML" if staged.source_mime_type == "text/html" else "vlm"),
                mineru_output_version="api-v4",
                artifact_manifest_sha256="0" * 64,
                block_count=0,
                chunk_count=0,
                point_count=0,
                publish_state=VersionPublishState.PENDING,
                published_at=None,
            )
            session.add(version)
            await session.flush()
            ids = ArtifactIds(knowledge_base_id, document.id, version.id)
            source_record = store.commit_source(ids, staged)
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
                    segmenter = PdfSegmenter(max_source_bytes=self.max_source_bytes)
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
                    segment_metadata = self._segment_metadata(plan.page_count, segments)
                    records.append(
                        store.write_immutable(
                            ids,
                            PurePosixPath("derived/source-segments.json"),
                            BytesIO(segment_metadata),
                        )
                    )
                    segment_count = len(segments)
                    version.segmented = segment_count > 1
                    version.segment_count = segment_count
                    if segment_count > 5:
                        stage = IngestionStage.AWAITING_CONFIRMATION
                        progress = 15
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
                version.publish_state = VersionPublishState.FAILED
                document.state = DocumentState.FAILED

            manifest_record = store.write_manifest(ids, tuple(records))
            version.artifact_manifest_sha256 = manifest_record.sha256
            job = KnowledgeIngestionJob(
                id=job_id,
                knowledge_base_id=knowledge_base_id,
                document_id=document.id,
                version_id=version.id,
                source_kind=source_kind,
                idempotency_key=job_key,
                display_name=staged.display_name,
                stage=stage,
                progress=progress,
                attempt=1,
                checkpoint_json={
                    "artifactManifestSha256": manifest_record.sha256,
                    "segmentCount": segment_count,
                    "sourceSha256": staged.sha256,
                    "sourceSizeBytes": staged.size_bytes,
                },
                expected_counts_json={"segmentCount": segment_count},
                full_source_url_private=(full_source_url_private if terminal_at is None else None),
                source_url_sha256=(
                    staged.source_identity_sha256 if source_kind != SourceKind.LOCAL_FILE else None
                ),
                safe_error_category=error_category,
                confirmation_required=stage == IngestionStage.AWAITING_CONFIRMATION,
                terminal_at=terminal_at,
            )
            session.add(job)
            await session.flush()
            return self._ingestion_view(job)

    async def _commit_web_page(
        self,
        knowledge_base_id: UUID,
        job_id: UUID,
        job_key: UUID,
        prepared: PublicWebPageSource,
        store: ArtifactStore,
    ) -> KnowledgeIngestionView:
        display_name = self._web_display_name(prepared.display_url)
        async with self.session_factory.begin() as session:
            base = await session.scalar(
                select(KnowledgeBase).where(KnowledgeBase.id == knowledge_base_id).with_for_update()
            )
            if base is None:
                raise KnowledgeBaseNotFound()
            if base.state != KnowledgeBaseState.ACTIVE:
                raise KnowledgeBaseNotWritable(knowledge_base_id)
            document = await session.scalar(
                select(KnowledgeDocument)
                .where(
                    KnowledgeDocument.knowledge_base_id == knowledge_base_id,
                    KnowledgeDocument.source_kind == SourceKind.WEB_PAGE,
                    KnowledgeDocument.source_identity_sha256 == prepared.identity_sha256,
                    KnowledgeDocument.state != DocumentState.DELETED,
                )
                .with_for_update()
            )
            if document is None:
                document = KnowledgeDocument(
                    id=uuid4(),
                    knowledge_base_id=knowledge_base_id,
                    source_kind=SourceKind.WEB_PAGE,
                    source_identity_sha256=prepared.identity_sha256,
                    display_name=display_name,
                    display_url=prepared.display_url,
                    current_version_id=None,
                    state=DocumentState.PROCESSING,
                )
                session.add(document)
                version_number = 1
            else:
                document.display_name = display_name
                document.display_url = prepared.display_url
                highest = await session.scalar(
                    select(func.max(KnowledgeDocumentVersion.version_number)).where(
                        KnowledgeDocumentVersion.document_id == document.id
                    )
                )
                version_number = int(highest or 0) + 1
            version = KnowledgeDocumentVersion(
                id=uuid4(),
                document_id=document.id,
                version_number=version_number,
                source_sha256=prepared.identity_sha256,
                content_fingerprint_sha256=prepared.identity_sha256,
                source_mime_type="text/html",
                source_size_bytes=0,
                segmented=False,
                segment_count=0,
                mineru_model="MinerU-HTML",
                mineru_output_version="api-v4",
                artifact_manifest_sha256="0" * 64,
                block_count=0,
                chunk_count=0,
                point_count=0,
                publish_state=VersionPublishState.PENDING,
                published_at=None,
            )
            session.add(version)
            await session.flush()
            ids = ArtifactIds(knowledge_base_id, document.id, version.id)
            metadata = (
                json.dumps(
                    {
                        "displayName": display_name,
                        "displayUrl": prepared.display_url,
                        "externalFetchBoundary": "mineru",
                        "mediaType": "text/html",
                    },
                    ensure_ascii=False,
                    separators=(",", ":"),
                    sort_keys=True,
                )
                + "\n"
            ).encode()
            metadata_record = store.write_immutable(
                ids, PurePosixPath("source/source.json"), BytesIO(metadata)
            )
            manifest_record = store.write_manifest(ids, (metadata_record,))
            version.artifact_manifest_sha256 = manifest_record.sha256
            job = KnowledgeIngestionJob(
                id=job_id,
                knowledge_base_id=knowledge_base_id,
                document_id=document.id,
                version_id=version.id,
                source_kind=SourceKind.WEB_PAGE,
                idempotency_key=job_key,
                display_name=display_name,
                stage=IngestionStage.SOURCE_PREPARED,
                progress=20,
                attempt=1,
                checkpoint_json={"artifactManifestSha256": manifest_record.sha256},
                full_source_url_private=prepared.canonical_url.get_secret_value(),
                source_url_sha256=prepared.identity_sha256,
                expected_counts_json={"segmentCount": 0},
                confirmation_required=False,
            )
            session.add(job)
            await session.flush()
            return self._ingestion_view(job)

    @staticmethod
    def _web_display_name(display_url: str) -> str:
        from urllib.parse import urlsplit

        parsed = urlsplit(display_url)
        name = Path(parsed.path).name or parsed.hostname or "Web page"
        return name[:255]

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
                KnowledgeDocument.state != DocumentState.DELETED,
            )
        )
        if item is None:
            raise KnowledgeDocumentNotFound()
        return item

    async def _list_document_rows(
        self, session: AsyncSession, base_id: UUID
    ) -> list[KnowledgeDocument]:
        return list(
            (
                await session.scalars(
                    select(KnowledgeDocument)
                    .where(
                        KnowledgeDocument.knowledge_base_id == base_id,
                        KnowledgeDocument.state != DocumentState.DELETED,
                    )
                    .order_by(KnowledgeDocument.created_at, KnowledgeDocument.id)
                )
            ).all()
        )

    async def _list_version_rows(
        self, session: AsyncSession, document_id: UUID
    ) -> list[KnowledgeDocumentVersion]:
        return list(
            (
                await session.scalars(
                    select(KnowledgeDocumentVersion)
                    .where(KnowledgeDocumentVersion.document_id == document_id)
                    .order_by(KnowledgeDocumentVersion.version_number.desc())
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
                    KnowledgeDocument.state != DocumentState.DELETED,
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
            sort_order=item.sort_order,
            state=item.state,
            document_count=document_count,
            processing_count=processing_count,
            failed_count=failed_count,
            created_at=item.created_at,
            updated_at=item.updated_at,
        )

    @staticmethod
    def _document_view(item: KnowledgeDocument) -> KnowledgeDocumentView:
        return KnowledgeDocumentView(
            id=item.id,
            knowledge_base_id=item.knowledge_base_id,
            source_kind=item.source_kind,
            display_name=item.display_name,
            display_url=item.display_url,
            current_version_id=item.current_version_id,
            state=item.state,
            created_at=item.created_at,
            updated_at=item.updated_at,
        )

    @staticmethod
    def _version_view(item: KnowledgeDocumentVersion) -> KnowledgeDocumentVersionView:
        return KnowledgeDocumentVersionView(
            id=item.id,
            version_number=item.version_number,
            source_mime_type=item.source_mime_type,
            source_size_bytes=item.source_size_bytes,
            segmented=item.segmented,
            segment_count=item.segment_count,
            block_count=item.block_count,
            chunk_count=item.chunk_count,
            point_count=item.point_count,
            publish_state=item.publish_state,
            created_at=item.created_at,
            published_at=item.published_at,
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
            confirmation_required=item.confirmation_required,
            error_category=item.safe_error_category,
            created_at=item.created_at,
            updated_at=item.updated_at,
        )
