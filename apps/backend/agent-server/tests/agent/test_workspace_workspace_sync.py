from __future__ import annotations

import asyncio
import hashlib
import json
from dataclasses import dataclass
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.workspace_runtime.filesystem.sync import (
    MAX_UPLOAD_BATCH_BYTES,
    MAX_UPLOAD_BATCH_FILES,
    SnapshotEntry,
    SnapshotPage,
    WorkspaceTaskPage,
    WorkspaceSyncError,
    WorkspaceSynchronizer,
)


def digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


@dataclass
class UploadResponse:
    path: str
    error: str | None = None


@dataclass
class DownloadResponse:
    path: str
    content: bytes | None
    error: str | None = None


class FakeFiles:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, str | None]] = []
        self.writes: list[tuple[str, bytes, str | None]] = []

    async def exists(self, path: str, *, user: str | None = None) -> bool:
        self.calls.append(("exists", path, user))
        return True

    async def remove(self, path: str, *, user: str | None = None) -> None:
        self.calls.append(("remove", path, user))

    async def make_dir(self, path: str, *, user: str | None = None) -> bool:
        self.calls.append(("make_dir", path, user))
        return True

    async def write(
        self, path: str, content: bytes, *, user: str | None = None
    ) -> None:
        self.writes.append((path, content, user))


class FakeSandbox:
    def __init__(self) -> None:
        self.files = FakeFiles()
        self.commands = SimpleNamespace(
            list=self.list_commands,
            kill=self.kill_command,
            run=self.run_command,
        )
        self.command_pids = [17, 23]
        self.killed_pids: list[int] = []
        self.setup_commands: list[tuple[str, str | None]] = []

    async def list_commands(self) -> list[SimpleNamespace]:
        return [SimpleNamespace(pid=pid) for pid in self.command_pids]

    async def kill_command(self, pid: int) -> bool:
        self.killed_pids.append(pid)
        return True

    async def run_command(
        self, command: str, *, user: str | None = None
    ) -> SimpleNamespace:
        self.setup_commands.append((command, user))
        return SimpleNamespace(exit_code=0)


class FakeBackend:
    def __init__(
        self,
        *,
        result_manifest: bytes | None = None,
        manifest_sequence: list[bytes] | None = None,
    ) -> None:
        self.upload_batches: list[list[tuple[str, bytes]]] = []
        self.result_manifest = result_manifest
        self.manifest_sequence = list(manifest_sequence or [])
        self.downloads: dict[str, bytes] = {}

    async def aupload_files(
        self, files: list[tuple[str, bytes]]
    ) -> list[UploadResponse]:
        self.upload_batches.append(files)
        return [UploadResponse(path=path) for path, _content in files]

    async def aexecute(self, command: str) -> SimpleNamespace:
        assert command == "/opt/opendesign/workspace-manifest /workspace"
        if self.manifest_sequence:
            return SimpleNamespace(
                exit_code=0, output=self.manifest_sequence.pop(0).decode()
            )
        assert self.result_manifest is not None
        return SimpleNamespace(exit_code=0, output=self.result_manifest.decode())

    async def adownload_files(self, paths: list[str]) -> list[DownloadResponse]:
        return [
            DownloadResponse(path=path, content=self.downloads.get(path))
            for path in paths
        ]


class FakeApi:
    def __init__(
        self, entries: list[SnapshotEntry], content: dict[object, bytes]
    ) -> None:
        self.entries = entries
        self.content = content
        self.pages: list[int | None] = []
        self.active_downloads = 0
        self.max_active_downloads = 0

    async def list_snapshot_entries(
        self, _snapshot_id: object, cursor: int | None
    ) -> SnapshotPage:
        self.pages.append(cursor)
        start = cursor or 0
        page = self.entries[start : start + 64]
        next_cursor = (
            start + len(page) if start + len(page) < len(self.entries) else None
        )
        return SnapshotPage(entries=tuple(page), next_cursor=next_cursor)

    async def read_snapshot_entry(
        self, _snapshot_id: object, entry_id: object
    ) -> bytes:
        self.active_downloads += 1
        self.max_active_downloads = max(
            self.max_active_downloads, self.active_downloads
        )
        try:
            await asyncio.sleep(0)
            return self.content[entry_id]
        finally:
            self.active_downloads -= 1


