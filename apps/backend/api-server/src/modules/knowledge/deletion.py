from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from pathlib import PurePosixPath
from typing import Protocol
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactStore, ArtifactStoreError
from src.modules.knowledge.enums import (
    DeletionState,
    DeletionTargetKind,
    DocumentState,
    IngestionStage,
    KnowledgeBaseState,
    KnowledgeErrorCategory,
)
from src.modules.knowledge.exceptions import (
    KnowledgeBaseNotFound,
    KnowledgeDocumentNotFound,
    KnowledgeRevisionConflict,
)
from src.modules.knowledge.models import (
    KnowledgeBase,
    KnowledgeDeletionJob,
    KnowledgeDocument,
    KnowledgeDocumentVersion,
    KnowledgeIngestionJob,
    KnowledgeMutation,
)
from src.modules.knowledge.schemas import DeletionJournalSnapshot, DeletionView


class DeletionVectorStore(Protocol):
    async def delete_document(self, knowledge_base_id: UUID, document_id: UUID) -> None: ...

    async def delete_base(self, knowledge_base_id: UUID) -> None: ...


class KnowledgeDeletionCoordinator:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        store: ArtifactStore,
        vector_store: DeletionVectorStore,
    ) -> None:
        self.session_factory = session_factory
        self.store = store
        self.vector_store = vector_store

    async def request_document_delete(
        self, knowledge_base_id: UUID, document_id: UUID, *, expected_revision: int | None = None
    ) -> DeletionView:
        async with self.session_factory() as session:
            replay = await session.scalar(
                select(KnowledgeDeletionJob)
                .where(
                    KnowledgeDeletionJob.knowledge_base_id == knowledge_base_id,
                    KnowledgeDeletionJob.document_id == document_id,
                    KnowledgeDeletionJob.target_kind == DeletionTargetKind.DOCUMENT,
                )
                .order_by(KnowledgeDeletionJob.created_at.desc())
                .limit(1)
            )
        if replay is not None:
            return await self.resume(replay.id)
        async with self.session_factory.begin() as session:
            await session.scalar(
                select(func.pg_advisory_xact_lock(_deletion_lock_key(knowledge_base_id)))
            )
            await session.scalar(
                select(
                    func.pg_advisory_xact_lock(_deletion_lock_key(knowledge_base_id, document_id))
                )
            )
            base = await session.scalar(
                select(KnowledgeBase).where(KnowledgeBase.id == knowledge_base_id).with_for_update()
            )
            if base is None or base.state == KnowledgeBaseState.DELETED:
                raise KnowledgeBaseNotFound()
            document = await session.scalar(
                select(KnowledgeDocument)
                .where(
                    KnowledgeDocument.id == document_id,
                    KnowledgeDocument.knowledge_base_id == knowledge_base_id,
                )
                .with_for_update()
            )
            if document is None or document.state == DocumentState.DELETED:
                raise KnowledgeDocumentNotFound()
            if expected_revision is not None and document.revision != expected_revision:
                raise KnowledgeRevisionConflict()
            existing = await session.scalar(
                select(KnowledgeDeletionJob).where(
                    KnowledgeDeletionJob.knowledge_base_id == knowledge_base_id,
                    KnowledgeDeletionJob.document_id == document_id,
                    KnowledgeDeletionJob.target_kind == DeletionTargetKind.DOCUMENT,
                    KnowledgeDeletionJob.state != DeletionState.DELETED,
                )
            )
            if existing is not None:
                job_id = existing.id
            else:
                version_ids = tuple(
                    (
                        await session.scalars(
                            select(KnowledgeDocumentVersion.id)
                            .where(KnowledgeDocumentVersion.document_id == document_id)
                            .order_by(KnowledgeDocumentVersion.id)
                        )
                    ).all()
                )
                version_ids += tuple(
                    (
                        await session.scalars(
                            select(KnowledgeMutation.id).where(
                                KnowledgeMutation.document_id == document_id,
                                KnowledgeMutation.command_json["scope"].as_string()
                                == "image_intake",
                            )
                        )
                    ).all()
                )
                snapshot = self._snapshot(knowledge_base_id, document_id, version_ids)
                cancelled_ids = await self._cancel_ingestions(
                    session, knowledge_base_id, document_id
                )
                job_id = uuid4()
                job = KnowledgeDeletionJob(
                    id=job_id,
                    knowledge_base_id=knowledge_base_id,
                    document_id=document_id,
                    target_kind=DeletionTargetKind.DOCUMENT,
                    state=DeletionState.DELETING,
                    attempt=1,
                    target_version_ids_json=[str(value) for value in snapshot.target_version_ids],
                    artifact_roots_json=list(snapshot.artifact_roots)
                    + [f"staging/{value}" for value in cancelled_ids],
                    checkpoint_json={
                        "schemaVersion": 1,
                        "ingestionJobIds": [str(value) for value in cancelled_ids],
                    },
                    writes_blocked=True,
                    qdrant_deleted=False,
                    artifacts_deleted=False,
                    metadata_finalized=False,
                )
                session.add(job)
                document.current_version_id = None
                document.state = DocumentState.DELETING
        return await self.resume(job_id)

    async def request_knowledge_base_delete(self, knowledge_base_id: UUID) -> DeletionView:
        async with self.session_factory() as session:
            replay = await session.scalar(
                select(KnowledgeDeletionJob)
                .where(
                    KnowledgeDeletionJob.knowledge_base_id == knowledge_base_id,
                    KnowledgeDeletionJob.target_kind == DeletionTargetKind.KNOWLEDGE_BASE,
                )
                .order_by(KnowledgeDeletionJob.created_at.desc())
                .limit(1)
            )
        if replay is not None:
            return await self.resume(replay.id)
        async with self.session_factory.begin() as session:
            await session.scalar(
                select(func.pg_advisory_xact_lock(_deletion_lock_key(knowledge_base_id)))
            )
            base = await session.scalar(
                select(KnowledgeBase).where(KnowledgeBase.id == knowledge_base_id).with_for_update()
            )
            if base is None or base.state == KnowledgeBaseState.DELETED:
                raise KnowledgeBaseNotFound()
            existing = await session.scalar(
                select(KnowledgeDeletionJob).where(
                    KnowledgeDeletionJob.knowledge_base_id == knowledge_base_id,
                    KnowledgeDeletionJob.target_kind == DeletionTargetKind.KNOWLEDGE_BASE,
                    KnowledgeDeletionJob.state != DeletionState.DELETED,
                )
            )
            if existing is not None:
                job_id = existing.id
            else:
                documents = tuple(
                    (
                        await session.scalars(
                            select(KnowledgeDocument)
                            .where(KnowledgeDocument.knowledge_base_id == knowledge_base_id)
                            .with_for_update()
                        )
                    ).all()
                )
                document_ids = tuple(item.id for item in documents)
                versions = (
                    tuple(
                        (
                            await session.execute(
                                select(
                                    KnowledgeDocumentVersion.id,
                                    KnowledgeDocumentVersion.document_id,
                                )
                                .where(KnowledgeDocumentVersion.document_id.in_(document_ids))
                                .order_by(
                                    KnowledgeDocumentVersion.document_id,
                                    KnowledgeDocumentVersion.id,
                                )
                            )
                        ).all()
                    )
                    if document_ids
                    else ()
                )
                intake_rows = (
                    await session.execute(
                        select(KnowledgeMutation.id, KnowledgeMutation.document_id).where(
                            KnowledgeMutation.knowledge_base_id == knowledge_base_id,
                            KnowledgeMutation.command_json["scope"].as_string() == "image_intake",
                        )
                    )
                ).all()
                versions = (*versions, *intake_rows)
                job_id = uuid4()
                cancelled_ids: list[UUID] = []
                for document in documents:
                    cancelled_ids.extend(
                        await self._cancel_ingestions(session, knowledge_base_id, document.id)
                    )
                session.add(
                    KnowledgeDeletionJob(
                        id=job_id,
                        knowledge_base_id=knowledge_base_id,
                        document_id=None,
                        target_kind=DeletionTargetKind.KNOWLEDGE_BASE,
                        state=DeletionState.DELETING,
                        attempt=1,
                        target_version_ids_json=[str(row.id) for row in versions],
                        artifact_roots_json=[
                            f"artifacts/{knowledge_base_id}/{row.document_id}/{row.id}"
                            for row in versions
                        ]
                        + [f"staging/{value}" for value in cancelled_ids],
                        checkpoint_json={
                            "schemaVersion": 1,
                            "ingestionJobIds": [str(value) for value in cancelled_ids],
                        },
                        writes_blocked=True,
                        qdrant_deleted=False,
                        artifacts_deleted=False,
                        metadata_finalized=False,
                    )
                )
                base.state = KnowledgeBaseState.DELETING
                for document in documents:
                    document.current_version_id = None
                    document.state = DocumentState.DELETING
        return await self.resume(job_id)

    async def resume(self, job_id: UUID) -> DeletionView:
        initial = await self._load(job_id)
        lock_key = _deletion_lock_key(initial.knowledge_base_id, job_id)
        async with self.session_factory() as lock_session:
            await lock_session.scalar(select(func.pg_advisory_lock(lock_key)))
            try:
                return await self._resume_unlocked(job_id)
            finally:
                await lock_session.scalar(select(func.pg_advisory_unlock(lock_key)))

    async def _resume_unlocked(self, job_id: UUID) -> DeletionView:
        job = await self._load(job_id)
        if job.state == DeletionState.DELETED:
            return self._view(job)
        if job.state == DeletionState.DELETE_FAILED:
            job = await self._prepare_retry(job_id)
        try:
            await self._await_ingestion_quiescence(job)
            if not job.qdrant_deleted:
                if job.target_kind == DeletionTargetKind.DOCUMENT and job.document_id is not None:
                    await self.vector_store.delete_document(job.knowledge_base_id, job.document_id)
                else:
                    await self.vector_store.delete_base(job.knowledge_base_id)
                job = await self._mark(job_id, qdrant_deleted=True)
            if not job.artifacts_deleted:
                version_roots, staging_roots = self._validated_artifact_roots(job)
                for ids in version_roots:
                    self.store.delete_version_tree(ids)
                for ingestion_id in staging_roots:
                    self.store.discard_job_staging(ingestion_id)
                job = await self._mark(job_id, artifacts_deleted=True)
            return await self._finalize(job_id)
        except Exception:  # noqa: BLE001 -- external errors are reduced to one safe category.
            return await self._fail(job_id)

    async def resume_pending(self) -> int:
        async with self.session_factory() as session:
            ids = tuple(
                (
                    await session.scalars(
                        select(KnowledgeDeletionJob.id)
                        .where(KnowledgeDeletionJob.state != DeletionState.DELETED)
                        .order_by(KnowledgeDeletionJob.created_at, KnowledgeDeletionJob.id)
                    )
                ).all()
            )
        for job_id in ids:
            await self.resume(job_id)
        return len(ids)

    async def _load(self, job_id: UUID) -> KnowledgeDeletionJob:
        async with self.session_factory() as session:
            job = await session.get(KnowledgeDeletionJob, job_id)
            if job is None:
                raise KnowledgeDocumentNotFound()
            return job

    async def _mark(self, job_id: UUID, **values: bool) -> KnowledgeDeletionJob:
        async with self.session_factory.begin() as session:
            job = await session.get(KnowledgeDeletionJob, job_id, with_for_update=True)
            if job is None:
                raise KnowledgeDocumentNotFound()
            for name, value in values.items():
                setattr(job, name, value)
            job.state = DeletionState.DELETING
            job.safe_error_category = None
            await session.flush()
            await session.refresh(job)
            return job

    async def _finalize(self, job_id: UUID) -> DeletionView:
        async with self.session_factory.begin() as session:
            job = await session.get(KnowledgeDeletionJob, job_id, with_for_update=True)
            if job is None or not job.qdrant_deleted or not job.artifacts_deleted:
                raise ArtifactStoreError("deletion journal is incomplete")
            now = await session.scalar(select(func.now()))
            if now is None:
                now = datetime.now(UTC)
            if job.target_kind == DeletionTargetKind.DOCUMENT and job.document_id is not None:
                document = await session.get(
                    KnowledgeDocument, job.document_id, with_for_update=True
                )
                if document is None:
                    raise KnowledgeDocumentNotFound()
                document.current_version_id = None
                document.state = DocumentState.DELETED
            else:
                base = await session.get(KnowledgeBase, job.knowledge_base_id, with_for_update=True)
                if base is None:
                    raise KnowledgeBaseNotFound()
                documents = (
                    await session.scalars(
                        select(KnowledgeDocument)
                        .where(KnowledgeDocument.knowledge_base_id == job.knowledge_base_id)
                        .with_for_update()
                    )
                ).all()
                for document in documents:
                    document.current_version_id = None
                    document.state = DocumentState.DELETED
                base.state = KnowledgeBaseState.DELETED
            job.metadata_finalized = True
            job.state = DeletionState.DELETED
            job.safe_error_category = None
            job.terminal_at = now
            await session.flush()
            await session.refresh(job)
            return self._view(job)

    async def _fail(self, job_id: UUID) -> DeletionView:
        async with self.session_factory.begin() as session:
            job = await session.get(KnowledgeDeletionJob, job_id, with_for_update=True)
            if job is None:
                raise KnowledgeDocumentNotFound()
            job.state = DeletionState.DELETE_FAILED
            job.safe_error_category = KnowledgeErrorCategory.DELETE_INCOMPLETE
            if job.document_id is not None:
                document = await session.get(
                    KnowledgeDocument, job.document_id, with_for_update=True
                )
                if document is not None:
                    document.state = DocumentState.DELETE_FAILED
            else:
                base = await session.get(KnowledgeBase, job.knowledge_base_id, with_for_update=True)
                if base is not None:
                    base.state = KnowledgeBaseState.DELETE_FAILED
            await session.flush()
            await session.refresh(job)
            return self._view(job)

    async def _prepare_retry(self, job_id: UUID) -> KnowledgeDeletionJob:
        async with self.session_factory.begin() as session:
            job = await session.get(KnowledgeDeletionJob, job_id, with_for_update=True)
            if job is None:
                raise KnowledgeDocumentNotFound()
            job.state = DeletionState.DELETING
            job.attempt += 1
            job.safe_error_category = None
            if job.document_id is not None:
                document = await session.get(
                    KnowledgeDocument, job.document_id, with_for_update=True
                )
                if document is not None:
                    document.state = DocumentState.DELETING
            else:
                base = await session.get(KnowledgeBase, job.knowledge_base_id, with_for_update=True)
                if base is not None:
                    base.state = KnowledgeBaseState.DELETING
            await session.flush()
            await session.refresh(job)
            return job

    @staticmethod
    async def _cancel_ingestions(
        session: AsyncSession, knowledge_base_id: UUID, document_id: UUID
    ) -> tuple[UUID, ...]:
        rows = (
            await session.scalars(
                select(KnowledgeIngestionJob)
                .where(
                    KnowledgeIngestionJob.knowledge_base_id == knowledge_base_id,
                    KnowledgeIngestionJob.document_id == document_id,
                    KnowledgeIngestionJob.stage.not_in(
                        {
                            IngestionStage.PUBLISHED,
                            IngestionStage.DUPLICATE,
                            IngestionStage.TERMINAL_FAILED,
                        }
                    ),
                )
                .with_for_update()
            )
        ).all()
        now = datetime.now(UTC)
        for item in rows:
            item.stage = IngestionStage.TERMINAL_FAILED
            item.safe_error_category = KnowledgeErrorCategory.DELETE_INCOMPLETE
            item.full_source_url_private = None
            item.terminal_at = now
        return tuple(item.id for item in rows)

    async def _await_ingestion_quiescence(self, job: KnowledgeDeletionJob) -> None:
        raw_ids = job.checkpoint_json.get("ingestionJobIds", [])
        if not isinstance(raw_ids, list):
            raise ArtifactStoreError("deletion checkpoint is invalid")
        try:
            job_ids = tuple(UUID(value) for value in raw_ids if isinstance(value, str))
        except ValueError:
            raise ArtifactStoreError("deletion checkpoint is invalid") from None
        if len(job_ids) != len(raw_ids):
            raise ArtifactStoreError("deletion checkpoint is invalid")
        # Admission is sealed by the document/base row before waiting for owners.
        async with self.session_factory() as session:
            mutations = select(KnowledgeMutation.id).where(
                KnowledgeMutation.knowledge_base_id == job.knowledge_base_id,
                KnowledgeMutation.command_json["scope"].as_string().is_(None),
            )
            if job.document_id is not None:
                mutations = mutations.where(KnowledgeMutation.document_id == job.document_id)
            mutation_ids = tuple((await session.scalars(mutations)).all())
        for ingestion_id in (*job_ids, *mutation_ids):
            lock_key = int.from_bytes(ingestion_id.bytes[:8], byteorder="big", signed=True)
            while True:
                async with self.session_factory() as session:
                    acquired = await session.scalar(select(func.pg_try_advisory_lock(lock_key)))
                    if acquired:
                        # Unlock on the same physical connection. Never reserve a
                        # pooled connection while waiting: the owner needs a spare
                        # connection to persist its terminal state and release its claim.
                        await session.scalar(select(func.pg_advisory_unlock(lock_key)))
                        break
                await asyncio.sleep(0.05)

    @staticmethod
    def _snapshot(
        knowledge_base_id: UUID, document_id: UUID, version_ids: tuple[UUID, ...]
    ) -> DeletionJournalSnapshot:
        return DeletionJournalSnapshot(
            target_version_ids=version_ids,
            artifact_roots=tuple(
                f"artifacts/{knowledge_base_id}/{document_id}/{version_id}"
                for version_id in version_ids
            ),
        )

    @staticmethod
    def _ids_from_root(job: KnowledgeDeletionJob, value: str) -> ArtifactIds:
        path = PurePosixPath(value)
        if len(path.parts) != 4 or path.parts[0] != "artifacts":
            raise ArtifactStoreError("invalid journaled artifact root")
        try:
            ids = ArtifactIds(UUID(path.parts[1]), UUID(path.parts[2]), UUID(path.parts[3]))
        except ValueError:
            raise ArtifactStoreError("invalid journaled artifact root") from None
        if (
            ids.knowledge_base_id != job.knowledge_base_id
            or (job.document_id is not None and ids.document_id != job.document_id)
            or str(ids.version_id) not in job.target_version_ids_json
        ):
            raise ArtifactStoreError("journaled artifact root escaped deletion scope")
        return ids

    @classmethod
    def _validated_artifact_roots(
        cls, job: KnowledgeDeletionJob
    ) -> tuple[tuple[ArtifactIds, ...], tuple[UUID, ...]]:
        try:
            target_ids = tuple(UUID(value) for value in job.target_version_ids_json)
        except (TypeError, ValueError):
            raise ArtifactStoreError("deletion version snapshot is invalid") from None
        version_values = tuple(
            value
            for value in job.artifact_roots_json
            if PurePosixPath(value).parts[:1] == ("artifacts",)
        )
        staging_values = tuple(
            value
            for value in job.artifact_roots_json
            if PurePosixPath(value).parts[:1] == ("staging",)
        )
        if len(version_values) + len(staging_values) != len(job.artifact_roots_json):
            raise ArtifactStoreError("deletion artifact snapshot is invalid")
        roots = tuple(cls._ids_from_root(job, value) for value in version_values)
        raw_ingestion_ids = job.checkpoint_json.get("ingestionJobIds", [])
        if not isinstance(raw_ingestion_ids, list):
            raise ArtifactStoreError("deletion staging snapshot is invalid")
        try:
            staging_ids = tuple(
                UUID(PurePosixPath(value).parts[1])
                for value in staging_values
                if len(PurePosixPath(value).parts) == 2
            )
            expected_staging = tuple(UUID(value) for value in raw_ingestion_ids)
        except (TypeError, ValueError):
            raise ArtifactStoreError("deletion staging snapshot is invalid") from None
        if (
            len(target_ids) != len(set(target_ids))
            or len(roots) != len(target_ids)
            or {item.version_id for item in roots} != set(target_ids)
            or len(staging_ids) != len(staging_values)
            or len(staging_ids) != len(set(staging_ids))
            or set(staging_ids) != set(expected_staging)
        ):
            raise ArtifactStoreError("deletion artifact snapshot is incomplete")
        return roots, staging_ids

    @staticmethod
    def _view(job: KnowledgeDeletionJob) -> DeletionView:
        return DeletionView(
            id=job.id,
            knowledge_base_id=job.knowledge_base_id,
            document_id=job.document_id,
            state=DeletionState(job.state),
            error_category=(
                KnowledgeErrorCategory(job.safe_error_category)
                if job.safe_error_category is not None
                else None
            ),
            created_at=job.created_at,
            updated_at=job.updated_at,
        )


def _deletion_lock_key(knowledge_base_id: UUID, document_id: UUID | None = None) -> int:
    value = knowledge_base_id.int
    if document_id is not None:
        value ^= document_id.int
    return int.from_bytes(value.to_bytes(16, "big")[:8], byteorder="big", signed=True)
