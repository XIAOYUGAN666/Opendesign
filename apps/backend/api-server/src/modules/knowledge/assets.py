"""Version-scoped media lookup; no client-controlled locator or authentication URL."""

from __future__ import annotations

import hashlib
import mimetypes
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import PurePosixPath
from typing import BinaryIO
from uuid import UUID, uuid5

from fastapi import HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool

from src.modules.common.exceptions import ApiError
from src.modules.knowledge.artifacts.manifest import (
    _read_manifest,
)
from src.modules.knowledge.artifacts.store import (
    ArtifactIds,
    ArtifactReference,
    ArtifactStore,
    ArtifactStoreError,
)
from src.modules.knowledge.enums import DocumentState, KnowledgeBaseState
from src.modules.knowledge.management import asset_uuid, body_view
from src.modules.knowledge.models import (
    CanonicalRevision,
    KnowledgeBase,
    KnowledgeCitationRetention,
    KnowledgeDocument,
    KnowledgeMutation,
    SourceRevision,
)


class KnowledgeAssetNotFound(ApiError):
    category = "KNOWLEDGE_ASSET_NOT_FOUND"
    status_code = 404
    retryable = False


class KnowledgeAssetUnavailable(ApiError):
    category = "KNOWLEDGE_ASSET_UNAVAILABLE"
    status_code = 503
    retryable = True


@dataclass(frozen=True)
class ResolvedKnowledgeAsset:
    media_type: str
    size_bytes: int
    sha256: str
    reference: ArtifactReference | None = field(default=None, repr=False)
    data: bytes | None = field(default=None, repr=False)
    original_pdf: bool = False


def original_reference(source: SourceRevision, version_id: UUID) -> ArtifactReference:
    return ArtifactReference(
        ArtifactIds(source.knowledge_base_id, source.document_id, version_id),
        PurePosixPath(source.artifact_ref),
        source.size_bytes,
        source.sha256,
    )


async def resolve_asset(
    session: AsyncSession,
    *,
    store: ArtifactStore,
    base_id: UUID,
    document_id: UUID,
    version_id: UUID,
    asset_id: UUID,
) -> ResolvedKnowledgeAsset:
    version = await session.scalar(
        select(CanonicalRevision)
        .join(KnowledgeDocument, KnowledgeDocument.id == CanonicalRevision.document_id)
        .join(KnowledgeBase, KnowledgeBase.id == KnowledgeDocument.knowledge_base_id)
        .where(
            CanonicalRevision.id == version_id,
            KnowledgeDocument.id == document_id,
            KnowledgeBase.id == base_id,
            or_(
                (KnowledgeDocument.state != DocumentState.DELETED)
                & (KnowledgeBase.state != KnowledgeBaseState.DELETED),
                select(KnowledgeCitationRetention.canonical_revision_id)
                .where(KnowledgeCitationRetention.canonical_revision_id == version_id)
                .exists(),
            ),
        )
    )
    if version is None:
        intake = await session.scalar(
            select(KnowledgeMutation)
            .join(KnowledgeDocument, KnowledgeDocument.id == KnowledgeMutation.document_id)
            .join(KnowledgeBase, KnowledgeBase.id == KnowledgeMutation.knowledge_base_id)
            .where(
                KnowledgeMutation.id == version_id,
                KnowledgeMutation.document_id == document_id,
                KnowledgeMutation.knowledge_base_id == base_id,
                KnowledgeMutation.command_json["scope"].as_string() == "image_intake",
                KnowledgeMutation.state == "applied",
                KnowledgeDocument.state == DocumentState.ACTIVE,
                KnowledgeBase.state == KnowledgeBaseState.ACTIVE,
            )
        )
        if intake is None:
            raise KnowledgeAssetNotFound()
        result = intake.result_json or {}
        try:
            ids = ArtifactIds(base_id, document_id, version_id)
            records = _read_manifest(store, ids, "artifacts.json", result["manifestSha256"])
            record = next(
                record
                for record in records
                if asset_uuid(document_id, str(record.relative_path)) == asset_id
            )
            if record.media_type != "image/png" or record.sha256 != result["asset"]["sha256"]:
                raise ValueError
            return ResolvedKnowledgeAsset(
                record.media_type,
                record.size_bytes,
                record.sha256,
                reference=store.reference(ids, record),
            )
        except (KeyError, ValueError, StopIteration, OSError, ArtifactStoreError):
            raise KnowledgeAssetNotFound() from None
    from sqlalchemy.ext.asyncio import async_sessionmaker

    from src.modules.knowledge.representation.canonical import CanonicalReader, _reference

    reader = CanonicalReader(async_sessionmaker(session.bind, expire_on_commit=False), store)
    try:
        source = await session.get(SourceRevision, version.source_revision_id)
        if source is None or (source.knowledge_base_id, source.document_id) != (
            base_id,
            document_id,
        ):
            raise KnowledgeAssetNotFound()
        if source.source_mime_type == "application/pdf" and (
            asset_uuid(document_id, source.artifact_ref) == asset_id
        ):
            return ResolvedKnowledgeAsset(
                source.source_mime_type,
                source.size_bytes,
                source.sha256,
                reference=original_reference(source, version_id),
                original_pdf=True,
            )
        manifest = await reader.load_read_manifest(version)
        for ordinal, block_record in enumerate(manifest.blocks):
            if uuid5(version_id, f"chunk-content:{block_record.block_id}") != asset_id:
                continue
            body = await run_in_threadpool(reader.read_body, block_record)
            if body.deleted:
                raise KnowledgeAssetNotFound()
            data = (
                body_view(body, document_id=document_id, ordinal=ordinal)
                .content.model_dump_json()
                .encode()
            )
            return ResolvedKnowledgeAsset(
                "application/json", len(data), hashlib.sha256(data).hexdigest(), data=data
            )
        for asset_record in manifest.artifacts:
            if asset_uuid(document_id, asset_record.relative_path) != asset_id:
                continue
            original = asset_record == manifest.source
            preview = asset_record.relative_path == "derived/source-preview.html"
            media_type = (
                source.source_mime_type
                if original
                else mimetypes.guess_type(asset_record.relative_path)[0]
                or "application/octet-stream"
            )
            if original and (
                asset_record.sha256 != source.sha256 or asset_record.size_bytes != source.size_bytes
            ):
                raise KnowledgeAssetUnavailable()
            # Raw provider HTML, JSON and arbitrary canonical files never become public assets.
            if (
                not (
                    original
                    or preview
                    or media_type.startswith("image/")
                    or media_type == "application/pdf"
                )
                or media_type == "image/svg+xml"
            ):
                raise KnowledgeAssetNotFound()
            return ResolvedKnowledgeAsset(
                media_type,
                asset_record.size_bytes,
                asset_record.sha256,
                reference=_reference(asset_record),
            )
    except (OSError, ValueError, TypeError, ArtifactStoreError):
        raise KnowledgeAssetUnavailable() from None
    raise KnowledgeAssetNotFound()


