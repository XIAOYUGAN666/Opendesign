from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.modules.knowledge.models import (
    FtsHit,
    KnowledgeChunkRecord,
    KnowledgeConfig,
    KnowledgeDocument,
    KnowledgeJob,
    KnowledgeSourceCreate,
    KnowledgeSourceRecord,
    SourceStatus,
    SourceType,
)
from app.modules.knowledge.storage.migrations import setup_database


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


def _json_dumps(value: dict[str, Any]) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _json_loads(value: str | None) -> dict[str, Any]:
    if not value:
        return {}
    parsed = json.loads(value)
    return parsed if isinstance(parsed, dict) else {}


def _stable_id(prefix: str, *parts: object) -> str:
    raw = "\x1f".join(str(part) for part in parts)
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]
    return f"{prefix}-{digest}"


class KnowledgeRepository:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        setup_database(conn)
        return conn

    def create_source(self, source: KnowledgeSourceCreate) -> KnowledgeSourceRecord:
        now = utc_now()
        source_id = f"src-{uuid.uuid4().hex}"
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO knowledge_sources (
                  id, source_type, uri, display_name, enabled, status, metadata_json,
                  size_bytes, content_hash, error_message, error_detail, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    source_id,
                    str(source.source_type),
                    source.uri,
                    source.display_name,
                    1,
                    str(SourceStatus.PENDING),
                    _json_dumps(source.metadata),
                    source.size_bytes,
                    source.content_hash,
                    None,
                    None,
                    now,
                    now,
                ),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM knowledge_sources WHERE id = ?",
                (source_id,),
            ).fetchone()
        return self._row_to_source(row)

    def get_source(self, source_id: str) -> KnowledgeSourceRecord:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM knowledge_sources WHERE id = ?",
                (source_id,),
            ).fetchone()
        if row is None:
            raise KeyError(f"Knowledge source not found: {source_id}")
        return self._row_to_source(row)

    def list_sources(self) -> list[KnowledgeSourceRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM knowledge_sources ORDER BY created_at DESC, display_name"
            ).fetchall()
        return [self._row_to_source(row) for row in rows]

    def set_source_enabled(self, source_id: str, enabled: bool) -> KnowledgeSourceRecord:
        status = SourceStatus.PENDING if enabled else SourceStatus.DISABLED
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE knowledge_sources
                SET enabled = ?, status = ?, updated_at = ?
                WHERE id = ?
                """,
                (int(enabled), str(status), utc_now(), source_id),
            )
            conn.commit()
        return self.get_source(source_id)

    def delete_source(self, source_id: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM knowledge_chunks_fts WHERE source_id = ?", (source_id,))
            conn.execute("DELETE FROM knowledge_sources WHERE id = ?", (source_id,))
            conn.commit()

    def update_source_status(
        self,
        source_id: str,
        *,
        status: SourceStatus,
        error_message: str | None = None,
        error_detail: str | None = None,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE knowledge_sources
                SET status = ?, error_message = ?, error_detail = ?, updated_at = ?
                WHERE id = ?
                """,
                (str(status), error_message, error_detail, utc_now(), source_id),
            )
            conn.commit()

    def upsert_document(
        self,
        *,
        source_id: str,
        uri: str,
        file_name: str,
        mime_type: str,
        content_hash: str,
        size_bytes: int | None,
        metadata: dict[str, object],
    ) -> KnowledgeDocument:
        now = utc_now()
        document_id = _stable_id("doc", source_id, uri)
        metadata_json = _json_dumps(dict(metadata))
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO knowledge_documents (
                  id, source_id, uri, file_name, mime_type, content_hash,
                  size_bytes, metadata_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                  uri = excluded.uri,
                  file_name = excluded.file_name,
                  mime_type = excluded.mime_type,
                  content_hash = excluded.content_hash,
                  size_bytes = excluded.size_bytes,
                  metadata_json = excluded.metadata_json,
                  updated_at = excluded.updated_at
                """,
                (
                    document_id,
                    source_id,
                    uri,
                    file_name,
                    mime_type,
                    content_hash,
                    size_bytes,
                    metadata_json,
                    now,
                    now,
                ),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM knowledge_documents WHERE id = ?",
                (document_id,),
            ).fetchone()
        return self._row_to_document(row)

    def replace_document_chunks(
        self,
        *,
        document_id: str,
        source_id: str,
        chunks: list[dict[str, object]],
    ) -> list[KnowledgeChunkRecord]:
        now = utc_now()
        stored: list[KnowledgeChunkRecord] = []
        with self._connect() as conn:
            conn.execute(
                "DELETE FROM knowledge_chunks_fts WHERE document_id = ?",
                (document_id,),
            )
            conn.execute("DELETE FROM knowledge_chunks WHERE document_id = ?", (document_id,))
            for raw_chunk in chunks:
                chunk_index = int(raw_chunk["chunk_index"])
                content = str(raw_chunk["content"])
                content_hash = str(raw_chunk["content_hash"])
                metadata = dict(raw_chunk.get("metadata") or {})
                metadata.setdefault("source_id", source_id)
                metadata.setdefault("document_id", document_id)
                chunk_id = _stable_id("chunk", document_id, chunk_index, content_hash)
                conn.execute(
                    """
                    INSERT INTO knowledge_chunks (
                      id, document_id, source_id, chunk_index, content,
                      content_hash, metadata_json, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        chunk_id,
                        document_id,
                        source_id,
                        chunk_index,
                        content,
                        content_hash,
                        _json_dumps(metadata),
                        now,
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO knowledge_chunks_fts (chunk_id, source_id, document_id, content)
                    VALUES (?, ?, ?, ?)
                    """,
                    (chunk_id, source_id, document_id, content),
                )
            conn.commit()
            rows = conn.execute(
                "SELECT * FROM knowledge_chunks WHERE document_id = ? ORDER BY chunk_index",
                (document_id,),
            ).fetchall()
        stored.extend(self._row_to_chunk(row) for row in rows)
        return stored

    def list_chunks(self, source_id: str) -> list[KnowledgeChunkRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM knowledge_chunks
                WHERE source_id = ?
                ORDER BY document_id, chunk_index
                """,
                (source_id,),
            ).fetchall()
        return [self._row_to_chunk(row) for row in rows]

    def get_chunks_by_ids(self, chunk_ids: list[str]) -> list[KnowledgeChunkRecord]:
        if not chunk_ids:
            return []
        placeholders = ",".join("?" for _ in chunk_ids)
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM knowledge_chunks WHERE id IN ({placeholders})",
                chunk_ids,
            ).fetchall()
        by_id = {row["id"]: self._row_to_chunk(row) for row in rows}
        return [by_id[chunk_id] for chunk_id in chunk_ids if chunk_id in by_id]

    def search_fts(self, query: str, limit: int) -> list[FtsHit]:
        normalized = query.strip()
        if not normalized:
            return []
        with self._connect() as conn:
            try:
                rows = conn.execute(
                    """
                    SELECT chunk_id, source_id, document_id, bm25(knowledge_chunks_fts) AS rank
                    FROM knowledge_chunks_fts
                    WHERE knowledge_chunks_fts MATCH ?
                    ORDER BY rank
                    LIMIT ?
                    """,
                    (normalized, limit),
                ).fetchall()
            except sqlite3.OperationalError:
                rows = []
            if not rows:
                rows = conn.execute(
                    """
                    SELECT id AS chunk_id, source_id, document_id, 0.0 AS rank
                    FROM knowledge_chunks
                    WHERE content LIKE ?
                    ORDER BY chunk_index
                    LIMIT ?
                    """,
                    (f"%{normalized}%", limit),
                ).fetchall()
        return [
            FtsHit(
                chunk_id=row["chunk_id"],
                source_id=row["source_id"],
                document_id=row["document_id"],
                keyword_score=1.0 / (1.0 + abs(float(row["rank"] or 0.0))),
            )
            for row in rows
        ]

    def create_job(self, source_id: str | None, job_type: str) -> KnowledgeJob:
        job = KnowledgeJob(
            id=f"{job_type}-{datetime.now(UTC).strftime('%Y%m%d%H%M%S%f')}",
            source_id=source_id,
            job_type=job_type,
            status="queued",
            progress=0.0,
            started_at=utc_now(),
        )
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO knowledge_jobs (
                  id, source_id, job_type, status, progress, started_at,
                  finished_at, error_message, error_detail
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job.id,
                    job.source_id,
                    job.job_type,
                    job.status,
                    job.progress,
                    job.started_at,
                    job.finished_at,
                    job.error_message,
                    job.error_detail,
                ),
            )
            conn.commit()
        return job

    def update_job(
        self,
        job_id: str,
        *,
        status: str,
        progress: float,
        error_message: str | None = None,
        error_detail: str | None = None,
        finished: bool = False,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE knowledge_jobs
                SET status = ?, progress = ?, error_message = ?, error_detail = ?, finished_at = ?
                WHERE id = ?
                """,
                (
                    status,
                    progress,
                    error_message,
                    error_detail,
                    utc_now() if finished else None,
                    job_id,
                ),
            )
            conn.commit()

    def list_jobs(self) -> list[KnowledgeJob]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM knowledge_jobs ORDER BY started_at DESC"
            ).fetchall()
        return [self._row_to_job(row) for row in rows]

    def save_config(self, config: KnowledgeConfig) -> KnowledgeConfig:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO knowledge_config (
                  id, chunk_size, chunk_overlap, similarity_threshold,
                  vector_weight, top_k, updated_at
                ) VALUES ('default', ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                  chunk_size = excluded.chunk_size,
                  chunk_overlap = excluded.chunk_overlap,
                  similarity_threshold = excluded.similarity_threshold,
                  vector_weight = excluded.vector_weight,
                  top_k = excluded.top_k,
                  updated_at = excluded.updated_at
                """,
                (
                    config.chunk_size,
                    config.chunk_overlap,
                    config.similarity_threshold,
                    config.vector_weight,
                    config.top_k,
                    utc_now(),
                ),
            )
            conn.commit()
        return self.get_config()

    def get_config(self) -> KnowledgeConfig:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM knowledge_config WHERE id = 'default'"
            ).fetchone()
        if row is None:
            return self.save_config(KnowledgeConfig())
        return KnowledgeConfig(
            chunk_size=int(row["chunk_size"]),
            chunk_overlap=int(row["chunk_overlap"]),
            similarity_threshold=float(row["similarity_threshold"]),
            vector_weight=float(row["vector_weight"]),
            top_k=int(row["top_k"]),
        )

    def _row_to_source(self, row: sqlite3.Row) -> KnowledgeSourceRecord:
        return KnowledgeSourceRecord(
            id=row["id"],
            source_type=SourceType(row["source_type"]),
            uri=row["uri"],
            display_name=row["display_name"],
            enabled=bool(row["enabled"]),
            status=SourceStatus(row["status"]),
            metadata=_json_loads(row["metadata_json"]),
            size_bytes=row["size_bytes"],
            content_hash=row["content_hash"],
            error_message=row["error_message"],
            error_detail=row["error_detail"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def _row_to_document(self, row: sqlite3.Row) -> KnowledgeDocument:
        return KnowledgeDocument(
            id=row["id"],
            source_id=row["source_id"],
            uri=row["uri"],
            file_name=row["file_name"],
            mime_type=row["mime_type"],
            content_hash=row["content_hash"],
            size_bytes=row["size_bytes"],
            metadata=_json_loads(row["metadata_json"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def _row_to_chunk(self, row: sqlite3.Row) -> KnowledgeChunkRecord:
        return KnowledgeChunkRecord(
            id=row["id"],
            document_id=row["document_id"],
            source_id=row["source_id"],
            chunk_index=int(row["chunk_index"]),
            content=row["content"],
            content_hash=row["content_hash"],
            metadata=_json_loads(row["metadata_json"]),
            created_at=row["created_at"],
        )

    def _row_to_job(self, row: sqlite3.Row) -> KnowledgeJob:
        return KnowledgeJob(
            id=row["id"],
            source_id=row["source_id"],
            job_type=row["job_type"],
            status=row["status"],
            progress=float(row["progress"]),
            started_at=row["started_at"],
            finished_at=row["finished_at"],
            error_message=row["error_message"],
            error_detail=row["error_detail"],
        )
