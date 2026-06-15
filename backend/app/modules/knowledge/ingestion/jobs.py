from __future__ import annotations

import asyncio

from app.modules.knowledge.ingestion.pipeline import KnowledgeIngestionPipeline
from app.modules.knowledge.storage.repository import KnowledgeRepository


async def parse_source_job(
    repo: KnowledgeRepository,
    source_id: str,
    job_id: str | None = None,
) -> None:
    if job_id:
        await asyncio.to_thread(repo.update_job, job_id, status="running", progress=0.1)
    try:
        result = await asyncio.to_thread(KnowledgeIngestionPipeline(repo).parse_source, source_id)
    except Exception as exc:
        if job_id:
            await asyncio.to_thread(
                repo.update_job,
                job_id,
                status="failed",
                progress=1.0,
                error_message="解析失败",
                error_detail=str(exc),
                finished=True,
            )
        raise
    if job_id:
        await asyncio.to_thread(
            repo.update_job,
            job_id,
            status="completed",
            progress=1.0,
            finished=True,
        )
