from __future__ import annotations

import asyncio

from fastapi import APIRouter

from app.modules.conversations.models import ThreadCapabilityRequest
from app.modules.conversations.repository import ThreadCapabilityStore
from app.platform.config import SETTINGS

router = APIRouter()


def capability_store() -> ThreadCapabilityStore:
    return ThreadCapabilityStore(SETTINGS.admin_db_path)


@router.get("/api/threads/{thread_id}/capabilities")
async def get_thread_capabilities(thread_id: str):
    return await asyncio.to_thread(capability_store().get, thread_id)


@router.put("/api/threads/{thread_id}/capabilities")
async def set_thread_capabilities(thread_id: str, request: ThreadCapabilityRequest):
    return await asyncio.to_thread(
        capability_store().save,
        thread_id,
        web_search_enabled=request.web_search_enabled,
        dlubal_knowledge_enabled=request.dlubal_knowledge_enabled,
    )
