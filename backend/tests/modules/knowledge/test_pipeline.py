from pathlib import Path

from app.modules.knowledge.ingestion.pipeline import KnowledgeIngestionPipeline
from app.modules.knowledge.models import KnowledgeSourceCreate, SourceType
from app.modules.knowledge.storage.repository import KnowledgeRepository


class FakeVectorIndex:
    def __init__(self):
        self.upserted = []
        self.deleted_ids = []

    def upsert_chunks(self, chunks):
        self.upserted = list(chunks)

    def delete_chunks(self, chunk_ids):
        self.deleted_ids.extend(chunk_ids)


def test_pipeline_parses_splits_and_persists_chunks(tmp_path: Path):
    repo = KnowledgeRepository(tmp_path / "knowledge.sqlite")
    vector_index = FakeVectorIndex()
    md = tmp_path / "guide.md"
    md.write_text(
        "OpenDesign 知识库\n\n混合检索可以结合关键词和向量。",
        encoding="utf-8",
    )
    source = repo.create_source(
        KnowledgeSourceCreate(
            source_type=SourceType.FILE,
            uri=str(md),
            display_name="guide.md",
        )
    )
    previous_document = repo.upsert_document(
        source_id=source.id,
        uri=source.uri,
        file_name="guide.md",
        mime_type="text/markdown",
        content_hash="old-document",
        size_bytes=10,
        metadata={},
    )
    previous_chunk = repo.replace_document_chunks(
        document_id=previous_document.id,
        source_id=source.id,
        chunks=[
            {
                "chunk_index": 0,
                "content": "旧分块",
                "content_hash": "old-chunk",
                "metadata": {},
            }
        ],
    )[0]

    result = KnowledgeIngestionPipeline(repo, vector_index).parse_source(source.id)

    assert result.chunk_count >= 1
    stored_chunks = repo.list_chunks(source.id)
    assert vector_index.deleted_ids == [previous_chunk.id]
    assert [chunk.id for chunk in vector_index.upserted] == [
        chunk.id for chunk in stored_chunks
    ]
    assert stored_chunks[0].metadata["source_id"] == source.id
    assert "混合检索" in stored_chunks[0].content
