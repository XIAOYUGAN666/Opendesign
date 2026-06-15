from __future__ import annotations

import hashlib
import time
import uuid
from dataclasses import replace
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from PIL import UnidentifiedImageError
from pypdf.errors import PyPdfError

from app.modules.attachments.converters import convert_image, convert_pdf, convert_text
from app.modules.attachments.model_capabilities import AttachmentCapabilityRegistry
from app.modules.attachments.models import AttachmentRecord, AttachmentRenameRequest
from app.modules.attachments.storage import AttachmentStorage
from app.modules.attachments.store import AttachmentStore, utc_now
from app.modules.attachments.validation import validate_upload
from app.platform.config import SETTINGS

router = APIRouter()
CONVERSION_FAILURE_EXCEPTIONS = (
    ValueError,
    UnidentifiedImageError,
    PyPdfError,
    OSError,
    EOFError,
)


def _registry() -> AttachmentCapabilityRegistry:
    settings = SETTINGS
    default_model = str(settings.default_model).strip()
    if not default_model:
        raise RuntimeError("attachment capabilities require default_model")
    raw_capabilities = getattr(settings, "attachment_capabilities", {}) or {}
    capability_policy = raw_capabilities if isinstance(raw_capabilities, dict) else {}
    return AttachmentCapabilityRegistry.from_policy(
        capability_policy,
        default_model=default_model,
    )


def attachment_store() -> AttachmentStore:
    return AttachmentStore(SETTINGS.attachment_db_path)


def attachment_storage() -> AttachmentStorage:
    return AttachmentStorage(SETTINGS.attachment_storage_root)


def _attachment_id() -> str:
    return f"att-{int(time.time() * 1000)}-{uuid.uuid4().hex[:12]}"


def _relative(thread_id: str, attachment_id: str, filename: str) -> str:
    return f"{thread_id}/{attachment_id}/{filename}"


def _get_record(thread_id: str, attachment_id: str) -> AttachmentRecord:
    try:
        return attachment_store().get(thread_id, attachment_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="attachment not found") from exc


def _visible_record(thread_id: str, attachment_id: str) -> AttachmentRecord:
    record = _get_record(thread_id, attachment_id)
    if record.status == "deleted":
        raise HTTPException(status_code=404, detail="attachment not found")
    return record


