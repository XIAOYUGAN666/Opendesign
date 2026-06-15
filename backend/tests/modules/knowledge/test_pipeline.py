from pathlib import Path

from app.modules.knowledge.ingestion.pipeline import KnowledgeIngestionPipeline
from app.modules.knowledge.models import KnowledgeSourceCreate, SourceType
from app.modules.knowledge.storage.repository import KnowledgeRepository


def test_pipeline_parses_splits_and_persists_chunks(tmp_path: Path):
    repo = KnowledgeRepository(tmp_path / "knowledge.sqlite")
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

    result = KnowledgeIngestionPipeline(repo).parse_source(source.id)

    assert result.chunk_count >= 1
    stored_chunks = repo.list_chunks(source.id)
    assert stored_chunks[0].metadata["source_id"] == source.id
    assert "混合检索" in stored_chunks[0].content
