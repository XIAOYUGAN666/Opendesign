from __future__ import annotations

from app.modules.knowledge.models import FtsHit
from app.modules.knowledge.storage.repository import KnowledgeRepository


def search_keyword_index(repo: KnowledgeRepository, query: str, *, limit: int) -> list[FtsHit]:
    return repo.search_fts(query, limit=limit)
