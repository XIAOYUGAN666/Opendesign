"""Version-scoped media lookup; no client-controlled locator or authentication URL."""

from __future__ import annotations

import hashlib
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from io import BytesIO
from typing import BinaryIO
from uuid import UUID

from fastapi import HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool

from src.modules.common.exceptions import ApiError
from src.modules.knowledge.artifacts.manifest import (
    _read_manifest,
    read_publication_manifest,
)
from src.modules.knowledge.artifacts.store import (
    ArtifactIds,
    ArtifactReference,
    ArtifactStore,
    ArtifactStoreError,
)
from src.modules.knowledge.enums import DocumentState, KnowledgeBaseState, VersionPublishState
from src.modules.knowledge.management import CONTENT, asset_uuid
from src.modules.knowledge.models import (
    KnowledgeBase,
    KnowledgeChunkVersion,
    KnowledgeDocument,
    KnowledgeDocumentVersion,
    KnowledgeMutation,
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
        select(KnowledgeDocumentVersion)
        .join(KnowledgeDocument, KnowledgeDocument.id == KnowledgeDocumentVersion.document_id)
        .join(KnowledgeBase, KnowledgeBase.id == KnowledgeDocument.knowledge_base_id)
        .where(
            KnowledgeDocumentVersion.id == version_id,
            KnowledgeDocument.id == document_id,
            KnowledgeBase.id == base_id,
            KnowledgeDocument.state != DocumentState.DELETED,
            KnowledgeBase.state != KnowledgeBaseState.DELETED,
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
    published = version.publish_state in {
        VersionPublishState.PUBLISHED,
        VersionPublishState.SUPERSEDED,
    }
    if published:
        chunk = await session.scalar(
            select(KnowledgeChunkVersion).where(
                KnowledgeChunkVersion.document_id == document_id,
                KnowledgeChunkVersion.version_id == version_id,
                KnowledgeChunkVersion.content_asset_id == asset_id,
                KnowledgeChunkVersion.deleted.is_(False),
            )
        )
        if chunk is not None:
            data = CONTENT.validate_python(chunk.content_json).model_dump_json().encode()
            return ResolvedKnowledgeAsset(
                "application/json", len(data), hashlib.sha256(data).hexdigest(), data=data
            )
    ids = ArtifactIds(base_id, document_id, version_id)
    try:
        records = (
            read_publication_manifest(store, ids, version.artifact_manifest_sha256)
            if published
            else _read_manifest(store, ids, "artifacts.json", version.artifact_manifest_sha256)
        )
        for record in records:
            if asset_uuid(document_id, str(record.relative_path)) != asset_id:
                continue
            original = str(record.relative_path).startswith("source/original.")
            preview = str(record.relative_path) == "derived/source-preview.html"
            webpage = record.relative_path.name == "main.html"
            if not published and not original:
                raise KnowledgeAssetNotFound()
            if original and record.sha256 != version.source_sha256:
                raise KnowledgeAssetUnavailable()
            if not (
                original
                or preview
                or webpage
                or record.media_type.startswith("image/")
                or record.media_type == "application/pdf"
            ):
                raise KnowledgeAssetNotFound()
            if record.media_type == "image/svg+xml":
                raise KnowledgeAssetNotFound()
            return ResolvedKnowledgeAsset(
                record.media_type,
                record.size_bytes,
                record.sha256,
                reference=store.reference(ids, record),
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
            source = await run_in_threadpool(store.open_verified, asset.reference)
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
