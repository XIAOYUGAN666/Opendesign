from __future__ import annotations

import re
from dataclasses import dataclass
from uuid import UUID

from pydantic import Field

from src.modules.knowledge.ingestion.compilation.contracts import CompilationSource, Contract
from src.modules.knowledge.ingestion.stages.chunk import KnowledgeChunk

_WHITESPACE = re.compile(r"\s+|\S+")


class DraftAnchor(Contract):
    chunk_id: UUID
    quote: str | None = Field(default=None, max_length=3000, repr=False)
    start: int | None = Field(default=None, ge=0)


@dataclass(frozen=True, slots=True)
class SourceScope:
    knowledge_base_id: UUID
    document_id: UUID
    source_revision_id: UUID
    canonical_revision_id: UUID

    def anchor(self, block: KnowledgeChunk, draft: DraftAnchor | None = None) -> CompilationSource:
        quote, start, end = None, None, None
        if draft is not None and draft.quote:
            match = exact_match(block.content, draft.quote, preferred_start=draft.start)
            if match:
                start, end = match
                quote = block.content[start:end]
        return CompilationSource(
            knowledge_base_id=self.knowledge_base_id,
            document_id=self.document_id,
            source_revision_id=self.source_revision_id,
            canonical_revision_id=self.canonical_revision_id,
            chunk_id=block.chunk_id,
            locations=block.source_locations,
            start=start,
            end=end,
            quote=quote,
        )


def exact_match(
    text: str, quote: str, *, preferred_start: int | None = None
) -> tuple[int, int] | None:
    clean_quote = " ".join(quote.split())
    if not clean_quote:
        return None
    parts: list[str] = []
    positions: list[tuple[int, int]] = []
    for run in _WHITESPACE.finditer(text):
        if run.group()[0].isspace():
            parts.append(" ")
            positions.append(run.span())
        else:
            parts.append(run.group())
            positions.extend((i, i + 1) for i in range(run.start(), run.end()))
    normalized = "".join(parts)
    matches: list[tuple[int, int]] = []
    position = normalized.find(clean_quote)
    while position >= 0:
        match = (positions[position][0], positions[position + len(clean_quote) - 1][1])
        if preferred_start == match[0]:
            return match
        matches.append(match)
        if len(matches) > 1 and preferred_start is None:
            return None
        position = normalized.find(clean_quote, position + 1)
    return matches[0] if len(matches) == 1 else None
