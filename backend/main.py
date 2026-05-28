"""Auxiliary FastAPI app.

Chat execution is served by LangGraph Agent Server from the repository root
`langgraph.json` configuration.
"""

import asyncio
import os
from collections import Counter
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.agent.tool_policy import ToolPolicy
from app.knowledge.indexer import rebuild_dlubal_index
from app.knowledge.sources import collect_provided_sources, scan_knowledge_sources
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
    web_search_enabled: bool = False
    dlubal_knowledge_enabled: bool = False
    rfem_mcp_enabled: bool = False


class KnowledgeSourceImportRequest(BaseModel):
    sources: list[str] = Field(default_factory=list)
    category: str = "用户提供"


def _admin_store() -> KnowledgeAdminStore:
    return KnowledgeAdminStore(SETTINGS.admin_db_path)


def _knowledge_root() -> Path:
    return Path(os.getenv("DLUBAL_KNOWLEDGE_ROOT", str(SETTINGS.dlubal_knowledge_root)))


def _probe_http_url(url: str, timeout_seconds: float) -> dict[str, object]:
    request = Request(url, method="GET")
    try:
        with urlopen(request, timeout=min(timeout_seconds, 3.0)) as response:
            return {"ok": True, "url": url, "status_code": response.status}
    except HTTPError as exc:
        return {"ok": True, "url": url, "status_code": exc.code}
    except Exception as exc:  # noqa: BLE001 - admin endpoint should return diagnostics.
        return {"ok": False, "url": url, "error": str(exc)}


def _scan_and_store_knowledge_sources() -> dict[str, object]:
    root = _knowledge_root()
    sources = scan_knowledge_sources(root)
    stored = _admin_store().replace_sources(sources)
    summary = Counter(source.type for source in stored)
    return {
        "root": str(root),
        "summary": {"pdf": summary.get("pdf", 0), "url": summary.get("url", 0)},
        "items": [source.to_dict() for source in stored],
    }


def _summary_for_sources(sources) -> dict[str, int]:
    summary = Counter(source.type for source in sources)
    return {"pdf": summary.get("pdf", 0), "url": summary.get("url", 0)}


@app.post("/api/admin/knowledge/sources/scan")
async def scan_admin_knowledge_sources():
    return await asyncio.to_thread(_scan_and_store_knowledge_sources)


@app.post("/api/admin/knowledge/sources/import")
async def import_admin_knowledge_sources(request: KnowledgeSourceImportRequest):
    category = request.category.strip() or "用户提供"
    sources = await asyncio.to_thread(
        collect_provided_sources,
        request.sources,
        default_category=category,
    )
    if not sources:
        raise HTTPException(status_code=400, detail="未识别到可用的 PDF、URL、目录或链接清单")
    stored = await asyncio.to_thread(_admin_store().upsert_sources, sources)
    return {
        "summary": _summary_for_sources(stored),
        "items": [source.to_dict() for source in stored],
    }


@app.get("/api/admin/knowledge/sources")
async def list_admin_knowledge_sources():
    return {"items": await asyncio.to_thread(_admin_store().list_sources)}


@app.get("/api/admin/knowledge/status")
async def get_admin_knowledge_status():
    return await asyncio.to_thread(_admin_store().get_knowledge_status)


@app.post("/api/admin/knowledge/index/rebuild")
async def rebuild_admin_knowledge_index(background_tasks: BackgroundTasks):
    store = _admin_store()
    job = await asyncio.to_thread(store.create_index_job, "rebuild")
    background_tasks.add_task(
        rebuild_dlubal_index,
        settings=SETTINGS,
        store=store,
        job_id=job.id,
    )
    return {"job": job.to_dict()}


@app.get("/api/admin/knowledge/index-jobs")
async def list_admin_index_jobs():
    return {"items": await asyncio.to_thread(_admin_store().list_index_jobs)}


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


@app.post("/api/admin/mcp/rfem/test")
async def test_admin_rfem_mcp_connection():
    url = os.getenv("RFEM_MCP_URL", SETTINGS.rfem_mcp_url)
    return await asyncio.to_thread(_probe_http_url, url, 3.0)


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
    return {"items": await asyncio.to_thread(_admin_store().list_tool_audit_logs)}


@app.get("/api/threads/{thread_id}/capabilities")
async def get_thread_capabilities(thread_id: str):
    return await asyncio.to_thread(_admin_store().get_thread_capabilities, thread_id)


@app.put("/api/threads/{thread_id}/capabilities")
async def set_thread_capabilities(thread_id: str, request: ThreadCapabilityRequest):
    return await asyncio.to_thread(
        _admin_store().save_thread_capabilities,
        thread_id,
        web_search_enabled=request.web_search_enabled,
        dlubal_knowledge_enabled=request.dlubal_knowledge_enabled,
        rfem_mcp_enabled=request.rfem_mcp_enabled,
    )
