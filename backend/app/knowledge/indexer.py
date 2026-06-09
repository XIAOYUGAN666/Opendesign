from __future__ import annotations

import asyncio
from collections import Counter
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
        from langchain_community.document_loaders import PyPDFLoader, WebBaseLoader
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
        if source.get("enabled") and source.get("type") in {"pdf", "url"}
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
    failed_source_ids: set[str] = set()
    for index, source in enumerate(sources):
        try:
            source_type = source["type"]
            if source_type == "pdf":
                loaded = PyPDFLoader(source["path_or_url"]).load()
                citation = Path(source["path_or_url"]).name
            else:
                loaded = WebBaseLoader(source["path_or_url"]).load()
                citation = source["path_or_url"]
        except Exception as exc:  # noqa: BLE001 - record bad source and continue.
            store.update_source_index_state(
                source["id"],
                status="failed",
                error=str(exc),
                chunk_count=0,
            )
            failed_source_ids.add(source["id"])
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
                    "source_type": source["type"],
                    "title": source["title"],
                    "category": source["category"],
                    "citation": citation,
                }
            )
        docs.extend(loaded)

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=1200,
        chunk_overlap=200,
        add_start_index=True,
    )
    splits = splitter.split_documents(docs)
    chunk_counts = Counter(split.metadata.get("source_id") for split in splits)
    indexed_source_counts: dict[str, int] = {}
    for source in sources:
        if source["id"] in failed_source_ids:
            continue
        count = chunk_counts.get(source["id"], 0)
        if count > 0:
            indexed_source_counts[source["id"]] = count
        else:
            store.update_source_index_state(
                source["id"],
                status="failed",
                error="没有可索引的文档内容",
                chunk_count=0,
            )
    if not splits:
        store.update_index_job(
            job_id,
            status="failed",
            progress=1.0,
            error="没有可索引的文档内容",
            finished=True,
        )
        return

    settings.dlubal_vectorstore_path.mkdir(parents=True, exist_ok=True)
    try:
        embeddings = OpenAIEmbeddings(model=settings.embedding_model)
        Chroma(
            persist_directory=str(settings.dlubal_vectorstore_path),
            embedding_function=embeddings,
            collection_name="dlubal_knowledge",
        ).delete_collection()
        Chroma.from_documents(
            documents=splits,
            embedding=embeddings,
            persist_directory=str(settings.dlubal_vectorstore_path),
            collection_name="dlubal_knowledge",
        )
    except Exception as exc:  # noqa: BLE001 - report vectorstore diagnostics to admin.
        for source_id in indexed_source_counts:
            store.update_source_index_state(
                source_id,
                status="failed",
                error="向量索引写入失败",
                chunk_count=0,
            )
        store.update_index_job(
            job_id,
            status="failed",
            progress=1.0,
            error=f"向量索引写入失败: {exc}",
            finished=True,
        )
        return

    for source_id, count in indexed_source_counts.items():
        store.update_source_index_state(
            source_id,
            status="indexed",
            indexed=True,
            chunk_count=count,
        )
    store.update_index_job(
        job_id,
        status="completed",
        progress=1.0,
        finished=True,
    )
