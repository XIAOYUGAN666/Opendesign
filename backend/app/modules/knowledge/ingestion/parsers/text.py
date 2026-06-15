from __future__ import annotations

from pathlib import Path

from langchain_core.documents import Document

from app.modules.knowledge.ingestion.parsers.base import merge_metadata


class TextParser:
    def parse(self, source: str | Path, *, metadata: dict[str, object]) -> list[Document]:
        path = Path(source)
        text = path.read_text(encoding="utf-8")
        return [
            Document(
                page_content=text,
                metadata=merge_metadata(metadata, source=path, title=path.stem),
            )
        ]
