from __future__ import annotations

from pathlib import Path

from langchain_core.documents import Document

from app.modules.knowledge.ingestion.parsers.base import merge_metadata


class PdfParser:
    def parse(self, source: str | Path, *, metadata: dict[str, object]) -> list[Document]:
        from langchain_community.document_loaders import PyPDFLoader

        path = Path(source)
        docs = PyPDFLoader(str(path)).load()
        base = merge_metadata(metadata, source=path, title=path.stem)
        parsed: list[Document] = []
        for doc in docs:
            merged = dict(base)
            merged.update(doc.metadata)
            merged.setdefault("file_name", path.name)
            merged.setdefault("source_uri", str(path))
            parsed.append(Document(page_content=doc.page_content, metadata=merged))
        return parsed
