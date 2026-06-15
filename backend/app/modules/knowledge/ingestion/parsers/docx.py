from __future__ import annotations

from pathlib import Path

from docx import Document as DocxDocument
from langchain_core.documents import Document

from app.modules.knowledge.ingestion.parsers.base import merge_metadata


class DocxParser:
    def parse(self, source: str | Path, *, metadata: dict[str, object]) -> list[Document]:
        path = Path(source)
        docx = DocxDocument(str(path))
        paragraphs = [paragraph.text.strip() for paragraph in docx.paragraphs]
        text = "\n".join(paragraph for paragraph in paragraphs if paragraph)
        return [
            Document(
                page_content=text,
                metadata=merge_metadata(metadata, source=path, title=path.stem),
            )
        ]
