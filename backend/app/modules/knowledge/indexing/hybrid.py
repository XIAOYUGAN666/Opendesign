from __future__ import annotations

from typing import Protocol

from app.modules.knowledge.indexing.fts import search_keyword_index
from app.modules.knowledge.models import RetrievalHit, RetrievalResult
from app.modules.knowledge.retrieval.citations import format_citation
from app.modules.knowledge.storage.repository import KnowledgeRepository


class VectorIndexProtocol(Protocol):
    def search(self, query: str, *, k: int) -> list[dict[str, float | str]]:
        pass


class HybridRetriever:
    def __init__(self, repo: KnowledgeRepository, vector_index: VectorIndexProtocol) -> None:
        self.repo = repo
        self.vector_index = vector_index

    def search(
        self,
        query: str,
        *,
        top_k: int,
        vector_weight: float,
        similarity_threshold: float,
        source_ids: list[str] | None = None,
    ) -> RetrievalResult:
        fetch_k = max(top_k * 2, top_k, 1)
        keyword_hits = search_keyword_index(self.repo, query, limit=fetch_k)
        vector_hits = self.vector_index.search(query, k=fetch_k)

        keyword_scores = {hit.chunk_id: self._clamp_score(hit.keyword_score) for hit in keyword_hits}
        vector_scores = {
            str(hit["chunk_id"]): self._vector_score(hit)
            for hit in vector_hits
            if hit.get("chunk_id")
        }
        ordered_ids = list(dict.fromkeys([*keyword_scores.keys(), *vector_scores.keys()]))
        chunks = self.repo.get_chunks_by_ids(ordered_ids)
        allowed_source_ids = set(source_ids or [])
        hits: list[RetrievalHit] = []
        bounded_vector_weight = min(1.0, max(0.0, vector_weight))
        for chunk in chunks:
            if allowed_source_ids and chunk.source_id not in allowed_source_ids:
                continue
            keyword_score = keyword_scores.get(chunk.id, 0.0)
            vector_score = vector_scores.get(chunk.id, 0.0)
            combined_score = (
                keyword_score * (1.0 - bounded_vector_weight)
                + vector_score * bounded_vector_weight
            )
            if combined_score < similarity_threshold:
                continue
            hits.append(
                RetrievalHit(
                    chunk_id=chunk.id,
                    source_id=chunk.source_id,
                    document_id=chunk.document_id,
                    content=chunk.content,
                    citation=format_citation(chunk),
                    keyword_score=keyword_score,
                    vector_score=vector_score,
                    combined_score=combined_score,
                    metadata=chunk.metadata,
                )
            )
        hits.sort(key=lambda hit: hit.combined_score, reverse=True)
        return RetrievalResult(query=query, hits=hits[:top_k])

    def _vector_score(self, hit: dict[str, float | str]) -> float:
        if "vector_score" in hit:
            return self._clamp_score(float(hit["vector_score"]))
        if "distance" in hit:
            return self._clamp_score(1.0 - float(hit["distance"]))
        return 0.0

    def _clamp_score(self, value: float) -> float:
        return min(1.0, max(0.0, value))
