from __future__ import annotations

import asyncio
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol
from uuid import UUID

from langchain_e2b import AsyncE2BSandbox

from app.workspace_runtime.filesystem.helper import (
    MANIFEST_HELPER_MODE_COMMAND,
    MANIFEST_HELPER_PATH,
    MANIFEST_HELPER_ROOT,
    MANIFEST_HELPER_SOURCE,
)
from app.workspace_runtime.filesystem.manifest import (
    WorkspaceManifest,
    WorkspaceManifestEntry,
    WorkspaceManifestError,
    WorkspaceManifestOperation,
    compare_manifests,
    parse_result_manifest,
    verify_content,
)

WORKSPACE_ROOT = "/workspace"
WORKSPACE_FILESYSTEM_USER = "root"
WORKSPACE_OWNERSHIP_COMMAND = "chown user:user /workspace"
MANIFEST_HELPER_COMMAND = "/opt/opendesign/workspace-manifest /workspace"
MAX_DOWNLOAD_CONCURRENCY = 8
MAX_UPLOAD_BATCH_FILES = 64
MAX_UPLOAD_BATCH_BYTES = 16 * 1024 * 1024


class WorkspaceSyncError(RuntimeError):
    """A workspace transfer or untrusted sandbox result was unsafe."""


@dataclass(frozen=True, slots=True)
class SnapshotEntry:
    entry_id: UUID
    relative_path: str
    size_bytes: int
    sha256: str

    def manifest_entry(self) -> WorkspaceManifestEntry:
        return WorkspaceManifestEntry(
            relative_path=self.relative_path,
            size_bytes=self.size_bytes,
            sha256=self.sha256,
        )


@dataclass(frozen=True, slots=True)
class SnapshotPage:
    entries: tuple[SnapshotEntry, ...]
    next_cursor: int | None


@dataclass(frozen=True, slots=True)
class WorkspaceTaskPage:
    task_id: UUID
    overlay_version: int
    entries: tuple[SnapshotEntry, ...]
    next_cursor: int | None


@dataclass(frozen=True, slots=True)
class CollectedWorkspaceResult:
    operations: tuple[WorkspaceManifestOperation, ...]
    content_by_path: Mapping[str, bytes]


class SnapshotApi(Protocol):
    async def list_snapshot_entries(
        self, snapshot_id: UUID, cursor: int | None
    ) -> SnapshotPage: ...

    async def read_snapshot_entry(self, snapshot_id: UUID, entry_id: UUID) -> bytes: ...

    async def list_workspace_task_entries(
        self, task_id: UUID, cursor: int | None
    ) -> WorkspaceTaskPage: ...

    async def read_workspace_task_entry(self, task_id: UUID, entry_id: UUID) -> bytes: ...