class FakeTaskApi:
    def __init__(self, task_id, entries, content) -> None:
        self.task_id = task_id
        self.entries = entries
        self.content = content
        self.reads: list[object] = []

    async def list_workspace_task_entries(self, task_id, cursor):
        assert task_id == self.task_id
        assert cursor is None
        return WorkspaceTaskPage(
            task_id=task_id,
            overlay_version=4,
            entries=tuple(self.entries),
            next_cursor=None,
        )

    async def read_workspace_task_entry(self, task_id, entry_id):
        assert task_id == self.task_id
        self.reads.append(entry_id)
        return self.content[entry_id]


@pytest.mark.asyncio
async def test_seed_uses_fixed_file_apis_and_bounded_batches() -> None:
    snapshot_id = uuid4()
    entries = [
        SnapshotEntry(uuid4(), f"src/{index:03d}.bin", 1, digest(bytes([index % 256])))
        for index in range(MAX_UPLOAD_BATCH_FILES + 1)
    ]
    api = FakeApi(
        entries,
        {item.entry_id: bytes([index % 256]) for index, item in enumerate(entries)},
    )
    sandbox = FakeSandbox()
    expected_manifest = {
        "schemaVersion": 1,
        "files": [
            {
                "relativePath": entry.relative_path,
                "sizeBytes": entry.size_bytes,
                "sha256": entry.sha256,
            }
            for entry in entries
        ],
    }
    backend = FakeBackend(
        manifest_sequence=[
            b'{"schemaVersion":1,"files":[]}',
            json.dumps(expected_manifest).encode(),
        ]
    )

    manifest = await WorkspaceSynchronizer(api).seed(
        snapshot_id=snapshot_id,
        sandbox=sandbox,
        backend=backend,
    )

    assert sandbox.files.calls == [
        ("exists", "/workspace", "root"),
        ("make_dir", "/opt/opendesign", "root"),
        ("exists", "/opt/opendesign/workspace-manifest", "root"),
    ]
    assert sandbox.files.writes == []
    assert sandbox.setup_commands == [("chown user:user /workspace", "root")]
    assert [len(batch) for batch in backend.upload_batches] == [
        MAX_UPLOAD_BATCH_FILES,
        1,
    ]
    assert all(
        len(batch) <= MAX_UPLOAD_BATCH_FILES
        and sum(len(content) for _path, content in batch) <= MAX_UPLOAD_BATCH_BYTES
        for batch in backend.upload_batches
    )
    assert api.max_active_downloads <= 8
    assert tuple(item.relative_path for item in manifest.entries) == tuple(
        sorted(item.relative_path for item in entries)
    )
    assert all(
        "/skills" not in path and "/memories" not in path
        for batch in backend.upload_batches
        for path, _ in batch
    )


@pytest.mark.asyncio
async def test_seed_fails_closed_on_partial_upload_or_bad_snapshot_bytes() -> None:
    entry = SnapshotEntry(uuid4(), "file.txt", 3, digest(b"abc"))
    api = FakeApi([entry], {entry.entry_id: b"wrong"})
    sandbox = FakeSandbox()
    backend = FakeBackend(manifest_sequence=[b'{"schemaVersion":1,"files":[]}'])

    with pytest.raises(WorkspaceSyncError):
        await WorkspaceSynchronizer(api).seed(
            snapshot_id=uuid4(), sandbox=sandbox, backend=backend
        )
    assert backend.upload_batches == []


