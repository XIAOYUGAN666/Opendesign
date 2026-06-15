from __future__ import annotations

from app.modules.knowledge.models import RetrievalResult


def has_enough_context(result: RetrievalResult) -> bool:
    return bool(result.hits)
