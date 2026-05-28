"""Auxiliary FastAPI app.

Chat execution is served by LangGraph Agent Server from the repository root
`langgraph.json` configuration.
"""

import asyncio
import os
from collections import Counter
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.agent.tool_policy import ToolPolicy
from app.knowledge.indexer import rebuild_dlubal_index
from app.knowledge.sources import scan_knowledge_sources
from app.knowledge.store import KnowledgeAdminStore
from app.runtime.config import SETTINGS

app = FastAPI(title="OpenDesign Auxiliary API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:1420", "http://127.0.0.1:1420"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health():
    return {"status": "ok"}


class ThreadCapabilityRequest(BaseModel):
    dlubal_knowledge_enabled: bool = False
    rfem_mcp_enabled: bool = False


def _admin_store() -> KnowledgeAdminStore:
    return KnowledgeAdminStore(SETTINGS.admin_db_path)


def _knowledge_root() -> Path:
    return Path(os.getenv("DLUBAL_KNOWLEDGE_ROOT", str(SETTINGS.dlubal_knowledge_root)))


@app.post("/api/admin/knowledge/sources/scan")
async def scan_admin_knowledge_sources():
    sources = scan_knowledge_sources(_knowledge_root())
    stored = _admin_store().replace_sources(sources)
    summary = Counter(source.type for source in stored)
    return {
        "root": str(_knowledge_root()),
        "summary": {"pdf": summary.get("pdf", 0), "url": summary.get("url", 0)},
        "items": [source.to_dict() for source in stored],
    }


@app.get("/api/admin/knowledge/sources")
async def list_admin_knowledge_sources():
    return {"items": _admin_store().list_sources()}


@app.get("/api/admin/knowledge/status")
async def get_admin_knowledge_status():
    return await asyncio.to_thread(_admin_store().get_knowledge_status)


@app.post("/api/admin/knowledge/index/rebuild")
async def rebuild_admin_knowledge_index(background_tasks: BackgroundTasks):
    store = _admin_store()
    job = store.create_index_job("rebuild")
    background_tasks.add_task(
        rebuild_dlubal_index,
        settings=SETTINGS,
        store=store,
        job_id=job.id,
    )
    return {"job": job.to_dict()}


@app.get("/api/admin/knowledge/index-jobs")
async def list_admin_index_jobs():
    return {"items": _admin_store().list_index_jobs()}


@app.get("/api/admin/mcp/rfem")
async def get_admin_rfem_mcp_config():
    return {
        "name": "rfem",
        "transport": "http",
        "url": os.getenv("RFEM_MCP_URL", SETTINGS.rfem_mcp_url),
        "enabled": True,
        "timeout_seconds": 20.0,
        "retries": 2,
    }


@app.get("/api/admin/mcp/tools")
async def list_admin_mcp_tools():
    default_policies = [
        ToolPolicy(
            server="rfem",
            tool_name="rfem_get_model_info",
            risk_level="read",
            requires_confirmation=False,
        ),
        ToolPolicy(
            server="rfem",
            tool_name="rfem_create_member_load",
            risk_level="high",
            requires_confirmation=True,
        ),
    ]
    return {"items": [policy.to_dict() for policy in default_policies]}


@app.get("/api/admin/mcp/audit")
async def list_admin_mcp_audit():
    return {"items": []}


@app.get("/api/threads/{thread_id}/capabilities")
async def get_thread_capabilities(thread_id: str):
    return _admin_store().get_thread_capabilities(thread_id)


@app.put("/api/threads/{thread_id}/capabilities")
async def set_thread_capabilities(thread_id: str, request: ThreadCapabilityRequest):
    return _admin_store().save_thread_capabilities(
        thread_id,
        dlubal_knowledge_enabled=request.dlubal_knowledge_enabled,
        rfem_mcp_enabled=request.rfem_mcp_enabled,
    )
