"""
协调器后端存储与状态管理模块。

实现了 Agent 运行时的存储后端接口（如 `AttachmentBlobBackend`），
负责将 Agent 的文件读写、附件访问等操作映射到系统的真实存储或数据库中，
是 Agent 与持久化层交互的桥梁。
"""

from __future__ import annotations

import base64
import fnmatch
import json
from collections.abc import Mapping
from pathlib import Path

from deepagents.backends import CompositeBackend, StateBackend, StoreBackend
from deepagents.backends.protocol import (
    BackendProtocol,
    EditResult,
    FileInfo,
    GlobResult,
    GrepMatch,
    GrepResult,
    LsResult,
    ReadResult,
    WriteResult,
)

from app.modules.attachments.models import AttachmentRecord
from app.modules.attachments.storage import AttachmentStorage
from app.modules.attachments.store import AttachmentStore


class AttachmentBlobBackend(BackendProtocol):
    def __init__(
        self,
        *,
        store: AttachmentStore,
        storage_root: str | Path,
        thread_id: str,
    ) -> None:
        self.store = store
        self.storage = AttachmentStorage(Path(storage_root))
        self.thread_id = thread_id

    def _records(self) -> list[AttachmentRecord]:
        return self.store.list_thread(self.thread_id)

    def _attachment_path(self, record: AttachmentRecord, *, rooted: bool) -> str:
        prefix = "/attachments" if rooted else ""
        return f"{prefix}/{record.attachment_id}"

    def _file_path(self, record: AttachmentRecord, filename: str, *, rooted: bool) -> str:
        return f"{self._attachment_path(record, rooted=rooted)}/{filename}"

    def _path_parts(self, file_path: str) -> tuple[bool, str | None, str | None]:
        parts = [part for part in file_path.strip().split("/") if part]
        if len(parts) >= 2 and parts[0] == "attachments":
            rooted = True
            attachment_id = parts[1]
            filename = parts[2] if len(parts) >= 3 else None
        elif len(parts) >= 1:
            rooted = False
            attachment_id = parts[0]
            filename = None
        else:
            return False, None, None
        if len(parts) > (3 if rooted else 2):
            return rooted, attachment_id, None
        if not rooted and len(parts) >= 2:
            filename = parts[1]
        return rooted, attachment_id, filename

    def _record_for_id(self, attachment_id: str | None) -> AttachmentRecord | None:
        if attachment_id is None:
            return None

        for record in self._records():
            if record.attachment_id == attachment_id:
                return record
        return None

    def _safe_filename(self, value: str, fallback: str) -> str:
        raw = Path(value or fallback).name.strip()
        if raw in {"", ".", ".."}:
            raw = fallback
        return raw.replace("/", "_").replace("\\", "_")

    def _original_filename(self, record: AttachmentRecord) -> str:
        storage_name = Path(record.storage_path or "").name
        suffix = Path(storage_name).suffix or Path(record.original_name).suffix
        return self._safe_filename(f"original{suffix}" if suffix else storage_name, "original")

    def _virtual_files(self, record: AttachmentRecord, *, rooted: bool) -> list[FileInfo]:
        files: list[FileInfo] = [
            FileInfo(
                path=self._file_path(record, "metadata.json", rooted=rooted),
                is_dir=False,
                size=0,
                modified_at=record.updated_at,
            )
        ]
        if record.extracted_text_path:
            files.append(
                FileInfo(
                    path=self._file_path(record, "extracted.txt", rooted=rooted),
                    is_dir=False,
                    size=record.char_count or 0,
                    modified_at=record.updated_at,
                )
            )
        if record.thumbnail_path:
            files.append(
                FileInfo(
                    path=self._file_path(record, "thumbnail.png", rooted=rooted),
                    is_dir=False,
                    size=0,
                    modified_at=record.updated_at,
                )
            )
        files.append(
            FileInfo(
                path=self._file_path(record, self._original_filename(record), rooted=rooted),
                is_dir=False,
                size=record.size_bytes,
                modified_at=record.updated_at,
            )
        )
        return files

    def _metadata_for_record(self, record: AttachmentRecord) -> dict[str, object]:
        files: dict[str, str] = {}
        if record.extracted_text_path:
            files["extracted_text"] = self._file_path(record, "extracted.txt", rooted=True)
        if record.thumbnail_path:
            files["thumbnail"] = self._file_path(record, "thumbnail.png", rooted=True)
        files["original"] = self._file_path(
            record,
            self._original_filename(record),
            rooted=True,
        )
        return {
            "attachment_id": record.attachment_id,
            "original_name": record.original_name,
            "display_name": record.display_name,
            "kind": record.kind,
            "mime_type": record.mime_type,
            "size_bytes": record.size_bytes,
            "sha256": record.sha256,
            "status": record.status,
            "page_count": record.page_count,
            "char_count": record.char_count,
            "model_input_mode": record.model_input_mode,
            "error_message": record.error_message,
            "created_at": record.created_at,
            "updated_at": record.updated_at,
            "deleted_at": record.deleted_at,
            "files": files,
        }

    def ls(self, path: str) -> LsResult:
        normalized = path.rstrip("/")
        if normalized in {"", "/"}:
            rooted = False
        elif normalized == "/attachments":
            rooted = True
        else:
            rooted, attachment_id, filename = self._path_parts(normalized)
            if filename is not None:
                return LsResult(entries=[], error=f"Attachment path is not a directory: {path}")
            record = self._record_for_id(attachment_id)
            if record is None:
                return LsResult(entries=[], error=f"Attachment not found: {path}")
            if record.status == "deleted":
                return LsResult(entries=[], error=f"Attachment deleted: {path}")
            return LsResult(entries=self._virtual_files(record, rooted=rooted), error=None)

        entries: list[FileInfo] = []
        for record in self._records():
            entries.append(
                FileInfo(
                    path=self._attachment_path(record, rooted=rooted),
                    is_dir=True,
                    size=record.char_count or record.size_bytes,
                    modified_at=record.updated_at,
                )
            )
        return LsResult(entries=entries, error=None)

    def read(
        self,
        file_path: str,
        offset: int = 0,
        limit: int = 2000,
    ) -> ReadResult:
        rooted, attachment_id, filename = self._path_parts(file_path)
        record = self._record_for_id(attachment_id)
        if record is None:
            return ReadResult(error="Attachment not found")
        if record.status == "deleted":
            return ReadResult(error="Attachment deleted")
        if filename is None:
            return ReadResult(error="Attachment path is a directory")
        if filename == "metadata.json":
            content = json.dumps(
                self._metadata_for_record(record),
                ensure_ascii=False,
                indent=2,
            )
            return self._read_text_content(content, record=record, offset=offset, limit=limit)
        if filename == "extracted.txt":
            if not record.extracted_text_path:
                return ReadResult(error="Attachment has no extracted text")
            return self._read_storage_file(
                record.extracted_text_path,
                record=record,
                offset=offset,
                limit=limit,
                text_only=True,
            )
        if filename == "thumbnail.png":
            if not record.thumbnail_path:
                return ReadResult(error="Attachment has no thumbnail")
            return self._read_storage_file(
                record.thumbnail_path,
                record=record,
                offset=offset,
                limit=limit,
                text_only=False,
            )
        if filename == self._original_filename(record):
            return self._read_storage_file(
                record.storage_path,
                record=record,
                offset=offset,
                limit=limit,
                text_only=record.kind == "text",
            )
        return ReadResult(error="Attachment file not found")

    def _read_storage_file(
        self,
        relative_path: str,
        *,
        record: AttachmentRecord,
        offset: int,
        limit: int,
        text_only: bool,
    ) -> ReadResult:
        try:
            path = self.storage.safe_relative_path(relative_path)
            if text_only:
                text = path.read_text(encoding="utf-8")
                return self._read_text_content(text, record=record, offset=offset, limit=limit)
            encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        except FileNotFoundError:
            return ReadResult(error="Attachment file missing")
        except UnicodeDecodeError:
            return ReadResult(error="Attachment is not utf-8 text")
        except ValueError:
            return ReadResult(error="Attachment path is unsafe")
        return ReadResult(
            file_data={
                "content": encoded,
                "encoding": "base64",
                "modified_at": record.updated_at,
            },
            error=None,
        )

    def _read_text_content(
        self,
        text: str,
        *,
        record: AttachmentRecord,
        offset: int,
        limit: int,
    ) -> ReadResult:
        lines = text.splitlines()
        if offset or limit != 2000:
            text = "\n".join(lines[offset : offset + limit])
        return ReadResult(
            file_data={
                "content": text,
                "encoding": "utf-8",
                "modified_at": record.updated_at,
            },
            error=None,
        )

    def _list_files_recursive(self, path: str | None = None) -> LsResult:
        listed = self.ls(path or "/")
        if listed.error:
            return listed
        files: list[FileInfo] = []
        for info in listed.entries or []:
            if info.get("is_dir"):
                nested = self.ls(info["path"])
                if nested.error:
                    continue
                files.extend(nested.entries or [])
            else:
                files.append(info)
        return LsResult(entries=files, error=None)

    def glob(self, pattern: str, path: str | None = None) -> GlobResult:
        listed = self._list_files_recursive(path)
        if listed.error:
            return GlobResult(matches=[], error=listed.error)
        matches = [
            info
            for info in listed.entries or []
            if fnmatch.fnmatch(info["path"], pattern)
            or fnmatch.fnmatch(f"/attachments{info['path']}", pattern)
        ]
        return GlobResult(matches=matches, error=None)

    def grep(
        self,
        pattern: str,
        path: str | None = None,
        glob: str | None = None,
    ) -> GrepResult:
        listed = self._list_files_recursive(path)
        if listed.error:
            return GrepResult(matches=[], error=listed.error)
        matches: list[GrepMatch] = []
        for info in listed.entries or []:
            info_path = info["path"]
            if glob and not (
                fnmatch.fnmatch(info_path, glob)
                or fnmatch.fnmatch(f"/attachments{info_path}", glob)
            ):
                continue
            read = self.read(info_path, offset=0, limit=200_000)
            if read.error or read.file_data is None:
                continue
            text = read.file_data["content"]
            for line_no, line in enumerate(text.splitlines(), start=1):
                if pattern in line:
                    matches.append(GrepMatch(path=info_path, line=line_no, text=line))
        return GrepResult(matches=matches, error=None)

    def write(self, file_path: str, content: str) -> WriteResult:
        return WriteResult(error=f"Attachments backend is read-only: {file_path}")

    def edit(
        self,
        file_path: str,
        old_string: str,
        new_string: str,
        replace_all: bool = False,
    ) -> EditResult:
        return EditResult(error=f"Attachments backend is read-only: {file_path}")


