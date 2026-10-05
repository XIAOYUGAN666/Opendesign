from __future__ import annotations

import asyncio
import hashlib
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import BinaryIO, cast
from uuid import UUID, uuid4

from sqlalchemy import func, or_, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.modules.attachments.exceptions import (
    AttachmentConflict,
    AttachmentIntegrityError,
    AttachmentNotFound,
    AttachmentTooLarge,
)
from src.modules.attachments.models import (
    ChatAttachment,
    ChatAttachmentExtraction,
    ChatAttachmentReference,
)
from src.modules.attachments.schemas import (
    AttachmentDirectory,
    AttachmentPolicy,
    AttachmentScope,
    AttachmentStatus,
    AttachmentView,
    ClaimRequest,
    ExtractionStatus,
    ExtractionView,
    UploadRequest,
)
from src.modules.attachments.store import AttachmentStore

ScopeValidator = Callable[[AttachmentScope], Awaitable[None]]


def extraction_view(row: ChatAttachmentExtraction) -> ExtractionView:
    return ExtractionView(
        attachment_id=row.attachment_id,
        extraction_id=row.id,
        status=cast(ExtractionStatus, row.status),
        error_category=row.error_category,
        path=f"/attachments/{row.attachment_id}/derived/{row.id}/content.md"
        if row.status == "ready"
        else None,
        limitations=["不包含 OCR；扫描或混合 PDF 可能缺页；不重算 Excel 公式。"],
    )


def scope_of(row: ChatAttachment) -> AttachmentScope:
    return AttachmentScope(
        workspace_id=row.workspace_id,
        workspace_binding_version=row.workspace_binding_version,
        thread_id=row.thread_id,
    )


def view_of(row: ChatAttachment) -> AttachmentView:
    return AttachmentView(
        id=row.id,
        scope=scope_of(row),
        filename=row.filename,
        mime_type=row.mime_type,
        size_bytes=row.size_bytes,
        sha256=row.sha256,
        status=cast(AttachmentStatus, row.status),
        path=f"/attachments/{row.id}/original/{row.filename}",
        extraction=ExtractionView(attachment_id=row.id),
    )


def verified_mime(source: BinaryIO, filename: str) -> str:
    """Classify from bytes; never reflect the client-provided content type."""
    from PIL import Image, UnidentifiedImageError

    source.seek(0)
    prefix = source.read(16)
    source.seek(0)
    if prefix.startswith(b"%PDF-"):
        return "application/pdf"
    try:
        with Image.open(source, formats=["PNG", "JPEG", "WEBP", "GIF"]) as image:
            mime = Image.MIME.get(image.format or "", "application/octet-stream")
            image.verify()
            return mime
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        pass
    finally:
        source.seek(0)
    # Text decoding validates the complete bounded stream, not merely its prefix.
    import codecs

    decoder = codecs.getincrementaldecoder("utf-8")("strict")
    try:
        while chunk := source.read(65536):
            if b"\x00" in chunk:
                return "application/octet-stream"
            decoder.decode(chunk)
        decoder.decode(b"", final=True)
        return "text/plain"
    except UnicodeDecodeError:
        return "application/octet-stream"
    finally:
        source.seek(0)


