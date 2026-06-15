from __future__ import annotations

import asyncio
from collections import Counter
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, UploadFile

from app.modules.knowledge.api.schemas import (
    DirectoryCreateRequest,
    ImportPathsRequest,
    KnowledgeConfigRequest,
    RetrievalTestRequest,
    ToggleSourceRequest,
    UrlCreateRequest,
)
from app.modules.knowledge.ingestion.jobs import parse_source_job
from app.modules.knowledge.indexing.vector import ChromaVectorIndex
from app.modules.knowledge.models import (
    KnowledgeConfig,
    KnowledgeSourceCreate,
    SourceStatus,
    SourceType,
)
from app.modules.knowledge.retrieval import service as retrieval_service
from app.modules.knowledge.storage.files import KnowledgeFileStorage, StoredKnowledgeFile
from app.modules.knowledge.storage.repository import KnowledgeRepository
from app.platform.config import SETTINGS

router = APIRouter()


def knowledge_repository() -> KnowledgeRepository:
    return KnowledgeRepository(SETTINGS.admin_db_path)


def file_storage() -> KnowledgeFileStorage:
    return KnowledgeFileStorage(SETTINGS.knowledge_storage_root)


def knowledge_vector_index() -> ChromaVectorIndex:
    return ChromaVectorIndex(
        SETTINGS.knowledge_vectorstore_path,
        SETTINGS.knowledge_embedding_model,
    )


def _source_to_dict(source) -> dict[str, object]:
    return source.to_dict()


def _job_to_dict(job) -> dict[str, object]:
    return job.to_dict()


def _chunk_to_dict(chunk) -> dict[str, object]:
    return chunk.to_dict()


def _config_to_dict(config: KnowledgeConfig) -> dict[str, object]:
    return {
        "chunk_size": config.chunk_size,
        "chunk_overlap": config.chunk_overlap,
        "similarity_threshold": config.similarity_threshold,
        "vector_weight": config.vector_weight,
        "top_k": config.top_k,
    }


def run_retrieval_test(
    query: str,
    *,
    top_k: int | None,
    vector_weight: float | None,
    similarity_threshold: float | None,
    source_ids: list[str] | None = None,
):
    return retrieval_service.run_retrieval_test(
        query,
        top_k=top_k,
        vector_weight=vector_weight,
        similarity_threshold=similarity_threshold,
        source_ids=source_ids,
        settings=SETTINGS,
    )


def _retrieval_to_dict(result) -> dict[str, object]:
    if isinstance(result, dict):
        return result
    return retrieval_service.retrieval_result_to_dict(result)


def _summary(items: list[dict[str, object]]) -> dict[str, int]:
    counts = Counter(str(item.get("source_type") or "") for item in items)
    return {
        "file": counts.get(SourceType.FILE.value, 0),
        "directory": counts.get(SourceType.DIRECTORY.value, 0),
        "url": counts.get(SourceType.URL.value, 0),
    }


