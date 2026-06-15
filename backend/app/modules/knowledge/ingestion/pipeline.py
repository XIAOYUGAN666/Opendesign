from __future__ import annotations

import hashlib
import mimetypes
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from langchain_core.documents import Document

from app.modules.knowledge.ingestion.parsers import (
    DocxParser,
    MarkdownParser,
    PdfParser,
    TextParser,
    UrlParser,
)
from app.modules.knowledge.ingestion.splitters import split_documents
from app.modules.knowledge.models import KnowledgeChunkRecord, SourceStatus, SourceType
from app.modules.knowledge.storage.repository import KnowledgeRepository


@dataclass(slots=True)
class ParseResult:
    source_id: str
    document_count: int
    chunk_count: int


class VectorIndexWriter(Protocol):
    def upsert_chunks(self, chunks: Sequence[KnowledgeChunkRecord]) -> None:
        pass

    def delete_chunks(self, chunk_ids: list[str]) -> None:
        pass


class KnowledgeIngestionPipeline:
    def __init__(
        self,
        repo: KnowledgeRepository,
        vector_index: VectorIndexWriter,
    ) -> None:
        self.repo = repo
        self.vector_index = vector_index

    def parse_source(self, source_id: str) -> ParseResult:
        source = self.repo.get_source(source_id)
        self.repo.update_source_status(source_id, status=SourceStatus.PARSING)
        try:
            parser = self._parser_for(source.source_type, source.uri)
            metadata = {
                "source_id": source.id,
                "source_type": str(source.source_type),
                "source_uri": source.uri,
                **source.metadata,
            }
            file_name, mime_type, size_bytes, content_hash = self._document_facts(source)
            document = self.repo.upsert_document(
                source_id=source.id,
                uri=source.uri,
                file_name=file_name,
                mime_type=mime_type,
                content_hash=content_hash,
                size_bytes=size_bytes,
                metadata=metadata,
            )
            docs = parser.parse(
                source.uri,
                metadata={**metadata, "document_id": document.id},
            )
            chunks = split_documents(docs, self.repo.get_config())
            previous_chunks = self.repo.list_chunks(source.id)
            self.vector_index.delete_chunks([chunk.id for chunk in previous_chunks])
            stored = self.repo.replace_document_chunks(
                document_id=document.id,
                source_id=source.id,
                chunks=self._chunks_to_rows(chunks),
            )
            self.vector_index.upsert_chunks(stored)
            self.repo.update_source_status(source.id, status=SourceStatus.INDEXED)
            return ParseResult(
                source_id=source.id,
                document_count=len(docs),
                chunk_count=len(stored),
            )
        except Exception as exc:
            self.repo.update_source_status(
                source_id,
                status=SourceStatus.FAILED,
                error_message="解析失败",
                error_detail=str(exc),
            )
            raise

    def _parser_for(self, source_type: SourceType, uri: str):
        if source_type == SourceType.URL:
            return UrlParser()
        suffix = Path(uri).suffix.lower()
        if suffix == ".pdf":
            return PdfParser()
        if suffix == ".docx":
            return DocxParser()
        if suffix == ".md":
            return MarkdownParser()
        if suffix == ".txt":
            return TextParser()
        raise ValueError(f"不支持解析的知识库来源: {uri}")

    def _document_facts(self, source) -> tuple[str, str, int | None, str]:
        if source.source_type == SourceType.URL:
            content_hash = source.content_hash or hashlib.sha256(
                source.uri.encode("utf-8")
            ).hexdigest()
            return source.display_name, "text/html", source.size_bytes, content_hash
        path = Path(source.uri)
        data = path.read_bytes()
        content_hash = source.content_hash or hashlib.sha256(data).hexdigest()
        mime_type = source.metadata.get("mime_type")
        if not isinstance(mime_type, str) or not mime_type:
            mime_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        return path.name, mime_type, len(data), content_hash

    def _chunks_to_rows(self, chunks: list[Document]) -> list[dict[str, object]]:
        rows: list[dict[str, object]] = []
        for index, chunk in enumerate(chunks):
            content = chunk.page_content
            rows.append(
                {
                    "chunk_index": index,
                    "content": content,
                    "content_hash": hashlib.sha256(content.encode("utf-8")).hexdigest(),
                    "metadata": dict(chunk.metadata),
                }
            )
        return rows
