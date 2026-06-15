from __future__ import annotations

import sqlite3


def setup_database(conn: sqlite3.Connection) -> None:
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS knowledge_sources (
          id TEXT PRIMARY KEY,
          source_type TEXT NOT NULL,
          uri TEXT NOT NULL,
          display_name TEXT NOT NULL,
          enabled INTEGER NOT NULL DEFAULT 1,
          status TEXT NOT NULL,
          metadata_json TEXT NOT NULL DEFAULT '{}',
          size_bytes INTEGER,
          content_hash TEXT,
          error_message TEXT,
          error_detail TEXT,
          created_at TEXT NOT NULL,
          updated_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS knowledge_documents (
          id TEXT PRIMARY KEY,
          source_id TEXT NOT NULL,
          uri TEXT NOT NULL,
          file_name TEXT NOT NULL,
          mime_type TEXT NOT NULL,
          content_hash TEXT NOT NULL,
          size_bytes INTEGER,
          metadata_json TEXT NOT NULL DEFAULT '{}',
          created_at TEXT NOT NULL,
          updated_at TEXT NOT NULL,
          FOREIGN KEY(source_id) REFERENCES knowledge_sources(id) ON DELETE CASCADE
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS knowledge_chunks (
          id TEXT PRIMARY KEY,
          document_id TEXT NOT NULL,
          source_id TEXT NOT NULL,
          chunk_index INTEGER NOT NULL,
          content TEXT NOT NULL,
          content_hash TEXT NOT NULL,
          metadata_json TEXT NOT NULL DEFAULT '{}',
          created_at TEXT NOT NULL,
          FOREIGN KEY(document_id) REFERENCES knowledge_documents(id) ON DELETE CASCADE,
          FOREIGN KEY(source_id) REFERENCES knowledge_sources(id) ON DELETE CASCADE
        )
        """
    )
    try:
        conn.execute(
            """
            CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_chunks_fts
            USING fts5(
              chunk_id UNINDEXED,
              source_id UNINDEXED,
              document_id UNINDEXED,
              content,
              tokenize = 'trigram'
            )
            """
        )
    except sqlite3.OperationalError:
        conn.execute(
            """
            CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_chunks_fts
            USING fts5(chunk_id UNINDEXED, source_id UNINDEXED, document_id UNINDEXED, content)
            """
        )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS knowledge_jobs (
          id TEXT PRIMARY KEY,
          source_id TEXT,
          job_type TEXT NOT NULL,
          status TEXT NOT NULL,
          progress REAL NOT NULL,
          started_at TEXT NOT NULL,
          finished_at TEXT,
          error_message TEXT,
          error_detail TEXT
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS knowledge_config (
          id TEXT PRIMARY KEY,
          chunk_size INTEGER NOT NULL,
          chunk_overlap INTEGER NOT NULL,
          similarity_threshold REAL NOT NULL,
          vector_weight REAL NOT NULL,
          top_k INTEGER NOT NULL,
          updated_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS knowledge_logs (
          id TEXT PRIMARY KEY,
          source_id TEXT,
          job_id TEXT,
          level TEXT NOT NULL,
          message TEXT NOT NULL,
          detail TEXT,
          created_at TEXT NOT NULL
        )
        """
    )
    conn.commit()

