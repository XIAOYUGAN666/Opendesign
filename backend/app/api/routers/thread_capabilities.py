from __future__ import annotations

import asyncio

from fastapi import APIRouter

import app.api.deps as deps
from app.api.schemas import ThreadCapabilityRequest

router = APIRouter()


@router.get("/api/threads/{thread_id}/capabilities")
async def get_thread_capabilities(thread_id: str):
    return await asyncio.to_thread(deps.admin_store().get_thread_capabilities, thread_id)


@router.put("/api/threads/{thread_id}/capabilities")
async def set_thread_capabilities(thread_id: str, request: ThreadCapabilityRequest):
    return await asyncio.to_thread(
        deps.admin_store().save_thread_capabilities,
        thread_id,
        web_search_enabled=request.web_search_enabled,
        dlubal_knowledge_enabled=request.dlubal_knowledge_enabled,
        rfem_mcp_enabled=request.rfem_mcp_enabled,
    )