def _knowledge_status(repo: KnowledgeRepository) -> dict[str, object]:
    sources = repo.list_sources()
    jobs = repo.list_jobs()
    enabled_sources = [source for source in sources if source.enabled]
    indexed_sources = [
        source for source in enabled_sources if source.status == SourceStatus.INDEXED
    ]
    chunk_count = sum(len(repo.list_chunks(source.id)) for source in indexed_sources)
    latest_job = jobs[0] if jobs else None
    if latest_job and latest_job.status in {"queued", "running"}:
        status = "indexing"
    elif latest_job and latest_job.status == "failed":
        status = "error"
    elif any(source.status == SourceStatus.FAILED for source in enabled_sources):
        status = "error"
    elif indexed_sources and chunk_count > 0:
        status = "ready"
    elif enabled_sources:
        status = "stale"
    else:
        status = "no_index"
    last_indexed_at = max(
        (source.updated_at for source in indexed_sources),
        default=None,
    )
    error = (
        latest_job.error_message
        if latest_job and latest_job.status == "failed"
        else next(
            (
                source.error_message
                for source in enabled_sources
                if source.status == SourceStatus.FAILED and source.error_message
            ),
            None,
        )
    )
    return {
        "status": status,
        "enabled_source_count": len(enabled_sources),
        "indexed_source_count": len(indexed_sources),
        "chunk_count": chunk_count,
        "last_indexed_at": last_indexed_at,
        "latest_job": _job_to_dict(latest_job) if latest_job else None,
        "error": error,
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


def _queue_parse_jobs(
    background_tasks: BackgroundTasks,
    repo: KnowledgeRepository,
    items: list[dict[str, object]],
) -> list[dict[str, object]]:
    jobs: list[dict[str, object]] = []
    for item in items:
        source_id = str(item["id"])
        job = repo.create_job(source_id, "parse")
        background_tasks.add_task(
            parse_source_job,
            repo,
            source_id,
            job.id,
            knowledge_vector_index,
        )
        jobs.append(_job_to_dict(job))
    return jobs


@router.get("/api/admin/knowledge/sources")
async def list_sources():
    repo = knowledge_repository()
    sources = await asyncio.to_thread(repo.list_sources)
    return {"items": [_source_to_dict(source) for source in sources]}


@router.get("/api/admin/knowledge/status")
async def get_status():
    repo = knowledge_repository()
    return await asyncio.to_thread(_knowledge_status, repo)


@router.get("/api/admin/knowledge/jobs")
async def list_jobs():
    repo = knowledge_repository()
    jobs = await asyncio.to_thread(repo.list_jobs)
    return {"items": [_job_to_dict(job) for job in jobs]}


@router.get("/api/admin/knowledge/logs")
async def list_logs():
    repo = knowledge_repository()
    jobs = await asyncio.to_thread(repo.list_jobs)
    return {"items": [_job_to_dict(job) for job in jobs]}


@router.get("/api/admin/knowledge/config")
async def get_config():
    repo = knowledge_repository()
    config = await asyncio.to_thread(repo.get_config)
    return _config_to_dict(config)


@router.put("/api/admin/knowledge/config")
async def save_config(request: KnowledgeConfigRequest):
    repo = knowledge_repository()
    config = await asyncio.to_thread(
        repo.save_config,
        KnowledgeConfig(
            chunk_size=request.chunk_size,
            chunk_overlap=request.chunk_overlap,
            similarity_threshold=request.similarity_threshold,
            vector_weight=request.vector_weight,
            top_k=request.top_k,
        ),
    )
    return _config_to_dict(config)


@router.post("/api/admin/knowledge/files/upload")
async def upload_files(
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),
    parse_now: bool = Form(False),
):
    repo = knowledge_repository()
    storage = file_storage()
    items: list[dict[str, object]] = []
    for upload in files:
        try:
            stored = await storage.save_upload(upload)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        items.append(await asyncio.to_thread(_create_file_source, repo, stored))
    jobs = _queue_parse_jobs(background_tasks, repo, items) if parse_now else []
    return {"summary": _summary(items), "items": items, "jobs": jobs}


@router.post("/api/admin/knowledge/files/import-paths")
async def import_file_paths(request: ImportPathsRequest, background_tasks: BackgroundTasks):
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
    jobs = _queue_parse_jobs(background_tasks, repo, items) if request.parse_now else []
    return {"summary": _summary(items), "items": items, "jobs": jobs}


@router.post("/api/admin/knowledge/directories")
async def add_directory(request: DirectoryCreateRequest, background_tasks: BackgroundTasks):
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
    file_items = [item for item in items if item.get("source_type") == SourceType.FILE.value]
    jobs = _queue_parse_jobs(background_tasks, repo, file_items) if request.parse_now else []
    return {"summary": _summary(items), "items": items, "jobs": jobs}


@router.post("/api/admin/knowledge/urls")
async def add_urls(request: UrlCreateRequest, background_tasks: BackgroundTasks):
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
    jobs = _queue_parse_jobs(background_tasks, repo, items) if request.parse_now else []
    return {"summary": _summary(items), "items": items, "jobs": jobs}


@router.post("/api/admin/knowledge/sources/{source_id}/parse")
async def parse_source(source_id: str, background_tasks: BackgroundTasks):
    repo = knowledge_repository()
    try:
        await asyncio.to_thread(repo.get_source, source_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    job = await asyncio.to_thread(repo.create_job, source_id, "parse")
    background_tasks.add_task(
        parse_source_job,
        repo,
        source_id,
        job.id,
        knowledge_vector_index,
    )
    return {"job": _job_to_dict(job)}


@router.post("/api/admin/knowledge/retrieval-test")
async def retrieval_test(request: RetrievalTestRequest):
    result = await asyncio.to_thread(
        run_retrieval_test,
        request.query,
        top_k=request.top_k,
        vector_weight=request.vector_weight,
        similarity_threshold=request.similarity_threshold,
        source_ids=request.source_ids,
    )
    return _retrieval_to_dict(result)


@router.get("/api/admin/knowledge/sources/{source_id}/chunks")
async def list_source_chunks(source_id: str):
    repo = knowledge_repository()
    chunks = await asyncio.to_thread(repo.list_chunks, source_id)
    return {"items": [_chunk_to_dict(chunk) for chunk in chunks]}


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
    chunks = await asyncio.to_thread(repo.list_chunks, source_id)
    await asyncio.to_thread(
        knowledge_vector_index().delete_chunks,
        [chunk.id for chunk in chunks],
    )
    await asyncio.to_thread(repo.delete_source, source_id)
    return {"ok": True}
