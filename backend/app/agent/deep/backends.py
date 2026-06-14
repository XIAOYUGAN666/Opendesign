from __future__ import annotations

import fnmatch
from collections.abc import Mapping
from pathlib import Path
from typing import Any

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

from app.attachments.models import AttachmentRecord
from app.attachments.storage import AttachmentStorage
from app.attachments.store import AttachmentStore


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

    def _path_for_record(self, record: AttachmentRecord, *, rooted: bool) -> str:
        safe_name = record.display_name.replace("/", "_").replace("\\", "_")
        if rooted:
            return f"/attachments/{record.attachment_id}/{safe_name}"
        return f"/{record.attachment_id}/{safe_name}"

    def _record_for_path(self, file_path: str) -> AttachmentRecord | None:
        parts = [part for part in file_path.strip().split("/") if part]
        if len(parts) >= 3 and parts[0] == "attachments":
            attachment_id = parts[1]
        elif len(parts) >= 2:
            attachment_id = parts[0]
        else:
            return None

        for record in self._records():
            if record.attachment_id == attachment_id:
                return record
        return None

    def ls(self, path: str) -> LsResult:
        normalized = path.rstrip("/")
        if normalized in {"", "/"}:
            rooted = False
        elif normalized == "/attachments":
            rooted = True
        else:
            return LsResult(entries=[], error=f"Unsupported attachments path: {path}")

        entries: list[FileInfo] = []
        for record in self._records():
            entries.append(
                FileInfo(
                    path=self._path_for_record(record, rooted=rooted),
                    is_dir=False,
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
        record = self._record_for_path(file_path)
        if record is None:
            return ReadResult(error="Attachment not found")
        if record.status == "deleted":
            return ReadResult(error="Attachment deleted")
        if not record.extracted_text_path:
            return ReadResult(error="Attachment has no extracted text")
        try:
            text_path = self.storage.safe_relative_path(record.extracted_text_path)
            text = text_path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return ReadResult(error="Attachment text file missing")
        except ValueError:
            return ReadResult(error="Attachment path is unsafe")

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

    def glob(self, pattern: str, path: str | None = None) -> GlobResult:
        listed = self.ls(path or "/")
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
        listed = self.ls(path or "/")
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


def build_deep_agent_backend(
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
