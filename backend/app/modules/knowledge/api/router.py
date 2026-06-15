from __future__ import annotations

import asyncio
from collections import Counter
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.modules.knowledge.api.schemas import (
    DirectoryCreateRequest,
    ImportPathsRequest,
    ToggleSourceRequest,
    UrlCreateRequest,
)
from app.modules.knowledge.models import KnowledgeSourceCreate, SourceType
from app.modules.knowledge.storage.files import KnowledgeFileStorage, StoredKnowledgeFile
from app.modules.knowledge.storage.repository import KnowledgeRepository
from app.platform.config import SETTINGS

router = APIRouter()


def knowledge_repository() -> KnowledgeRepository:
    return KnowledgeRepository(SETTINGS.admin_db_path)


def file_storage() -> KnowledgeFileStorage:
    return KnowledgeFileStorage(SETTINGS.knowledge_storage_root)


def _source_to_dict(source) -> dict[str, object]:
    return source.to_dict()


def _summary(items: list[dict[str, object]]) -> dict[str, int]:
    counts = Counter(str(item.get("source_type") or "") for item in items)
    return {
        "file": counts.get(SourceType.FILE.value, 0),
        "directory": counts.get(SourceType.DIRECTORY.value, 0),
        "url": counts.get(SourceType.URL.value, 0),
    }


def _create_file_source(
    repo: KnowledgeRepository,
    stored: StoredKnowledgeFile,
) -> dict[str, object]:
    source = repo.create_source(
        KnowledgeSourceCreate(
            source_type=SourceType.FILE,
            uri=str(stored.storage_path),
            display_name=stored.display_name,
            metadata={
                "original_path": str(stored.original_path),
                "mime_type": stored.mime_type,
            },
            size_bytes=stored.size_bytes,
            content_hash=stored.content_hash,
        )
    )
    return _source_to_dict(source)


@router.get("/api/admin/knowledge/sources")
async def list_sources():
    repo = knowledge_repository()
    sources = await asyncio.to_thread(repo.list_sources)
    return {"items": [_source_to_dict(source) for source in sources]}


@router.post("/api/admin/knowledge/files/upload")
async def upload_files(
    files: list[UploadFile] = File(...),
    parse_now: bool = Form(False),
):
    del parse_now
    repo = knowledge_repository()
    storage = file_storage()
    items: list[dict[str, object]] = []
    for upload in files:
        try:
            stored = await storage.save_upload(upload)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        items.append(await asyncio.to_thread(_create_file_source, repo, stored))
    return {"summary": _summary(items), "items": items}


@router.post("/api/admin/knowledge/files/import-paths")
async def import_file_paths(request: ImportPathsRequest):
    repo = knowledge_repository()
    storage = file_storage()
    items: list[dict[str, object]] = []
    for raw_path in request.paths:
        if not str(raw_path).strip():
            continue
        try:
            stored = await asyncio.to_thread(storage.copy_local_file, raw_path)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        items.append(await asyncio.to_thread(_create_file_source, repo, stored))
    if not items:
        raise HTTPException(status_code=400, detail="未选择可导入的文件")
    return {"summary": _summary(items), "items": items}


@router.post("/api/admin/knowledge/directories")
async def add_directory(request: DirectoryCreateRequest):
    del request.parse_now
    repo = knowledge_repository()
    storage = file_storage()
    directory = Path(request.path)
    if not directory.is_dir():
        raise HTTPException(status_code=400, detail=f"目录不存在: {directory}")
    directory_source = await asyncio.to_thread(
        repo.create_source,
        KnowledgeSourceCreate(
            source_type=SourceType.DIRECTORY,
            uri=str(directory),
            display_name=directory.name or str(directory),
            metadata={"path": str(directory)},
        ),
    )
    items = [_source_to_dict(directory_source)]
    for file_path in await asyncio.to_thread(storage.scan_directory, directory):
        stored = await asyncio.to_thread(storage.copy_local_file, file_path)
        items.append(await asyncio.to_thread(_create_file_source, repo, stored))
    return {"summary": _summary(items), "items": items}


@router.post("/api/admin/knowledge/urls")
async def add_urls(request: UrlCreateRequest):
    del request.parse_now
    repo = knowledge_repository()
    items: list[dict[str, object]] = []
    seen: set[str] = set()
    for raw_url in request.urls:
        url = raw_url.strip()
        if not url or url in seen:
            continue
        seen.add(url)
        if not url.startswith(("http://", "https://")):
            raise HTTPException(status_code=400, detail=f"网址格式不支持: {url}")
        source = await asyncio.to_thread(
            repo.create_source,
            KnowledgeSourceCreate(
                source_type=SourceType.URL,
                uri=url,
                display_name=url,
                metadata={"url": url},
            ),
        )
        items.append(_source_to_dict(source))
    if not items:
        raise HTTPException(status_code=400, detail="未提供可导入的网址")
    return {"summary": _summary(items), "items": items}


@router.post("/api/admin/knowledge/sources/{source_id}/toggle")
async def toggle_source(source_id: str, request: ToggleSourceRequest):
    repo = knowledge_repository()
    try:
        source = await asyncio.to_thread(repo.set_source_enabled, source_id, request.enabled)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"item": _source_to_dict(source)}


@router.delete("/api/admin/knowledge/sources/{source_id}")
async def delete_source(source_id: str):
    repo = knowledge_repository()
    await asyncio.to_thread(repo.delete_source, source_id)
    return {"ok": True}
