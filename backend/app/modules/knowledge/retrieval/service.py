from __future__ import annotations

from dataclasses import asdict
from typing import Any

from app.modules.knowledge.indexing.hybrid import HybridRetriever
from app.modules.knowledge.indexing.vector import ChromaVectorIndex
from app.modules.knowledge.models import RetrievalResult
from app.modules.knowledge.storage.repository import KnowledgeRepository
from app.platform.config import AppSettings, SETTINGS


def retrieval_result_to_dict(result: RetrievalResult) -> dict[str, Any]:
    return {"query": result.query, "hits": [asdict(hit) for hit in result.hits]}


def run_retrieval_test(
    query: str,
    *,
    top_k: int | None = None,
    vector_weight: float | None = None,
    similarity_threshold: float | None = None,
    source_ids: list[str] | None = None,
    settings: AppSettings | None = None,
) -> RetrievalResult:
    active_settings = settings or SETTINGS
    repo = KnowledgeRepository(active_settings.admin_db_path)
    config = repo.get_config()
    retriever = HybridRetriever(
        repo,
        ChromaVectorIndex(
            active_settings.knowledge_vectorstore_path,
            active_settings.knowledge_embedding_model,
        ),
    )
    return retriever.search(
        query,
        top_k=top_k or config.top_k,
        vector_weight=vector_weight if vector_weight is not None else config.vector_weight,
        similarity_threshold=(
            similarity_threshold
            if similarity_threshold is not None
            else config.similarity_threshold
        ),
        source_ids=source_ids,
    )
