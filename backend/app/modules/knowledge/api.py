from __future__ import annotations

import asyncio
import os
from collections import Counter
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, HTTPException

from app.modules.knowledge.indexer import rebuild_dlubal_index
from app.modules.knowledge.models import KnowledgeSourceImportRequest
from app.modules.knowledge.sources import collect_provided_sources, scan_knowledge_sources
from app.modules.knowledge.store import KnowledgeAdminStore
from app.platform.config import SETTINGS

router = APIRouter()


def admin_store() -> KnowledgeAdminStore:
    return KnowledgeAdminStore(SETTINGS.admin_db_path)


def knowledge_root() -> Path:
    return Path(os.getenv("DLUBAL_KNOWLEDGE_ROOT", str(SETTINGS.dlubal_knowledge_root)))


def _scan_and_store_knowledge_sources() -> dict[str, object]:
    root = knowledge_root()
    sources = scan_knowledge_sources(root)
    stored = admin_store().replace_sources(sources)
    summary = Counter(source.type for source in stored)
    return {
        "root": str(root),
        "summary": {"pdf": summary.get("pdf", 0), "url": summary.get("url", 0)},
        "items": [source.to_dict() for source in stored],
    }


def _summary_for_sources(sources) -> dict[str, int]:
    summary = Counter(source.type for source in sources)
    return {"pdf": summary.get("pdf", 0), "url": summary.get("url", 0)}


@router.post("/api/admin/knowledge/sources/scan")
async def scan_admin_knowledge_sources():
    return await asyncio.to_thread(_scan_and_store_knowledge_sources)


@router.post("/api/admin/knowledge/sources/import")
async def import_admin_knowledge_sources(request: KnowledgeSourceImportRequest):
    category = request.category.strip() or "用户提供"
    sources = await asyncio.to_thread(
        collect_provided_sources,
        request.sources,
        default_category=category,
    )
    if not sources:
        raise HTTPException(status_code=400, detail="未识别到可用的 PDF、URL、目录或链接清单")
    stored = await asyncio.to_thread(admin_store().upsert_sources, sources)
    return {
        "summary": _summary_for_sources(stored),
        "items": [source.to_dict() for source in stored],
    }


@router.get("/api/admin/knowledge/sources")
async def list_admin_knowledge_sources():
    return {"items": await asyncio.to_thread(admin_store().list_sources)}


@router.get("/api/admin/knowledge/status")
async def get_admin_knowledge_status():
    return await asyncio.to_thread(admin_store().get_knowledge_status)


@router.post("/api/admin/knowledge/index/rebuild")
async def rebuild_admin_knowledge_index(background_tasks: BackgroundTasks):
    store = admin_store()
    job = await asyncio.to_thread(store.create_index_job, "rebuild")
    background_tasks.add_task(
        rebuild_dlubal_index,
        settings=SETTINGS,
        store=store,
        job_id=job.id,
    )
    return {"job": job.to_dict()}


@router.get("/api/admin/knowledge/index-jobs")
async def list_admin_index_jobs():
    return {"items": await asyncio.to_thread(admin_store().list_index_jobs)}
