import sqlite3
from dataclasses import replace
from pathlib import Path

import pytest

from app.modules.attachments.models import AttachmentRecord
from app.modules.attachments.storage import AttachmentStorage
from app.modules.attachments.store import AttachmentStore


def make_record(
    *,
    attachment_id: str = "att_1",
    thread_id: str = "thread-a",
    display_name: str = "方案.pdf",
    storage_path: str | None = None,
    sha256: str = "abc123",
    size_bytes: int = 18,
) -> AttachmentRecord:
    return AttachmentRecord(
        attachment_id=attachment_id,
        thread_id=thread_id,
        message_id=None,
        original_name="方案.pdf",
        display_name=display_name,
        kind="pdf",
        mime_type="application/pdf",
        size_bytes=size_bytes,
        sha256=sha256,
        status="ready",
        storage_path=storage_path or f"{thread_id}/{attachment_id}/original",
        thumbnail_path=None,
        extracted_text_path=f"{thread_id}/{attachment_id}/extracted.txt",
        page_count=2,
        char_count=120,
        model_input_mode="pdf_file",
        error_message=None,
        created_at="2026-06-08T00:00:00+00:00",
        updated_at="2026-06-08T00:00:00+00:00",
        deleted_at=None,
    )


def test_attachment_store_creates_lists_renames_and_soft_deletes(tmp_path: Path):
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    record = make_record()

    store.upsert(record)
    assert [item.attachment_id for item in store.list_thread("thread-a")] == ["att_1"]

    renamed = store.rename("thread-a", "att_1", "结构方案.pdf")
    assert renamed.display_name == "结构方案.pdf"

    deleted = store.soft_delete("thread-a", "att_1")
    assert deleted.status == "deleted"
    assert store.list_thread("thread-a") == []
    assert store.list_thread("thread-a", include_deleted=True)[0].status == "deleted"


def test_attachment_ids_are_unique_per_thread(tmp_path: Path):
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    thread_a = make_record(attachment_id="att_shared", thread_id="thread-a", display_name="A.pdf")
    thread_b = make_record(attachment_id="att_shared", thread_id="thread-b", display_name="B.pdf")

    store.upsert(thread_a)
    store.upsert(thread_b)

    assert store.get("thread-a", "att_shared").display_name == "A.pdf"
    assert store.get("thread-b", "att_shared").display_name == "B.pdf"
    assert [item.thread_id for item in store.list_thread("thread-a")] == ["thread-a"]
    assert [item.thread_id for item in store.list_thread("thread-b")] == ["thread-b"]


def test_attachment_upsert_updates_metadata_and_returns_stored_record(tmp_path: Path):
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    original = make_record()
    changed = replace(
        original,
        display_name="结构方案.pdf",
        storage_path="thread-a/att_1/reprocessed",
        sha256="def456",
        size_bytes=42,
        updated_at="2026-06-08T00:01:00+00:00",
    )

    store.upsert(original)
    returned = store.upsert(changed)
    stored = store.get("thread-a", "att_1")

    assert returned == stored
    assert stored.display_name == "结构方案.pdf"
    assert stored.storage_path == "thread-a/att_1/reprocessed"
    assert stored.sha256 == "def456"
    assert stored.size_bytes == 42


def test_attachment_store_migrates_legacy_single_id_schema(tmp_path: Path):
    db_path = tmp_path / "attachments.sqlite"
    original = make_record(
        attachment_id="att_shared",
        thread_id="thread-old",
        display_name="Old.pdf",
    )
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            CREATE TABLE attachments (
              attachment_id TEXT PRIMARY KEY,
              thread_id TEXT NOT NULL,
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
              deleted_at TEXT
            )
            """
        )
        conn.execute("CREATE TABLE attachments_new (leftover TEXT)")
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
            """,
            original.to_dict(),
        )
        conn.commit()
    finally:
        conn.close()

    store = AttachmentStore(db_path)
    new_thread = make_record(
        attachment_id="att_shared",
        thread_id="thread-new",
        display_name="New.pdf",
    )

    assert store.get("thread-old", "att_shared").display_name == "Old.pdf"
    store.upsert(new_thread)

    assert store.get("thread-old", "att_shared").display_name == "Old.pdf"
    assert store.get("thread-new", "att_shared").display_name == "New.pdf"


def test_attachment_store_key_error_includes_thread_and_attachment(tmp_path: Path):
    store = AttachmentStore(tmp_path / "attachments.sqlite")

    with pytest.raises(KeyError) as exc_info:
        store.get("thread-missing", "att_missing")

    message = str(exc_info.value)
    assert "thread-missing" in message
    assert "att_missing" in message


def test_attachment_store_closes_sqlite_connections(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    db_path = tmp_path / "attachments.sqlite"
    real_connect = sqlite3.connect
    connections: list[TrackedConnection] = []

    def connect(*args, **kwargs) -> "TrackedConnection":
        connection = TrackedConnection(real_connect(*args, **kwargs))
        connections.append(connection)
        return connection

    monkeypatch.setattr("app.modules.attachments.store.sqlite3.connect", connect)

    store = AttachmentStore(db_path)
    store.upsert(make_record())
    store.list_thread("thread-a")
    store.delete_thread_records("thread-a")

    assert connections
    assert all(connection.closed for connection in connections)
    db_path.unlink()


class TrackedConnection:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection
        self.closed = False

    @property
    def row_factory(self):
        return self.connection.row_factory

    @row_factory.setter
    def row_factory(self, value) -> None:
        self.connection.row_factory = value

    def execute(self, *args, **kwargs):
        return self.connection.execute(*args, **kwargs)

    def commit(self) -> None:
        self.connection.commit()

    def rollback(self) -> None:
        self.connection.rollback()

    def close(self) -> None:
        self.closed = True
        self.connection.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback) -> bool:
        if exc_type is None:
            self.connection.commit()
        else:
            self.connection.rollback()
        return False


def test_attachment_storage_resolves_only_inside_root(tmp_path: Path):
    storage = AttachmentStorage(tmp_path / "files")
    path = storage.attachment_dir("thread-a", "att_1")

    assert path == tmp_path / "files" / "thread-a" / "att_1"

    with pytest.raises(ValueError):
        storage.safe_relative_path("../escape")


def test_attachment_storage_rejects_unsafe_identifiers(tmp_path: Path):
    storage = AttachmentStorage(tmp_path / "files")

    with pytest.raises(ValueError):
        storage.delete_thread("")
    with pytest.raises(ValueError):
        storage.delete_thread(".")
    with pytest.raises(ValueError):
        storage.attachment_dir("thread-a/../x", "att_1")


def test_attachment_storage_writes_and_reads_bytes(tmp_path: Path):
    storage = AttachmentStorage(tmp_path / "files")

    path = storage.write_bytes("thread-a/att_1/original", b"hello")

    assert path == tmp_path / "files" / "thread-a" / "att_1" / "original"
    assert storage.read_bytes("thread-a/att_1/original") == b"hello"
