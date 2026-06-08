from __future__ import annotations

from fastapi import APIRouter

router = APIRouter()


@router.get("/api/models/attachment-capabilities")
async def get_attachment_capabilities():
    return {"models": []}


@router.get("/api/threads/{thread_id}/attachments")
async def list_thread_attachments(thread_id: str):
    return {"thread_id": thread_id, "items": []}
