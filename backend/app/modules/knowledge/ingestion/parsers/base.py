from __future__ import annotations

from pathlib import Path
from typing import Protocol

from langchain_core.documents import Document


class KnowledgeParser(Protocol):
    def parse(self, source: str | Path, *, metadata: dict[str, object]) -> list[Document]:
        pass


def merge_metadata(
    metadata: dict[str, object],
    *,
    source: str | Path,
    title: str | None = None,
) -> dict[str, object]:
    source_text = str(source)
    merged = dict(metadata)
    if isinstance(source, Path):
        merged.setdefault("file_name", source.name)
    merged.setdefault("source_uri", source_text)
    if title:
        merged["title"] = title
    return merged