def _file_response(
    *,
    relative_path: str | None,
    media_type: str,
    filename: str | None = None,
) -> FileResponse:
    if relative_path is None:
        raise HTTPException(status_code=404, detail="attachment content not found")
    try:
        path = attachment_storage().safe_relative_path(relative_path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not path.exists():
        raise HTTPException(status_code=404, detail="attachment content not found")
    return FileResponse(path, media_type=media_type, filename=filename)


@router.get("/api/models/attachment-capabilities")
async def get_attachment_capabilities():
    return _registry().to_dict()


@router.post("/api/threads/{thread_id}/attachments")
async def upload_thread_attachment(
    thread_id: str,
    file: UploadFile = File(...),
    model_id: str | None = Form(None),
):
    registry = _registry()
    requested_model = (model_id or "").strip()
    if not requested_model:
        raise HTTPException(status_code=400, detail="model_id is required")
    capability = registry.for_model(requested_model)
    if capability is None:
        raise HTTPException(status_code=400, detail=f"unknown attachment model: {requested_model}")
    data = await file.read()
    filename = Path(file.filename or "attachment").name
    if len(data) > capability.max_file_bytes:
        raise HTTPException(
            status_code=400,
            detail=f"attachment too large for model max_file_bytes={capability.max_file_bytes}",
        )
    current_records = attachment_store().list_thread(thread_id)
    current_total_bytes = sum(record.size_bytes for record in current_records)

    try:
        validation = validate_upload(
            filename=filename,
            mime_type=file.content_type or "",
            data=data,
            current_count=len(current_records),
            current_total_bytes=current_total_bytes,
            max_single_file_bytes=capability.max_file_bytes,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    attachment_id = _attachment_id()
    storage = attachment_storage()
    suffix = Path(filename).suffix.lower()
    original_filename = f"original{suffix}" if suffix else "original"
    storage_path = _relative(thread_id, attachment_id, original_filename)
    try:
        storage.attachment_dir(thread_id, attachment_id)
        original_path = storage.write_bytes(storage_path, data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    now = utc_now()
    record = AttachmentRecord(
        attachment_id=attachment_id,
        thread_id=thread_id,
        message_id=None,
        original_name=filename,
        display_name=filename,
        kind=validation.kind,
        mime_type=validation.normalized_mime_type,
        size_bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        status="processing",
        storage_path=storage_path,
        thumbnail_path=None,
        extracted_text_path=None,
        page_count=None,
        char_count=None,
        model_input_mode=None,
        error_message=None,
        created_at=now,
        updated_at=now,
        deleted_at=None,
    )

    try:
        if not capability.supports(validation.kind):
            raise ValueError(
                f"model {capability.name} does not support {validation.kind} attachments"
            )
        if validation.kind == "image":
            thumbnail_relative = _relative(thread_id, attachment_id, "thumbnail.png")
            result = convert_image(
                original_path,
                storage.safe_relative_path(thumbnail_relative),
            )
            record = replace(
                record,
                status="ready",
                thumbnail_path=thumbnail_relative if result.thumbnail_path else None,
                model_input_mode="image",
                updated_at=utc_now(),
            )
        elif validation.kind == "pdf":
            result = convert_pdf(
                original_path,
                max_pages=capability.max_pdf_pages,
                max_chars=capability.max_text_chars,
            )
            record = replace(
                record,
                status="ready",
                extracted_text_path=_relative(thread_id, attachment_id, "extracted.txt"),
                page_count=result.page_count,
                char_count=result.char_count,
                model_input_mode="pdf" if capability.native_pdf else "text",
                updated_at=utc_now(),
            )
        else:
            result = convert_text(original_path, max_chars=capability.max_text_chars)
            record = replace(
                record,
                status="ready",
                extracted_text_path=_relative(thread_id, attachment_id, "extracted.txt"),
                char_count=result.char_count,
                model_input_mode="text",
                updated_at=utc_now(),
            )
    except CONVERSION_FAILURE_EXCEPTIONS as exc:
        record = replace(
            record,
            status="rejected",
            error_message=f"attachment conversion failed: {exc}",
            updated_at=utc_now(),
        )
    return attachment_store().upsert(record).to_dict()


@router.get("/api/threads/{thread_id}/attachments")
async def list_thread_attachments(thread_id: str):
    items = [record.to_dict() for record in attachment_store().list_thread(thread_id)]
    return {"thread_id": thread_id, "items": items}


@router.get("/api/threads/{thread_id}/attachments/{attachment_id}")
async def get_thread_attachment(thread_id: str, attachment_id: str):
    return _visible_record(thread_id, attachment_id).to_dict()


@router.get("/api/threads/{thread_id}/attachments/{attachment_id}/content")
async def get_thread_attachment_content(thread_id: str, attachment_id: str):
    record = _visible_record(thread_id, attachment_id)
    if record.extracted_text_path is None:
        raise HTTPException(status_code=404, detail="attachment text not found")
    try:
        text = (
            attachment_storage()
            .safe_relative_path(record.extracted_text_path)
            .read_text(encoding="utf-8")
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="attachment text not found") from exc
    return {"attachment_id": attachment_id, "thread_id": thread_id, "text": text}


@router.get("/api/threads/{thread_id}/attachments/{attachment_id}/download")
async def download_thread_attachment(thread_id: str, attachment_id: str):
    record = _visible_record(thread_id, attachment_id)
    return _file_response(
        relative_path=record.storage_path,
        media_type=record.mime_type,
        filename=record.display_name,
    )


@router.get("/api/threads/{thread_id}/attachments/{attachment_id}/thumbnail")
async def get_thread_attachment_thumbnail(thread_id: str, attachment_id: str):
    record = _visible_record(thread_id, attachment_id)
    return _file_response(relative_path=record.thumbnail_path, media_type="image/png")


@router.patch("/api/threads/{thread_id}/attachments/{attachment_id}")
async def rename_thread_attachment(
    thread_id: str,
    attachment_id: str,
    request: AttachmentRenameRequest,
):
    _visible_record(thread_id, attachment_id)
    try:
        return (
            attachment_store()
            .rename(
                thread_id,
                attachment_id,
                request.display_name,
            )
            .to_dict()
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="attachment not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/api/threads/{thread_id}/attachments/{attachment_id}")
async def delete_thread_attachment(thread_id: str, attachment_id: str):
    try:
        return attachment_store().soft_delete(thread_id, attachment_id).to_dict()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="attachment not found") from exc


@router.delete("/api/threads/{thread_id}/attachments")
async def delete_thread_attachments(thread_id: str):
    try:
        attachment_storage().delete_thread(thread_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    attachment_store().delete_thread_records(thread_id)
    return {"thread_id": thread_id, "deleted": True}
