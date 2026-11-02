"""Transactional owner for the global knowledge catalog and source acceptance."""

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from io import BytesIO
from pathlib import Path, PurePosixPath
from typing import Any, Protocol
from uuid import UUID, uuid4, uuid5

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from starlette.concurrency import run_in_threadpool

from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactStore, StagedSource
from src.modules.knowledge.assets import (
    KnowledgeAssetNotFound,
    ResolvedKnowledgeAsset,
    resolve_asset,
)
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
    KnowledgeChunkContentInvalid,
    KnowledgeDocumentNotFound,
    KnowledgeIngestionConfigurationRequired,
    KnowledgeIngestionNotFound,
    KnowledgeIngestionStateMismatch,
    KnowledgeOperationNotFound,
    KnowledgeRevisionConflict,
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
from src.modules.knowledge.management import admit_chunk_mutation, command_hash, editable_fields
from src.modules.knowledge.models import (
    KnowledgeBase,
    KnowledgeChunkVersion,
    KnowledgeDocument,
    KnowledgeDocumentVersion,
    KnowledgeIngestionJob,
    KnowledgeMutation,
)
from src.modules.knowledge.previews import prepare_preview
from src.modules.knowledge.provider_policy import MINERU_POLICY
from src.modules.knowledge.schemas import (
    DeletionView,
    KnowledgeBaseCreate,
    KnowledgeBaseDetailView,
    KnowledgeBaseOrderCommand,
    KnowledgeBaseOrderView,
    KnowledgeBasePatch,
    KnowledgeBaseView,
    KnowledgeChunkMutationCommand,
    KnowledgeChunkPage,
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
    KnowledgeImageIntakeRequest,
    KnowledgeImageIntakeView,
    KnowledgeIngestionPolicyView,
    KnowledgeIngestionView,
    KnowledgeOperationView,
    KnowledgePreviewView,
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
        document = await self._get_document_row(session, base_id, document_id)
        if document.state in {
            DocumentState.DELETING,
            DocumentState.DELETE_FAILED,
            DocumentState.DELETED,
        }:
            raise KnowledgeRevisionConflict()
        if command.get("scope") == "image_intake" and document.current_version_id is None:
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
        async with self.session_factory.begin() as session:
            operation, replay = await self._metadata_receipt(
                session,
                base_id,
                document_id,
                idempotency_key,
                {"scope": "document_patch", **command.model_dump(mode="json")},
            )
            if replay:
                return KnowledgeDocumentDetailView.model_validate(
                    (operation.result_json or {})["document"]
                )
            document = await session.get(
                KnowledgeDocument, document_id, with_for_update=True, populate_existing=True
            )
            if (
                document is None
                or document.state
                in {DocumentState.DELETING, DocumentState.DELETE_FAILED, DocumentState.DELETED}
                or document.revision != command.expected_revision
            ):
                raise KnowledgeRevisionConflict()
            if command.enabled is True and document.current_version_id is None:
                raise KnowledgeRevisionConflict()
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
            view = KnowledgeDocumentDetailView(
                **(await self._document_view(session, document)).model_dump(),
                versions=tuple(
                    self._version_view(row)
                    for row in await self._list_version_rows(session, document_id)
                ),
            )
            operation.state = "applied"
            operation.result_json = {
                "document": view.model_dump(mode="json"),
                "items": [
                    {"target_id": str(document_id), "state": "applied" if changed else "skipped"}
                ],
            }
            return view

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
                logs=tuple((job.checkpoint_json.get("processingLogs") or []) if job else []),
            )

    async def submit_document_batch(
        self, base_id: UUID, command: KnowledgeDocumentBatchCommand, key: UUID
    ) -> KnowledgeOperationView:
        if self.worker is None:
            raise KnowledgeIngestionConfigurationRequired()
        async with self.session_factory.begin() as session:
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
            operation, _ = await self._metadata_receipt(
                session,
                base_id,
                anchor,
                key,
                {"scope": "document_batch", **command.model_dump(mode="json")},
            )
            view = self._operation_view(operation)
        if view.state in {"queued", "running"}:
            await self._enqueue(view.operation_id)
        return view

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
                            if command.action == "delete":
                                deletion = (
                                    await self._deletion_coordinator().request_document_delete(
                                        base_id,
                                        target.document_id,
                                        expected_revision=target.expected_revision,
                                    )
                                )
                                if deletion.state != "deleted":
                                    state, reason = "failed", "delete_incomplete"
                            else:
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

    def artifact_store(self) -> ArtifactStore:
        return ArtifactStore(self.artifact_root, max_source_bytes=self.max_source_bytes)

    async def get_download(
        self, base_id: UUID, document_id: UUID, version_id: UUID
    ) -> KnowledgeDownloadView:
        from src.modules.knowledge.artifacts.manifest import (
            _read_manifest,
            read_publication_manifest,
        )
        from src.modules.knowledge.management import asset_uuid

        async with self.session_factory() as session:
            document = await self._get_document_row(session, base_id, document_id)
            version = await session.get(KnowledgeDocumentVersion, version_id)
            if version is None or version.document_id != document_id:
                raise KnowledgeAssetNotFound()
            store = self.artifact_store()
            ids = ArtifactIds(base_id, document_id, version_id)
            records = (
                await run_in_threadpool(
                    read_publication_manifest, store, ids, version.artifact_manifest_sha256
                )
                if version.publish_state
                in {VersionPublishState.PUBLISHED, VersionPublishState.SUPERSEDED}
                else await run_in_threadpool(
                    _read_manifest, store, ids, "artifacts.json", version.artifact_manifest_sha256
                )
            )
            source = next(
                (
                    record
                    for record in records
                    if str(record.relative_path).startswith("source/original.")
                ),
                None,
            )
            if source is None or source.sha256 != version.source_sha256:
                raise KnowledgeAssetNotFound()
            asset_id = asset_uuid(document_id, str(source.relative_path))
            await resolve_asset(
                session,
                store=store,
                base_id=base_id,
                document_id=document_id,
                version_id=version_id,
                asset_id=asset_id,
            )
            return KnowledgeDownloadView(
                asset_id=asset_id,
                version_id=version_id,
                filename=document.display_name,
                media_type=source.media_type,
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
            store = self.artifact_store()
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
            await self._get_document_row(session, base_id, document_id)
            version = await session.get(KnowledgeDocumentVersion, version_id)
            if version is None or version.document_id != document_id:
                raise KnowledgeAssetNotFound()
            if version.publish_state not in {
                VersionPublishState.PUBLISHED,
                VersionPublishState.SUPERSEDED,
            }:
                return KnowledgePreviewView(
                    status="unavailable", kind="none", reason="complete_preview_unavailable"
                )
            return await run_in_threadpool(
                prepare_preview,
                self.artifact_store(),
                ArtifactIds(base_id, document_id, version_id),
                version.artifact_manifest_sha256,
            )

    async def get_asset(
        self, base_id: UUID, document_id: UUID, version_id: UUID, asset_id: UUID
    ) -> ResolvedKnowledgeAsset:
        async with self.session_factory() as session:
            return await resolve_asset(
                session,
                store=self.artifact_store(),
                base_id=base_id,
                document_id=document_id,
                version_id=version_id,
                asset_id=asset_id,
            )

    async def list_chunks(
        self, base_id: UUID, document_id: UUID, query: KnowledgeChunkQuery
    ) -> KnowledgeChunkPage:
        from sqlalchemy import Text

        async with self.session_factory() as session:
            document = await self._get_document_row(session, base_id, document_id)
            await self._get_base_row(session, base_id)
            if document.current_version_id is None:
                raise KnowledgeIngestionStateMismatch()
            version = document.current_version_id
            conditions = [
                KnowledgeChunkVersion.document_id == document_id,
                KnowledgeChunkVersion.version_id == version,
                KnowledgeChunkVersion.deleted.is_(False),
            ]
            total = int(
                await session.scalar(
                    select(func.count()).select_from(KnowledgeChunkVersion).where(*conditions)
                )
                or 0
            )
            if query.search:
                conditions.append(
                    KnowledgeChunkVersion.content_json.cast(Text).icontains(
                        query.search, autoescape=True
                    )
                )
            kind_conditions = (
                [KnowledgeChunkVersion.point_kind.in_(query.point_kinds)]
                if query.point_kinds
                else []
            )
            status_conditions = (
                [KnowledgeChunkVersion.enabled.in_(query.enabled)] if query.enabled else []
            )
            kinds = (
                await session.execute(
                    select(KnowledgeChunkVersion.point_kind, func.count())
                    .where(*conditions, *status_conditions)
                    .group_by(KnowledgeChunkVersion.point_kind)
                )
            ).all()
            states = (
                await session.execute(
                    select(KnowledgeChunkVersion.enabled, func.count())
                    .where(*conditions, *kind_conditions)
                    .group_by(KnowledgeChunkVersion.enabled)
                )
            ).all()
            conditions.extend(kind_conditions)
            conditions.extend(status_conditions)
            filtered = int(
                await session.scalar(
                    select(func.count()).select_from(KnowledgeChunkVersion).where(*conditions)
                )
                or 0
            )
            rows = (
                await session.scalars(
                    select(KnowledgeChunkVersion)
                    .where(*conditions)
                    .order_by(KnowledgeChunkVersion.ordinal, KnowledgeChunkVersion.chunk_id)
                    .offset((query.page - 1) * query.page_size)
                    .limit(query.page_size)
                )
            ).all()
            items = []
            from src.modules.knowledge.management import CONTENT

            for row in rows:
                content = CONTENT.validate_python(row.content_json)
                inline = len(content.model_dump_json().encode()) <= 4096
                items.append(
                    KnowledgeChunkView.model_validate(
                        {
                            "chunk_id": row.chunk_id,
                            "version_id": version,
                            "revision": row.revision,
                            "point_kind": row.point_kind,
                            "enabled": row.enabled,
                            "content": content if inline else None,
                            "content_asset_id": None if inline else row.content_asset_id,
                            "source_links": row.source_links_json,
                            "editable_fields": editable_fields(content),
                            "origin": row.origin,
                        }
                    )
                )
            return KnowledgeChunkPage(
                knowledge_base_id=base_id,
                document_id=document_id,
                version_id=version,
                items=tuple(items),
                total=total,
                filtered_total=filtered,
                page=query.page,
                page_size=query.page_size,
                facets={
                    "type": tuple(KnowledgeFacet(value=kind, count=count) for kind, count in kinds),
                    "status": tuple(
                        KnowledgeFacet(value="enabled" if enabled else "disabled", count=count)
                        for enabled, count in states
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
        if (
            self.integrations is None
            or self.worker is None
            or getattr(self.worker, "revision_publisher", None) is None
        ):
            raise KnowledgeIngestionConfigurationRequired()
        async with self.session_factory.begin() as session:
            operation = await admit_chunk_mutation(
                session,
                base_id=base_id,
                document_id=document_id,
                command=command,
                idempotency_key=idempotency_key,
            )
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
                documents=tuple([await self._document_view(session, row) for row in documents]),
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
                await self._document_view(session, row)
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
                **(await self._document_view(session, document)).model_dump(),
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
            item.stage = IngestionStage.CANCELED
            item.safe_error_category = None
            item.finished_at = now
            item.terminal_at = now
            item.full_source_url_private = None
            await session.flush()
            await session.refresh(item)
            return self._ingestion_view(item)

    async def retry_ingestion(self, job_id: UUID, idempotency_key: UUID) -> KnowledgeIngestionView:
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
            if item.checkpoint_json.get("retryKey") == str(idempotency_key):
                return self._ingestion_view(item)
            if item.stage not in {
                IngestionStage.RETRYABLE_FAILED,
                IngestionStage.ACTION_REQUIRED,
                IngestionStage.CANCELED,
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

    async def _document_view(
        self, session: AsyncSession, item: KnowledgeDocument
    ) -> KnowledgeDocumentView:
        version = (
            await session.get(KnowledgeDocumentVersion, item.current_version_id)
            if item.current_version_id
            else await session.scalar(
                select(KnowledgeDocumentVersion)
                .where(KnowledgeDocumentVersion.document_id == item.id)
                .order_by(KnowledgeDocumentVersion.version_number.desc())
                .limit(1)
            )
        )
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
            id=item.id,
            knowledge_base_id=item.knowledge_base_id,
            source_kind=item.source_kind,
            display_name=item.display_name,
            display_url=item.display_url,
            current_version_id=item.current_version_id,
            state=item.state,
            enabled=item.enabled,
            revision=item.revision,
            chunk_count=version.chunk_count if item.current_version_id and version else None,
            source_mime_type=version.source_mime_type if version else None,
            source_size_bytes=version.source_size_bytes if version else None,
            latest_ingestion=self._ingestion_view(job) if job else None,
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
            error_category=item.safe_error_category,
            created_at=item.created_at,
            updated_at=item.updated_at,
        )
