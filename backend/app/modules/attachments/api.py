from __future__ import annotations

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import Response

from app.modules.attachments.models import AttachmentCreate
from app.modules.attachments.service import attachment_service

router = APIRouter(tags=["attachments"])


def _record_response(record) -> dict[str, object]:
    return {
        "attachment_id": record.attachment_id,
        "thread_id": record.thread_id,
        "filename": record.filename,
        "mime_type": record.mime_type,
        "size_bytes": record.size_bytes,
        "url": f"/api/attachments/{record.attachment_id}",
        "virtual_path": record.virtual_path,
    }


@router.post("/api/attachments")
async def upload_attachment(
    thread_id: str = Form(...),
    file: UploadFile = File(...),
) -> dict[str, object]:
    content = await file.read()
    try:
        record = attachment_service().create(
            thread_id=thread_id,
            payload=AttachmentCreate(
                filename=file.filename or "attachment",
                mime_type=file.content_type or "application/octet-stream",
                content=content,
            ),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _record_response(record)


@router.get("/api/attachments/{attachment_id}")
def download_attachment(attachment_id: str) -> Response:
    try:
        record = attachment_service().read(attachment_id)
        content = attachment_service().read_bytes(attachment_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Attachment not found") from exc
    return Response(content=content, media_type=record.mime_type)


@router.delete("/api/attachments/{attachment_id}")
def delete_attachment(attachment_id: str) -> dict[str, bool]:
    try:
        attachment_service().delete(attachment_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Attachment not found") from exc
    return {"deleted": True}