def parse_byte_range(value: str | None, size: int) -> tuple[int, int] | None:
    if value is None:
        return None
    try:
        if not value.startswith("bytes=") or "," in value:
            raise ValueError
        start_text, end_text = value[6:].split("-", 1)
        if not start_text:
            suffix = int(end_text)
            if suffix <= 0:
                raise ValueError
            start, end = max(0, size - suffix), size - 1
        else:
            start = int(start_text)
            end = min(int(end_text), size - 1) if end_text else size - 1
        if start < 0 or start >= size or end < start:
            raise ValueError
        return start, end
    except (ValueError, OverflowError):
        raise HTTPException(
            status_code=416,
            detail="range_not_satisfiable",
            headers={"Content-Range": f"bytes */{size}"},
        ) from None


async def stream_asset(
    store: ArtifactStore,
    asset: ResolvedKnowledgeAsset,
    range_header: str | None,
    if_range: str | None,
) -> StreamingResponse:
    etag = f'"{asset.sha256}"'
    requested = parse_byte_range(
        range_header if if_range is None or if_range == etag else None, asset.size_bytes
    )
    start, end = requested if requested is not None else (0, asset.size_bytes - 1)
    source: BinaryIO
    try:
        if asset.data is not None:
            source = BytesIO(asset.data)
        elif asset.reference is not None:
            open_asset = store.open_published if asset.original_pdf else store.open_verified
            source = await run_in_threadpool(open_asset, asset.reference)
        else:
            raise KnowledgeAssetUnavailable()
        await run_in_threadpool(source.seek, start)
    except (OSError, ValueError, TypeError, ArtifactStoreError):
        raise KnowledgeAssetUnavailable() from None

    async def body() -> AsyncIterator[bytes]:
        remaining = max(0, end - start + 1)
        try:
            while remaining:
                chunk = await run_in_threadpool(source.read, min(65536, remaining))
                if not chunk:
                    raise KnowledgeAssetUnavailable()
                remaining -= len(chunk)
                yield chunk
        finally:
            await run_in_threadpool(source.close)

    headers = {
        "Content-Length": str(max(0, end - start + 1)),
        "Accept-Ranges": "bytes",
        "ETag": etag,
        "Cache-Control": "private, no-store",
        "X-Content-Type-Options": "nosniff",
        "Content-Disposition": "attachment",
        "Content-Security-Policy": "sandbox; default-src 'none'; frame-ancestors 'none'",
    }
    if requested is not None:
        headers["Content-Range"] = f"bytes {start}-{end}/{asset.size_bytes}"
    return StreamingResponse(
        body(),
        status_code=206 if requested is not None else 200,
        media_type=asset.media_type,
        headers=headers,
        background=BackgroundTask(source.close),
    )
