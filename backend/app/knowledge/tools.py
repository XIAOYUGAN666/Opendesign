from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from langchain_core.tools import StructuredTool

from app.knowledge.store import KnowledgeAdminStore
from app.runtime.config import AppSettings


def _format_source_hit(source: dict[str, Any], index: int) -> dict[str, Any]:
    citation = source["path_or_url"]
    if source["type"] == "pdf":
        citation = f"{Path(source['path_or_url']).name}"
    return {
        "source_id": source["id"],
        "title": source["title"],
        "type": source["type"],
        "citation": citation,
        "page": None,
        "chunk_id": f"{source['id']}:registered:{index}",
    }


def build_dlubal_knowledge_tool(settings: AppSettings):
    store = KnowledgeAdminStore(settings.admin_db_path)

    def _search_chroma(query: str, k: int) -> list[dict[str, Any]]:
        try:
            from langchain_chroma import Chroma
            from langchain_openai import OpenAIEmbeddings
        except Exception:
            return []
        if not settings.dlubal_vectorstore_path.exists():
            return []
        try:
            vectorstore = Chroma(
                persist_directory=str(settings.dlubal_vectorstore_path),
                embedding_function=OpenAIEmbeddings(model=settings.embedding_model),
                collection_name="dlubal_knowledge",
            )
            docs = vectorstore.similarity_search(query, k=k)
        except Exception:
            return []

        hits: list[dict[str, Any]] = []
        for index, doc in enumerate(docs):
            metadata = doc.metadata
            page = metadata.get("page")
            citation = str(metadata.get("citation") or metadata.get("source") or "")
            if page is not None:
                citation = f"{citation} p.{int(page) + 1}" if citation else f"p.{int(page) + 1}"
            hits.append(
                {
                    "source_id": metadata.get("source_id", ""),
                    "title": metadata.get("title", citation),
                    "type": "pdf",
                    "citation": citation,
                    "page": page,
                    "chunk_id": f"{metadata.get('source_id', 'source')}:{index}",
                    "content": doc.page_content[:1200],
                }
            )
        return hits

    def search_dlubal_knowledge(query: str, k: int = 5) -> str:
        """Search the local Dlubal knowledge base and return cited sources."""

        chroma_hits = _search_chroma(query, k)
        if chroma_hits:
            return json.dumps(
                {
                    "query": query,
                    "answer_policy": (
                        "Use these Dlubal sources and cite file/page or URL in the final answer."
                    ),
                    "hits": chroma_hits,
                },
                ensure_ascii=False,
            )

        normalized = query.strip().lower()
        sources = [item for item in store.list_sources() if item.get("enabled")]
        if normalized:
            filtered = [
                item
                for item in sources
                if normalized in item.get("title", "").lower()
                or normalized in item.get("path_or_url", "").lower()
                or normalized in item.get("category", "").lower()
            ]
            if filtered:
                sources = filtered

        hits = [_format_source_hit(source, index) for index, source in enumerate(sources[:k])]
        payload = {
            "query": query,
            "answer_policy": (
                "Use these Dlubal sources and cite file/page or URL in the final answer."
            ),
            "hits": hits,
        }
        return json.dumps(payload, ensure_ascii=False)

    return StructuredTool.from_function(
        func=search_dlubal_knowledge,
        name="search_dlubal_knowledge",
        description=(
            "Search the local Dlubal/RFEM knowledge base. Use when the current thread "
            "has enabled Dlubal knowledge and the answer needs cited Dlubal sources."
        ),
    )
