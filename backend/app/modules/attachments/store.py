from __future__ import annotations

import sqlite3
from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from app.modules.attachments.models import AttachmentRecord


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


class AttachmentStore:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        try:
            conn.row_factory = sqlite3.Row
            self._setup(conn)
        except Exception:
            conn.close()
            raise
        return conn

    def _setup(self, conn: sqlite3.Connection) -> None:
        if self._needs_composite_key_migration(conn):
            self._migrate_to_composite_key(conn)
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS attachments (
              thread_id TEXT NOT NULL,
              attachment_id TEXT NOT NULL,
              message_id TEXT,
              original_name TEXT NOT NULL,
              display_name TEXT NOT NULL,
              kind TEXT NOT NULL,
              mime_type TEXT NOT NULL,
              size_bytes INTEGER NOT NULL,
              sha256 TEXT NOT NULL,
              status TEXT NOT NULL,
              storage_path TEXT NOT NULL,
              thumbnail_path TEXT,
              extracted_text_path TEXT,
              page_count INTEGER,
              char_count INTEGER,
              model_input_mode TEXT,
              error_message TEXT,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL,
              deleted_at TEXT,
              PRIMARY KEY (thread_id, attachment_id)
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_attachments_thread_id ON attachments(thread_id)"
        )
        conn.commit()

    def _needs_composite_key_migration(self, conn: sqlite3.Connection) -> bool:
        table = conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'attachments'"
        ).fetchone()
        if table is None:
            return False
        pk_columns = [
            row["name"]
            for row in conn.execute("PRAGMA table_info(attachments)").fetchall()
            if row["pk"]
        ]
        return pk_columns != ["thread_id", "attachment_id"]

    def _migrate_to_composite_key(self, conn: sqlite3.Connection) -> None:
        conn.execute("DROP TABLE IF EXISTS attachments_new")
        conn.commit()
        try:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("DROP TABLE IF EXISTS attachments_new")
            if not self._needs_composite_key_migration(conn):
                conn.commit()
                return
            conn.execute(
                """
                CREATE TABLE attachments_new (
                  thread_id TEXT NOT NULL,
                  attachment_id TEXT NOT NULL,
                  message_id TEXT,
                  original_name TEXT NOT NULL,
                  display_name TEXT NOT NULL,
                  kind TEXT NOT NULL,
                  mime_type TEXT NOT NULL,
                  size_bytes INTEGER NOT NULL,
                  sha256 TEXT NOT NULL,
                  status TEXT NOT NULL,
                  storage_path TEXT NOT NULL,
                  thumbnail_path TEXT,
                  extracted_text_path TEXT,
                  page_count INTEGER,
                  char_count INTEGER,
                  model_input_mode TEXT,
                  error_message TEXT,
                  created_at TEXT NOT NULL,
                  updated_at TEXT NOT NULL,
                  deleted_at TEXT,
                  PRIMARY KEY (thread_id, attachment_id)
                )
                """
            )
            conn.execute(
                """
                INSERT INTO attachments_new (
                  thread_id, attachment_id, message_id, original_name, display_name,
                  kind, mime_type, size_bytes, sha256, status, storage_path,
                  thumbnail_path, extracted_text_path, page_count, char_count,
                  model_input_mode, error_message, created_at, updated_at, deleted_at
                )
                SELECT
                  thread_id, attachment_id, message_id, original_name, display_name,
                  kind, mime_type, size_bytes, sha256, status, storage_path,
                  thumbnail_path, extracted_text_path, page_count, char_count,
                  model_input_mode, error_message, created_at, updated_at, deleted_at
                FROM attachments
                """
            )
            conn.execute("DROP TABLE attachments")
            conn.execute("ALTER TABLE attachments_new RENAME TO attachments")
            conn.commit()
        except Exception:
            conn.rollback()
            conn.execute("DROP TABLE IF EXISTS attachments_new")
            conn.commit()
            raise

    def upsert(self, record: AttachmentRecord) -> AttachmentRecord:
        values = record.to_dict()
        with closing(self._connect()) as conn:
            conn.execute(
                """
                INSERT INTO attachments (
                  attachment_id, thread_id, message_id, original_name, display_name,
                  kind, mime_type, size_bytes, sha256, status, storage_path,
                  thumbnail_path, extracted_text_path, page_count, char_count,
                  model_input_mode, error_message, created_at, updated_at, deleted_at
                ) VALUES (
                  :attachment_id, :thread_id, :message_id, :original_name, :display_name,
                  :kind, :mime_type, :size_bytes, :sha256, :status, :storage_path,
                  :thumbnail_path, :extracted_text_path, :page_count, :char_count,
                  :model_input_mode, :error_message, :created_at, :updated_at, :deleted_at
                )
                ON CONFLICT(thread_id, attachment_id) DO UPDATE SET
                  message_id=excluded.message_id,
                  original_name=excluded.original_name,
                  display_name=excluded.display_name,
                  kind=excluded.kind,
                  mime_type=excluded.mime_type,
                  size_bytes=excluded.size_bytes,
                  sha256=excluded.sha256,
                  status=excluded.status,
                  storage_path=excluded.storage_path,
                  thumbnail_path=excluded.thumbnail_path,
                  extracted_text_path=excluded.extracted_text_path,
                  page_count=excluded.page_count,
                  char_count=excluded.char_count,
                  model_input_mode=excluded.model_input_mode,
                  error_message=excluded.error_message,
                  updated_at=excluded.updated_at,
                  deleted_at=excluded.deleted_at
                """,
                values,
            )
            conn.commit()
        return self.get(record.thread_id, record.attachment_id)

    def get(self, thread_id: str, attachment_id: str) -> AttachmentRecord:
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT * FROM attachments WHERE thread_id = ? AND attachment_id = ?",
                (thread_id, attachment_id),
            ).fetchone()
        if row is None:
            raise KeyError(
                f"Attachment not found: thread_id={thread_id}, attachment_id={attachment_id}"
            )
        return self._row_to_record(row)

    def list_thread(
        self, thread_id: str, *, include_deleted: bool = False
    ) -> list[AttachmentRecord]:
        query = "SELECT * FROM attachments WHERE thread_id = ?"
        params: tuple[object, ...] = (thread_id,)
        if not include_deleted:
            query += " AND status != ?"
            params = (thread_id, "deleted")
        query += " ORDER BY created_at ASC, attachment_id ASC"
        with closing(self._connect()) as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._row_to_record(row) for row in rows]

    def rename(self, thread_id: str, attachment_id: str, display_name: str) -> AttachmentRecord:
        clean_name = display_name.strip()
        if not clean_name:
            raise ValueError("display_name must not be empty")
        current = self.get(thread_id, attachment_id)
        updated = replace(current, display_name=clean_name, updated_at=utc_now())
        return self.upsert(updated)

    def soft_delete(self, thread_id: str, attachment_id: str) -> AttachmentRecord:
        current = self.get(thread_id, attachment_id)
        now = utc_now()
        updated = replace(current, status="deleted", updated_at=now, deleted_at=now)
        return self.upsert(updated)

    def delete_thread_records(self, thread_id: str) -> None:
        with closing(self._connect()) as conn:
            conn.execute("DELETE FROM attachments WHERE thread_id = ?", (thread_id,))
            conn.commit()

    def _row_to_record(self, row: sqlite3.Row) -> AttachmentRecord:
        return AttachmentRecord(**dict(row))
