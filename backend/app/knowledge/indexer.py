from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from app.knowledge.store import KnowledgeAdminStore
from app.runtime.config import AppSettings


def _missing_dependency_message(exc: Exception) -> str:
    return (
        "Dlubal 知识库索引依赖未安装。请运行 npm run agent:deps 后重试。"
        f" 原始错误: {exc}"
    )


async def rebuild_dlubal_index(
    *,
    settings: AppSettings,
    store: KnowledgeAdminStore,
    job_id: str,
) -> None:
    await asyncio.to_thread(_rebuild_dlubal_index_sync, settings, store, job_id)


def _rebuild_dlubal_index_sync(
    settings: AppSettings,
    store: KnowledgeAdminStore,
    job_id: str,
) -> None:
    try:
        from langchain_chroma import Chroma
        from langchain_community.document_loaders import PyPDFLoader
        from langchain_openai import OpenAIEmbeddings
        from langchain_text_splitters import RecursiveCharacterTextSplitter
    except Exception as exc:  # noqa: BLE001 - preserve admin job diagnostics.
        store.update_index_job(
            job_id,
            status="failed",
            progress=0.0,
            error=_missing_dependency_message(exc),
            finished=True,
        )
        return

    sources = [
        source
        for source in store.list_sources()
        if source.get("enabled") and source.get("type") == "pdf"
    ]
    if not sources:
        store.update_index_job(
            job_id,
            status="completed",
            progress=1.0,
            finished=True,
        )
        return

    store.update_index_job(job_id, status="running", progress=0.05)
    docs: list[Any] = []
    for index, source in enumerate(sources):
        try:
            loaded = PyPDFLoader(source["path_or_url"]).load()
        except Exception as exc:  # noqa: BLE001 - record bad source and continue.
            store.update_index_job(
                job_id,
                status="running",
                progress=min(0.9, (index + 1) / max(len(sources), 1)),
                error=f"{Path(source['path_or_url']).name}: {exc}",
            )
            continue

        for doc in loaded:
            doc.metadata.update(
                {
                    "source_id": source["id"],
                    "title": source["title"],
                    "category": source["category"],
                    "citation": Path(source["path_or_url"]).name,
                }
            )
        docs.extend(loaded)

    splitter = RecursiveCharacterTextSplitter(chunk_size=1200, chunk_overlap=200)
    splits = splitter.split_documents(docs)
    settings.dlubal_vectorstore_path.mkdir(parents=True, exist_ok=True)
    Chroma.from_documents(
        documents=splits,
        embedding=OpenAIEmbeddings(model=settings.embedding_model),
        persist_directory=str(settings.dlubal_vectorstore_path),
        collection_name="dlubal_knowledge",
    )
    store.update_index_job(
        job_id,
        status="completed",
        progress=1.0,
        finished=True,
    )
