from __future__ import annotations

from app.modules.knowledge.models import KnowledgeChunkRecord


def format_citation(hit: KnowledgeChunkRecord) -> str:
    if hit.metadata.get("page") is not None:
        page_number = int(hit.metadata["page"]) + 1
        file_name = hit.metadata.get("file_name") or hit.source_id
        return f"{file_name} p.{page_number}"
    return str(hit.metadata.get("source_uri") or hit.metadata.get("url") or hit.source_id)
