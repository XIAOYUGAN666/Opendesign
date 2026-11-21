from __future__ import annotations

import json
from collections.abc import Iterator
from uuid import uuid5

from src.modules.knowledge.ingestion.compilation.contracts import (
    CompilationRecord,
    CompilationSource,
)
from src.modules.knowledge.ingestion.compilation.evidence import SourceScope
from src.modules.knowledge.ingestion.stages.chunk import KnowledgeChunk


def document_outline(
    scope: SourceScope,
    chunks: tuple[KnowledgeChunk, ...],
) -> tuple[CompilationRecord, ...]:
    # Retain the hierarchy of contiguous occurrences, including repeated titles.
    def sections(
        siblings: tuple[KnowledgeChunk, ...], depth: int, parent: CompilationRecord | None
    ) -> Iterator[CompilationRecord]:
        cursor = 0
        while cursor < len(siblings):
            chunk = siblings[cursor]
            heading = chunk.section_path[depth] if depth < len(chunk.section_path) else None
            end = cursor + 1
            while end < len(siblings):
                candidate = siblings[end].section_path
                if (candidate[depth] if len(candidate) > depth else None) != heading:
                    break
                end += 1
            partition = siblings[cursor:end]
            cursor = end
            if heading is None and parent is not None:
                continue
            title = (heading or "正文")[:400]
            key = f"{depth}/{chunk.chunk_id}"
            locations: tuple[CompilationSource, ...] = tuple(
                scope.anchor(item) for item in partition
            )
            record = CompilationRecord(
                id=uuid5(scope.canonical_revision_id, f"page_index/{key}"),
                role="section",
                key=key,
                title=title,
                text="\n".join(item.content[:350] for item in partition[:8]),
                ordinal=chunk.ordinal,
                parent_id=parent.id if parent else None,
                sources=locations,
                category=json.dumps(chunk.section_path[: depth + 1], ensure_ascii=False)[:160],
            )
            yield record
            if heading is not None:
                yield from sections(partition, depth + 1, record)

    return tuple(sections(chunks, 0, None))