@pytest.mark.asyncio
async def test_task_prepare_uploads_only_changed_files_and_deletes_tracked_paths() -> None:
    task_id = uuid4()
    current = {
        "schemaVersion": 1,
        "files": [
            {"relativePath": "keep.txt", "sizeBytes": 4, "sha256": digest(b"same")},
            {"relativePath": "delete.txt", "sizeBytes": 3, "sha256": digest(b"old")},
        ],
    }
    desired = {
        "schemaVersion": 1,
        "files": [
            {"relativePath": "keep.txt", "sizeBytes": 4, "sha256": digest(b"same")},
            {"relativePath": "add.txt", "sizeBytes": 3, "sha256": digest(b"new")},
        ],
    }
    add_entry = SnapshotEntry(uuid4(), "add.txt", 3, digest(b"new"))
    keep_entry = SnapshotEntry(uuid4(), "keep.txt", 4, digest(b"same"))
    api = FakeTaskApi(
        task_id,
        [keep_entry, add_entry],
        {keep_entry.entry_id: b"same", add_entry.entry_id: b"new"},
    )
    sandbox = FakeSandbox()
    backend = FakeBackend(
        manifest_sequence=[
            json.dumps(current).encode(),
            json.dumps(desired).encode(),
        ]
    )

    manifest = await WorkspaceSynchronizer(api).prepare_task(
        task_id=task_id,
        sandbox=sandbox,
        backend=backend,
    )

    assert tuple(entry.relative_path for entry in manifest.entries) == (
        "add.txt",
        "keep.txt",
    )
    assert backend.upload_batches == [(("/workspace/add.txt", b"new"),)]
    assert api.reads == [add_entry.entry_id]
    assert ("remove", "/workspace/delete.txt", "root") in sandbox.files.calls
    assert ("remove", "/workspace", "root") not in sandbox.files.calls


@pytest.mark.asyncio
async def test_task_prepare_with_identical_manifest_performs_no_file_transfers() -> None:
    task_id = uuid4()
    content = b"same"
    entry = SnapshotEntry(uuid4(), "src/main.py", len(content), digest(content))
    manifest_data = {
        "schemaVersion": 1,
        "files": [
            {
                "relativePath": entry.relative_path,
                "sizeBytes": entry.size_bytes,
                "sha256": entry.sha256,
            }
        ],
    }
    api = FakeTaskApi(task_id, [entry], {entry.entry_id: content})
    sandbox = FakeSandbox()
    backend = FakeBackend(
        manifest_sequence=[
            json.dumps(manifest_data).encode(),
            json.dumps(manifest_data).encode(),
        ]
    )

    await WorkspaceSynchronizer(api).prepare_task(
        task_id=task_id,
        sandbox=sandbox,
        backend=backend,
    )

    assert backend.upload_batches == []
    assert api.reads == []
    assert not any(call[0] == "remove" and call[1].startswith("/workspace/") for call in sandbox.files.calls)


@pytest.mark.asyncio
async def test_result_quiesces_all_commands_and_rehashes_only_changed_file_bytes() -> (
    None
):
    baseline = SnapshotEntry(uuid4(), "keep.txt", 4, digest(b"same"))
    changed = b"changed\x00"
    result = json.dumps(
        {
            "schemaVersion": 1,
            "files": [
                {
                    "relativePath": "keep.txt",
                    "sizeBytes": len(changed),
                    "sha256": digest(changed),
                },
                {
                    "relativePath": "empty.txt",
                    "sizeBytes": 0,
                    "sha256": digest(b""),
                },
            ],
        }
    ).encode()
    api = FakeApi([baseline], {baseline.entry_id: b"same"})
    sandbox = FakeSandbox()
    backend = FakeBackend(result_manifest=result)
    backend.downloads = {
        "/workspace/keep.txt": changed,
        "/workspace/empty.txt": b"",
    }

    collected = await WorkspaceSynchronizer(api).collect_result(
        snapshot_id=uuid4(),
        baseline_entries=(baseline,),
        sandbox=sandbox,
        backend=backend,
    )

    assert sandbox.killed_pids == [17, 23]
    assert [(item.kind, item.relative_path) for item in collected.operations] == [
        ("add", "empty.txt"),
        ("modify", "keep.txt"),
    ]
    assert collected.content_by_path == {"empty.txt": b"", "keep.txt": changed}