def _trusted_runtime_identity(runtime: object) -> str:
    server_info = getattr(runtime, "server_info", None)
    user = getattr(server_info, "user", None)
    identity = getattr(user, "identity", None)
    return str(identity or "").strip()


def _runtime_context_value(runtime: object, name: str) -> str:
    context = getattr(runtime, "context", None)
    if isinstance(context, Mapping):
        value = context.get(name)
    else:
        value = getattr(context, name, None)
    return str(value or "").strip()


def _runtime_user_id(runtime: object) -> str:
    identity = _trusted_runtime_identity(runtime)
    if identity:
        return identity
    return _runtime_context_value(runtime, "user_id") or "local-user"


def _runtime_project_id(runtime: object) -> str:
    return _runtime_context_value(runtime, "project_id") or "local-project"


def memories_store_namespace(runtime: object) -> tuple[str, ...]:
    return (_runtime_user_id(runtime), "memories")


def project_store_namespace(runtime: object) -> tuple[str, ...]:
    return (_runtime_user_id(runtime), _runtime_project_id(runtime), "project")


def build_coordinator_backend(
    *,
    attachment_store: AttachmentStore,
    attachment_storage_root: str | Path,
    thread_id: str,
) -> CompositeBackend:
    return CompositeBackend(
        default=StateBackend(),
        routes={
            "/memories/": StoreBackend(namespace=memories_store_namespace),
            "/project/": StoreBackend(namespace=project_store_namespace),
            "/attachments/": AttachmentBlobBackend(
                store=attachment_store,
                storage_root=attachment_storage_root,
                thread_id=thread_id,
            ),
        },
    )
