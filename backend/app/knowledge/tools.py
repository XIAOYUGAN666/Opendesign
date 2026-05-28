from __future__ import annotations

import json
from typing import Any

from langchain_core.tools import StructuredTool

from app.knowledge.store import KnowledgeAdminStore
from app.runtime.config import AppSettings


ANSWER_POLICY = (
    "Use only the returned Dlubal knowledge hits as answer evidence. Cite hit "
    "citations when hits are present. If there are no hits or no evidence "
    "supports the answer, refuse unsupported answers."
)
NO_INDEX_ERROR = "未找到可用的 Dlubal 知识索引，请先构建 Chroma 向量索引。"
ADMIN_NOT_READY_ERROR = (
    "Dlubal 知识索引未就绪，当前管理状态：{status}。请先完成索引构建。"
)
MAX_VECTOR_DISTANCE = 1.0


def _payload(
    *,
    status: str,
    query: str,
    hits: list[dict[str, Any]] | None = None,
    error: str | None = None,
) -> str:
    return json.dumps(
        {
            "status": status,
            "query": query,
            "hits": hits or [],
            "error": error,
            "answer_policy": ANSWER_POLICY,
        },
        ensure_ascii=False,
    )


def _citation_for(metadata: dict[str, Any]) -> str:
    citation = str(
        metadata.get("citation")
        or metadata.get("source")
        or metadata.get("path_or_url")
        or ""
    )
    page = metadata.get("page")
    if page is None:
        return citation

    try:
        page_label = f"p.{int(page) + 1}"
    except (TypeError, ValueError):
        return citation

    return f"{citation} {page_label}" if citation else page_label


def _hit_from_doc(doc: Any, *, rank: int, score: Any = None) -> dict[str, Any]:
    metadata = doc.metadata or {}
    page = metadata.get("page")
    source_id = str(metadata.get("source_id") or metadata.get("source") or "")
    start_index = metadata.get("start_index")
    chunk_id = metadata.get("chunk_id")
    if not chunk_id:
        chunk_id = (
            f"{source_id or 'source'}:{page}:"
            f"{start_index if start_index is not None else rank}"
        )

    return {
        "source_id": source_id,
        "title": metadata.get("title") or _citation_for(metadata) or source_id,
        "type": metadata.get("source_type") or metadata.get("type") or "unknown",
        "citation": _citation_for(metadata),
        "page": page,
        "rank": rank,
        "score": float(score) if score is not None else None,
        "chunk_id": str(chunk_id),
        "content": str(doc.page_content or "").strip(),
    }


def _is_score_within_threshold(score: Any) -> bool:
    if score is None:
        return True
    try:
        return float(score) <= MAX_VECTOR_DISTANCE
    except (TypeError, ValueError):
        return True


def _is_missing_index_error(exc: Exception) -> bool:
    message = str(exc).lower()
    return (
        (
            "collection" in message
            and ("does not exist" in message or "not found" in message)
        )
        or "no such collection" in message
        or "no such table" in message
        or "chroma.sqlite3" in message
    )


def build_dlubal_knowledge_tool(settings: AppSettings):
    def _search_chroma(query: str, k: int) -> list[tuple[Any, Any]]:
        from langchain_chroma import Chroma
        from langchain_openai import OpenAIEmbeddings

        embeddings = OpenAIEmbeddings(model=settings.embedding_model)
        chroma_kwargs = {
            "persist_directory": str(settings.dlubal_vectorstore_path),
            "embedding_function": embeddings,
            "collection_name": "dlubal_knowledge",
        }
        try:
            vectorstore = Chroma(
                **chroma_kwargs,
                create_collection_if_not_exists=False,
            )
        except TypeError as exc:
            if "create_collection_if_not_exists" not in str(exc):
                raise
            vectorstore = Chroma(**chroma_kwargs)

        try:
            return vectorstore.similarity_search_with_score(query, k=k)
        except (AttributeError, NotImplementedError):
            docs = vectorstore.similarity_search(query, k=k)
            return [(doc, None) for doc in docs]

    def search_dlubal_knowledge(query: str, k: int = 5) -> str:
        """Search the local Dlubal knowledge base and return cited sources."""

        try:
            admin_status = KnowledgeAdminStore(
                settings.admin_db_path
            ).get_knowledge_status()
        except Exception as exc:
            return _payload(
                status="error",
                query=query,
                error=f"检查 Dlubal 知识索引状态失败：{str(exc)[:200]}",
            )

        status = str(admin_status.get("status") or "unknown")
        if status != "ready":
            return _payload(
                status="no_index",
                query=query,
                error=ADMIN_NOT_READY_ERROR.format(status=status),
            )

        chroma_db_path = settings.dlubal_vectorstore_path / "chroma.sqlite3"
        if not settings.dlubal_vectorstore_path.is_dir() or not chroma_db_path.is_file():
            return _payload(
                status="no_index",
                query=query,
                error=NO_INDEX_ERROR,
            )

        try:
            results = _search_chroma(query, k)
            hits: list[dict[str, Any]] = []
            for doc, score in results:
                if not _is_score_within_threshold(score):
                    continue
                content = str(doc.page_content or "").strip()
                if not content:
                    continue
                hits.append(_hit_from_doc(doc, rank=len(hits) + 1, score=score))
        except Exception as exc:
            if _is_missing_index_error(exc):
                return _payload(status="no_index", query=query, error=NO_INDEX_ERROR)
            return _payload(
                status="error",
                query=query,
                error=f"检索 Dlubal 知识失败：{str(exc)[:200]}",
            )

        if not hits:
            return _payload(
                status="no_hits",
                query=query,
                error="未找到相关性足够的 Dlubal 知识片段，或现有片段相关性不足。",
            )

        return _payload(status="ready", query=query, hits=hits)

    return StructuredTool.from_function(
        func=search_dlubal_knowledge,
        name="search_dlubal_knowledge",
        description=(
            "Search the local Dlubal/RFEM knowledge base. Use when the current thread "
            "has enabled Dlubal knowledge and the answer needs cited Dlubal sources."
        ),
    )