class WorkspaceSynchronizer:
    def __init__(self, api: SnapshotApi) -> None:
        self._api = api

    async def seed(
        self,
        *,
        snapshot_id: UUID,
        sandbox: Any,
        backend: AsyncE2BSandbox,
    ) -> WorkspaceManifest:
        entries = await self._read_all_snapshot_entries(snapshot_id)
        manifest = WorkspaceManifest.from_entries(
            tuple(entry.manifest_entry() for entry in entries)
        )
        by_path = {entry.relative_path: entry for entry in entries}
        await self._ensure_workspace(sandbox)
        current = await self._read_workspace_manifest(backend)
        operations = compare_manifests(current, manifest)
        changed_entries = tuple(
            by_path[operation.relative_path]
            for operation in operations
            if operation.kind in {"add", "modify"}
        )
        contents = await self._download_snapshot_entries(snapshot_id, changed_entries)
        ordered_files = [
            (f"{WORKSPACE_ROOT}/{relative_path}", contents[relative_path])
            for relative_path in sorted(contents)
        ]
        for operation in operations:
            if operation.kind == "delete":
                try:
                    await sandbox.files.remove(
                        f"{WORKSPACE_ROOT}/{operation.relative_path}",
                        user=WORKSPACE_FILESYSTEM_USER,
                    )
                except Exception as error:
                    raise WorkspaceSyncError("workspace delta deletion failed") from error
        for batch in _batches(ordered_files):
            responses = await backend.aupload_files(batch)
            _validate_transfer_responses(responses, [path for path, _content in batch])
        # Re-check every content plane response before the manifest becomes a
        # baseline for an execution session.
        for relative_path, content in contents.items():
            try:
                verify_content(by_path[relative_path].manifest_entry(), content)
            except WorkspaceManifestError as error:
                raise WorkspaceSyncError("snapshot content is invalid") from error
        verified = await self._read_workspace_manifest(backend)
        if verified != manifest:
            raise WorkspaceSyncError("workspace delta did not match snapshot manifest")
        return manifest

    async def prepare_task(
        self,
        *,
        task_id: UUID,
        sandbox: Any,
        backend: AsyncE2BSandbox,
        effective_entries: tuple[SnapshotEntry, ...] | None = None,
    ) -> WorkspaceManifest:
        """Reconcile the managed mirror with the API's effective Task manifest."""

        entries = (
            (await self._read_all_task_entries(task_id)).entries
            if effective_entries is None
            else effective_entries
        )
        desired = WorkspaceManifest.from_entries(
            tuple(entry.manifest_entry() for entry in entries)
        )
        by_path = {entry.relative_path: entry for entry in entries}
        await self._ensure_workspace(sandbox)
        current = await self._read_workspace_manifest(backend)
        operations = compare_manifests(current, desired)

        content_by_path: dict[str, bytes] = {}
        for operation in operations:
            if operation.kind == "delete":
                continue
            entry = by_path.get(operation.relative_path)
            if entry is None:
                raise WorkspaceSyncError("task manifest changed during synchronization")
            content = await self._api.read_workspace_task_entry(task_id, entry.entry_id)
            try:
                verify_content(entry.manifest_entry(), content)
            except WorkspaceManifestError as error:
                raise WorkspaceSyncError("task content is invalid") from error
            content_by_path[entry.relative_path] = content

        for operation in operations:
            if operation.kind == "delete":
                try:
                    await sandbox.files.remove(
                        f"{WORKSPACE_ROOT}/{operation.relative_path}",
                        user=WORKSPACE_FILESYSTEM_USER,
                    )
                except Exception as error:
                    raise WorkspaceSyncError("workspace delta deletion failed") from error
        changed_files = [
            (f"{WORKSPACE_ROOT}/{path}", content)
            for path, content in sorted(content_by_path.items())
        ]
        for batch in _batches(changed_files):
            responses = await backend.aupload_files(batch)
            _validate_transfer_responses(responses, [path for path, _ in batch])

        verified = await self._read_workspace_manifest(backend)
        if verified != desired:
            raise WorkspaceSyncError("workspace delta did not match task manifest")
        return desired

    async def _read_all_task_entries(
        self, task_id: UUID
    ) -> WorkspaceTaskPage:
        cursor: int | None = None
        entries: list[SnapshotEntry] = []
        overlay_version: int | None = None
        seen_cursors: set[int] = set()
        while True:
            page = await self._api.list_workspace_task_entries(task_id, cursor)
            if page.task_id != task_id or (
                overlay_version is not None and page.overlay_version != overlay_version
            ):
                raise WorkspaceSyncError("task manifest changed during pagination")
            overlay_version = page.overlay_version
            entries.extend(page.entries)
            if page.next_cursor is None:
                return WorkspaceTaskPage(
                    task_id=task_id,
                    overlay_version=overlay_version,
                    entries=tuple(entries),
                    next_cursor=None,
                )
            if page.next_cursor in seen_cursors:
                raise WorkspaceSyncError("task pagination did not advance")
            seen_cursors.add(page.next_cursor)
            cursor = page.next_cursor

    @staticmethod
    async def _ensure_workspace(sandbox: Any) -> None:
        try:
            if not await sandbox.files.exists(
                WORKSPACE_ROOT, user=WORKSPACE_FILESYSTEM_USER
            ):
                await sandbox.files.make_dir(
                    WORKSPACE_ROOT, user=WORKSPACE_FILESYSTEM_USER
                )
            await sandbox.files.make_dir(
                MANIFEST_HELPER_ROOT, user=WORKSPACE_FILESYSTEM_USER
            )
            if not await sandbox.files.exists(
                MANIFEST_HELPER_PATH, user=WORKSPACE_FILESYSTEM_USER
            ):
                await sandbox.files.write(
                    MANIFEST_HELPER_PATH,
                    MANIFEST_HELPER_SOURCE,
                    user=WORKSPACE_FILESYSTEM_USER,
                )
                helper_mode = await sandbox.commands.run(
                    MANIFEST_HELPER_MODE_COMMAND,
                    user=WORKSPACE_FILESYSTEM_USER,
                )
                if getattr(helper_mode, "exit_code", None) != 0:
                    raise RuntimeError("workspace manifest helper installation failed")
            ownership = await sandbox.commands.run(
                WORKSPACE_OWNERSHIP_COMMAND,
                user=WORKSPACE_FILESYSTEM_USER,
            )
            if getattr(ownership, "exit_code", None) != 0:
                raise RuntimeError("workspace ownership normalization failed")
        except Exception as error:
            raise WorkspaceSyncError("workspace preparation failed") from error

    @staticmethod
    async def _read_workspace_manifest(backend: AsyncE2BSandbox) -> WorkspaceManifest:
        execution = await backend.aexecute(MANIFEST_HELPER_COMMAND)
        if getattr(execution, "exit_code", None) != 0:
            raise WorkspaceSyncError("workspace manifest helper failed")
        output = getattr(execution, "output", None)
        if not isinstance(output, str):
            raise WorkspaceSyncError("workspace manifest helper returned invalid output")
        try:
            return parse_result_manifest(output.encode("utf-8"))
        except WorkspaceManifestError as error:
            raise WorkspaceSyncError("workspace manifest is invalid") from error

    async def collect_result(
        self,
        *,
        snapshot_id: UUID,
        baseline_entries: tuple[SnapshotEntry, ...],
        sandbox: Any,
        backend: AsyncE2BSandbox,
    ) -> CollectedWorkspaceResult:
        del snapshot_id
        await self._quiesce(sandbox)
        execution = await backend.aexecute(MANIFEST_HELPER_COMMAND)
        if getattr(execution, "exit_code", None) != 0:
            raise WorkspaceSyncError("workspace manifest helper failed")
        output = getattr(execution, "output", None)
        if not isinstance(output, str):
            raise WorkspaceSyncError(
                "workspace manifest helper returned invalid output"
            )
        try:
            result = parse_result_manifest(output.encode("utf-8"))
            baseline = WorkspaceManifest.from_entries(
                tuple(entry.manifest_entry() for entry in baseline_entries)
            )
        except WorkspaceManifestError as error:
            raise WorkspaceSyncError("workspace result manifest is invalid") from error
        operations = compare_manifests(baseline, result)
        content_by_path = await self._download_changed_result_content(
            backend=backend,
            result=result,
            operations=operations,
        )
        return CollectedWorkspaceResult(
            operations=operations, content_by_path=content_by_path
        )

    async def _read_all_snapshot_entries(
        self, snapshot_id: UUID
    ) -> tuple[SnapshotEntry, ...]:
        cursor: int | None = None
        entries: list[SnapshotEntry] = []
        seen_cursors: set[int] = set()
        while True:
            page = await self._api.list_snapshot_entries(snapshot_id, cursor)
            entries.extend(page.entries)
            if page.next_cursor is None:
                return tuple(entries)
            if page.next_cursor in seen_cursors:
                raise WorkspaceSyncError("snapshot pagination did not advance")
            seen_cursors.add(page.next_cursor)
            cursor = page.next_cursor

    async def _download_snapshot_entries(
        self, snapshot_id: UUID, entries: tuple[SnapshotEntry, ...]
    ) -> dict[str, bytes]:
        semaphore = asyncio.Semaphore(MAX_DOWNLOAD_CONCURRENCY)

        async def download(entry: SnapshotEntry) -> tuple[str, bytes]:
            async with semaphore:
                content = await self._api.read_snapshot_entry(
                    snapshot_id, entry.entry_id
                )
            try:
                verify_content(entry.manifest_entry(), content)
            except WorkspaceManifestError as error:
                raise WorkspaceSyncError("snapshot content is invalid") from error
            return entry.relative_path, content

        downloaded = await asyncio.gather(*(download(entry) for entry in entries))
        return dict(downloaded)

    @staticmethod
    async def _quiesce(sandbox: Any) -> None:
        try:
            commands = await sandbox.commands.list()
            await asyncio.gather(
                *(sandbox.commands.kill(command.pid) for command in commands)
            )
        except Exception as error:
            raise WorkspaceSyncError("workspace command quiesce failed") from error

    @staticmethod
    async def _download_changed_result_content(
        *,
        backend: AsyncE2BSandbox,
        result: WorkspaceManifest,
        operations: tuple[WorkspaceManifestOperation, ...],
    ) -> dict[str, bytes]:
        needed = [
            result.by_path[operation.relative_path]
            for operation in operations
            if operation.kind in {"add", "modify"}
        ]
        content_by_path: dict[str, bytes] = {}
        for batch in _batches(
            [
                (f"{WORKSPACE_ROOT}/{entry.relative_path}", b"\0" * entry.size_bytes)
                for entry in needed
            ]
        ):
            paths = [path for path, _placeholder in batch]
            responses = await backend.adownload_files(paths)
            _validate_transfer_responses(responses, paths)
            for entry, response in zip(
                [
                    result.by_path[path.removeprefix(f"{WORKSPACE_ROOT}/")]
                    for path in paths
                ],
                responses,
                strict=True,
            ):
                content = getattr(response, "content", None)
                if not isinstance(content, bytes):
                    raise WorkspaceSyncError("workspace download content is invalid")
                try:
                    verify_content(entry, content)
                except WorkspaceManifestError as error:
                    raise WorkspaceSyncError(
                        "workspace download content is invalid"
                    ) from error
                content_by_path[entry.relative_path] = content
        return content_by_path


def _batches(
    files: Sequence[tuple[str, bytes]],
) -> tuple[tuple[tuple[str, bytes], ...], ...]:
    batches: list[tuple[tuple[str, bytes], ...]] = []
    current: list[tuple[str, bytes]] = []
    current_size = 0
    for file in files:
        size = len(file[1])
        if size > MAX_UPLOAD_BATCH_BYTES:
            raise WorkspaceSyncError("workspace transfer file exceeds batch limit")
        if current and (
            len(current) >= MAX_UPLOAD_BATCH_FILES
            or current_size + size > MAX_UPLOAD_BATCH_BYTES
        ):
            batches.append(tuple(current))
            current = []
            current_size = 0
        current.append(file)
        current_size += size
    if current:
        batches.append(tuple(current))
    return tuple(batches)


def _validate_transfer_responses(
    responses: Sequence[Any], expected_paths: Sequence[str]
) -> None:
    if len(responses) != len(expected_paths):
        raise WorkspaceSyncError("workspace transfer response count is invalid")
    for response, expected_path in zip(responses, expected_paths, strict=True):
        if (
            getattr(response, "path", None) != expected_path
            or getattr(response, "error", None) is not None
        ):
            raise WorkspaceSyncError("workspace transfer response is invalid")
