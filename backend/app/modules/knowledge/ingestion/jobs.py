from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Protocol

from app.modules.knowledge.ingestion.pipeline import KnowledgeIngestionPipeline
from app.modules.knowledge.storage.repository import KnowledgeRepository


class VectorIndexWriter(Protocol):
    def upsert_chunks(self, chunks) -> None:
        pass

    def delete_chunks(self, chunk_ids: list[str]) -> None:
        pass


async def parse_source_job(
    repo: KnowledgeRepository,
    source_id: str,
    job_id: str | None = None,
    vector_index_factory: Callable[[], VectorIndexWriter] | None = None,
) -> None:
    if job_id:
        await asyncio.to_thread(repo.update_job, job_id, status="running", progress=0.1)
    try:
        if vector_index_factory is None:
            raise RuntimeError("知识库解析任务缺少向量索引")
        vector_index = await asyncio.to_thread(vector_index_factory)
        await asyncio.to_thread(
            KnowledgeIngestionPipeline(repo, vector_index).parse_source,
            source_id,
        )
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
        return
    if job_id:
        await asyncio.to_thread(
            repo.update_job,
            job_id,
            status="completed",
            progress=1.0,
            finished=True,
        )
