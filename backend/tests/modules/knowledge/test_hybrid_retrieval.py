from pathlib import Path

from app.modules.knowledge.indexing.hybrid import HybridRetriever
from app.modules.knowledge.models import KnowledgeSourceCreate, SourceType
from app.modules.knowledge.storage.repository import KnowledgeRepository


class FakeVectorIndex:
    def search(self, query: str, *, k: int):
        return [
            {"chunk_id": "chunk-b", "vector_score": 0.9},
            {"chunk_id": "chunk-a", "vector_score": 0.4},
        ]

    def upsert_chunks(self, chunks):
        self.last_chunks = list(chunks)


def test_hybrid_retriever_combines_keyword_and_vector_scores(tmp_path: Path):
    repo = KnowledgeRepository(tmp_path / "knowledge.sqlite")
    source = repo.create_source(
        KnowledgeSourceCreate(
            source_type=SourceType.FILE,
            uri="file:///a.md",
            display_name="a.md",
        )
    )
    doc = repo.upsert_document(
        source_id=source.id,
        uri="file:///a.md",
        file_name="a.md",
        mime_type="text/markdown",
        content_hash="doc-hash",
        size_bytes=100,
        metadata={},
    )
    chunks = repo.replace_document_chunks(
        document_id=doc.id,
        source_id=source.id,
        chunks=[
            {
                "chunk_index": 0,
                "content": "关键词 检索",
                "content_hash": "a",
                "metadata": {"title": "A", "source_uri": "file:///a.md"},
            },
            {
                "chunk_index": 1,
                "content": "向量 语义",
                "content_hash": "b",
                "metadata": {"title": "B", "source_uri": "file:///a.md"},
            },
        ],
    )

    class BoundFakeVectorIndex(FakeVectorIndex):
        def search(self, query: str, *, k: int):
            return [
                {"chunk_id": chunks[1].id, "vector_score": 0.9},
                {"chunk_id": chunks[0].id, "vector_score": 0.4},
            ]

    result = HybridRetriever(repo, BoundFakeVectorIndex()).search(
        "关键词",
        top_k=5,
        vector_weight=0.3,
        similarity_threshold=0.0,
    )

    assert {hit.chunk_id for hit in result.hits} == {chunks[0].id, chunks[1].id}
    assert result.hits[0].combined_score >= result.hits[-1].combined_score
    assert result.hits[0].citation