class AttachmentService:
    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        store: AttachmentStore,
        policy: AttachmentPolicy,
        validate_scope: ScopeValidator,
    ):
        self.sessions, self.store, self.policy, self.validate_scope = (
            sessions,
            store,
            policy,
            validate_scope,
        )

    async def _row(
        self,
        session: AsyncSession,
        attachment_id: UUID,
        scope: AttachmentScope | None = None,
        *,
        lock: bool = False,
    ) -> ChatAttachment:
        query = select(ChatAttachment).where(
            ChatAttachment.id == attachment_id, ChatAttachment.principal == "local-user"
        )
        if lock:
            query = query.with_for_update()
        row = await session.scalar(query)
        if row is None or (scope is not None and scope_of(row) != scope):
            raise AttachmentNotFound()
        await self.validate_scope(scope_of(row))
        return row

    async def create_upload(self, scope: AttachmentScope, request: UploadRequest) -> AttachmentView:
        await self.validate_scope(scope)
        async with self.sessions.begin() as session:
            key = int.from_bytes(hashlib.sha256(scope.thread_id.bytes).digest()[:8], signed=True)
            await session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": key})
            count = await session.scalar(
                select(func.count())
                .select_from(ChatAttachment)
                .where(
                    ChatAttachment.thread_id == scope.thread_id,
                    ChatAttachment.status.in_(["uploading", "ready"]),
                )
            )
            if (count or 0) >= self.policy.max_files_per_message:
                raise AttachmentTooLarge()
            row = ChatAttachment(
                id=uuid4(),
                principal=scope.principal,
                workspace_id=scope.workspace_id,
                workspace_binding_version=scope.workspace_binding_version,
                thread_id=scope.thread_id,
                filename=request.filename,
                mime_type="application/octet-stream",
                size_bytes=0,
                status="uploading",
                lease_until=datetime.now(UTC) + timedelta(minutes=15),
            )
            session.add(row)
            await session.flush()
            return view_of(row)

    async def get(
        self, attachment_id: UUID, scope: AttachmentScope | None = None
    ) -> AttachmentView:
        async with self.sessions() as session:
            return await self._view(session, await self._row(session, attachment_id, scope))

    async def _view(self, session: AsyncSession, row: ChatAttachment) -> AttachmentView:
        result = view_of(row)
        latest = await session.scalar(
            select(ChatAttachmentExtraction)
            .where(
                ChatAttachmentExtraction.attachment_id == row.id,
                ChatAttachmentExtraction.source_sha256 == row.sha256,
            )
            .order_by(ChatAttachmentExtraction.created_at.desc())
            .limit(1)
        )
        if latest is not None:
            result.extraction = extraction_view(latest)
        return result

    async def finalize(self, attachment_id: UUID, source: BinaryIO) -> AttachmentView:
        failure: AttachmentTooLarge | AttachmentIntegrityError | None = None
        async with self.sessions.begin() as session:
            row = await self._row(session, attachment_id, lock=True)
            if row.status != "uploading":
                raise AttachmentConflict()
            try:
                write = asyncio.create_task(
                    asyncio.to_thread(
                        self.store.put, row.id, source, max_bytes=self.policy.max_file_bytes
                    )
                )
                try:
                    saved = await asyncio.shield(write)
                except asyncio.CancelledError:
                    # Do not release the row lock or close UploadFile while the worker still writes.
                    await write
                    raise
                row.object_key, row.size_bytes, row.sha256 = (
                    saved.object_key,
                    saved.size_bytes,
                    saved.sha256,
                )
                with await asyncio.to_thread(
                    self.store.open_verified, saved.object_key, sha256=saved.sha256
                ) as verified:
                    row.mime_type = await asyncio.to_thread(verified_mime, verified, row.filename)
                row.status, row.lease_until = "ready", None
            except (AttachmentTooLarge, AttachmentIntegrityError, OSError) as error:
                row.status, row.lease_until = "failed", None
                failure = (
                    error
                    if isinstance(error, (AttachmentTooLarge, AttachmentIntegrityError))
                    else AttachmentIntegrityError()
                )
            result = view_of(row)
        if failure is not None:
            raise failure
        return result

    async def open_content(
        self, attachment_id: UUID, scope: AttachmentScope | None = None
    ) -> tuple[AttachmentView, BinaryIO]:
        async with self.sessions() as session:
            row = await self._row(session, attachment_id, scope)
            if (
                row.status not in {"ready", "sealed", "referenced"}
                or not row.object_key
                or not row.sha256
            ):
                raise AttachmentConflict()
            stream = await asyncio.to_thread(
                self.store.open_verified, row.object_key, sha256=row.sha256
            )
            return view_of(row), stream

    async def seal(self, attachment_id: UUID) -> AttachmentView:
        async with self.sessions.begin() as session:
            row = await self._row(session, attachment_id, lock=True)
            if row.status not in {"ready", "sealed", "referenced"}:
                raise AttachmentConflict()
            if row.object_key is None or row.sha256 is None:
                raise AttachmentIntegrityError()
            with await asyncio.to_thread(
                self.store.open_verified, row.object_key, sha256=row.sha256
            ):
                pass
            if row.status == "ready":
                row.status = "sealed"
            return view_of(row)

    async def claim(self, scope: AttachmentScope, request: ClaimRequest) -> AttachmentDirectory:
        await self.validate_scope(scope)
        async with self.sessions.begin() as session:
            key = int.from_bytes(
                hashlib.sha256(scope.thread_id.bytes + request.message_id.encode()).digest()[:8],
                signed=True,
            )
            await session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": key})
            existing = set(
                await session.scalars(
                    select(ChatAttachmentReference.attachment_id).where(
                        ChatAttachmentReference.thread_id == scope.thread_id,
                        ChatAttachmentReference.message_id == request.message_id,
                    )
                )
            )
            ids = existing | set(request.attachment_ids)
            if len(ids) > self.policy.max_files_per_message:
                raise AttachmentTooLarge()
            rows = [await self._row(session, item, scope, lock=True) for item in sorted(ids)]
            if sum(row.size_bytes for row in rows) > self.policy.max_message_bytes:
                raise AttachmentTooLarge()
            for row in rows:
                if row.status not in {"sealed", "referenced"}:
                    raise AttachmentConflict()
                row.status = "referenced"
                await session.execute(
                    insert(ChatAttachmentReference)
                    .values(
                        thread_id=scope.thread_id,
                        message_id=request.message_id,
                        attachment_id=row.id,
                    )
                    .on_conflict_do_nothing()
                )
            return AttachmentDirectory(
                attachments=[await self._view(session, row) for row in rows], policy=self.policy
            )

    async def directory(self, scope: AttachmentScope) -> AttachmentDirectory:
        await self.validate_scope(scope)
        async with self.sessions() as session:
            rows = await session.scalars(
                select(ChatAttachment).where(
                    ChatAttachment.workspace_id == scope.workspace_id,
                    ChatAttachment.workspace_binding_version == scope.workspace_binding_version,
                    ChatAttachment.thread_id == scope.thread_id,
                    ChatAttachment.principal == scope.principal,
                    ChatAttachment.status == "referenced",
                )
            )
            return AttachmentDirectory(
                attachments=[await self._view(session, row) for row in rows], policy=self.policy
            )

    async def remove(self, attachment_id: UUID) -> None:
        async with self.sessions.begin() as session:
            row = await self._row(session, attachment_id, lock=True)
            if row.status in {"sealed", "referenced"}:
                raise AttachmentConflict()
            row.status = "cancelled"
            await session.flush()
            # A failed transaction can leave a private orphan, never delete a referenced original.
            await asyncio.to_thread(self.store.remove, f"{row.id.hex}/original")

    async def cleanup_unsealed(self, now: datetime) -> int:
        async with self.sessions.begin() as session:
            rows = list(
                await session.scalars(
                    select(ChatAttachment)
                    .where(
                        ChatAttachment.status.in_(["uploading", "ready", "failed"]),
                        ChatAttachment.updated_at
                        < now - timedelta(seconds=self.policy.unsealed_ttl_seconds),
                        or_(ChatAttachment.lease_until.is_(None), ChatAttachment.lease_until < now),
                        ~select(ChatAttachmentReference.attachment_id)
                        .where(ChatAttachmentReference.attachment_id == ChatAttachment.id)
                        .exists(),
                    )
                    .with_for_update(skip_locked=True)
                    .limit(100)
                )
            )
            for row in rows:
                await asyncio.to_thread(self.store.remove, f"{row.id.hex}/original")
                row.status = "cancelled"
                row.updated_at = now
            return len(rows)
