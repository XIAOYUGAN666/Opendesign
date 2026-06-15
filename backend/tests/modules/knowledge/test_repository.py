from pathlib import Path

from app.modules.knowledge.models import KnowledgeConfig, KnowledgeSourceCreate, SourceType
from app.modules.knowledge.storage.repository import KnowledgeRepository


def test_repository_creates_source_document_chunk_and_fts_rows(tmp_path: Path):
    repo = KnowledgeRepository(tmp_path / "knowledge.sqlite")
    source = repo.create_source(
        KnowledgeSourceCreate(
            source_type=SourceType.FILE,
            uri=str(tmp_path / "guide.md"),
            display_name="guide.md",
            metadata={"origin": "test"},
        )
    )
    document = repo.upsert_document(
        source_id=source.id,
        uri=source.uri,
        file_name="guide.md",
        mime_type="text/markdown",
        content_hash="hash-1",
        size_bytes=42,
        metadata={"title": "Guide"},
    )
    chunk = repo.replace_document_chunks(
        document_id=document.id,
        source_id=source.id,
        chunks=[
            {
                "chunk_index": 0,
                "content": "OpenDesign 使用混合检索回答问题。",
                "content_hash": "chunk-hash-1",
                "metadata": {"page": None, "title": "Guide", "start_index": 0},
            }
        ],
    )[0]

    assert source.status == "pending"
    assert document.source_id == source.id
    assert chunk.document_id == document.id
    assert repo.search_fts("混合检索", limit=5)[0].chunk_id == chunk.id


def test_repository_updates_config_and_job_status(tmp_path: Path):
    repo = KnowledgeRepository(tmp_path / "knowledge.sqlite")
    config = repo.save_config(
        KnowledgeConfig(
            chunk_size=800,
            chunk_overlap=120,
            similarity_threshold=0.2,
            vector_weight=0.3,
        )
    )
    job = repo.create_job(source_id=None, job_type="parse")
    repo.update_job(job.id, status="running", progress=0.5)
    repo.update_job(job.id, status="completed", progress=1.0, finished=True)

    assert config.chunk_size == 800
    assert repo.get_config().vector_weight == 0.3
    assert repo.list_jobs()[0].status == "completed"
