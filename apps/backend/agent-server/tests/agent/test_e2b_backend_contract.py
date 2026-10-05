from __future__ import annotations

import asyncio
from dataclasses import dataclass
from types import SimpleNamespace
from typing import cast

import pytest
from deepagents.backends import CompositeBackend
import e2b
from e2b import AsyncSandbox
from langchain_e2b import AsyncE2BSandbox


@dataclass
class FakeFileInfo:
    type: e2b.FileType


class FakeFiles:
    def __init__(self) -> None:
        self.contents: dict[str, bytes] = {}
        self.directories: set[str] = set()
        self.writes: list[str] = []
        self.write_started = asyncio.Event()
        self.wait_on_first_write = False

    async def get_info(self, path: str) -> FakeFileInfo:
        if path in self.directories:
            return FakeFileInfo(e2b.FileType.DIR)
        if path in self.contents:
            return FakeFileInfo(e2b.FileType.FILE)
        raise e2b.FileNotFoundException("missing")

    async def read(self, path: str, *, format: str) -> bytes:
        assert format == "bytes"
        if path not in self.contents:
            raise e2b.FileNotFoundException("missing")
        return self.contents[path]

    async def write(self, path: str, content: bytes) -> None:
        self.writes.append(path)
        self.write_started.set()
        if self.wait_on_first_write:
            await asyncio.Event().wait()
        self.contents[path] = content


class FakeCommands:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, int]] = []
        self.timeout = False

    async def run(self, command: str, *, cwd: str, timeout: int) -> SimpleNamespace:
        self.calls.append((command, cwd, timeout))
        if self.timeout:
            raise e2b.TimeoutException("timed out")
        return SimpleNamespace(stdout="stdout", stderr="", exit_code=0)


class FakeAsyncSandbox:
    sandbox_id = "phase0-fake"

    def __init__(self) -> None:
        self.commands = FakeCommands()
        self.files = FakeFiles()


@pytest.mark.asyncio
async def test_async_transfer_preserves_binary_bytes_and_input_order() -> None:
    remote = FakeAsyncSandbox()
    backend = AsyncE2BSandbox(sandbox=cast(AsyncSandbox, remote), workdir="/workspace")
    payload = b"\x00\xffOpenDesign\r\n"

    uploaded = await backend.aupload_files(
        [("/workspace/data.bin", payload), ("relative.bin", b"rejected")]
    )
    downloaded = await backend.adownload_files(["/workspace/data.bin", "relative.bin"])

    assert [(item.path, item.error) for item in uploaded] == [
        ("/workspace/data.bin", None),
        ("relative.bin", "invalid_path"),
    ]
    assert downloaded[0].content == payload
    assert downloaded[1].error == "invalid_path"


def test_async_e2b_is_accepted_as_composite_default() -> None:
    remote = FakeAsyncSandbox()
    workspace = AsyncE2BSandbox(sandbox=cast(AsyncSandbox, remote))
    composite = CompositeBackend(default=workspace, routes={})
    assert composite.default is workspace


@pytest.mark.asyncio
async def test_async_execution_uses_workdir_and_maps_timeout() -> None:
    remote = FakeAsyncSandbox()
    backend = AsyncE2BSandbox(
        sandbox=cast(AsyncSandbox, remote), workdir="/workspace", timeout=12
    )

    response = await backend.aexecute("pwd")

    assert response.exit_code == 0
    assert remote.commands.calls == [("pwd", "/workspace", 12)]
    remote.commands.timeout = True
    timed_out = await backend.aexecute("sleep 1", timeout=3)
    assert timed_out.exit_code != 0
    assert "timed out after 3 seconds" in timed_out.output


@pytest.mark.asyncio
async def test_async_transfer_maps_file_errors_and_propagates_cancellation() -> None:
    remote = FakeAsyncSandbox()
    remote.files.directories.add("/workspace/directory")
    backend = AsyncE2BSandbox(sandbox=cast(AsyncSandbox, remote))

    downloads = await backend.adownload_files(
        ["/missing", "/workspace/directory", "relative"]
    )
    assert [item.error for item in downloads] == [
        "file_not_found",
        "is_directory",
        "invalid_path",
    ]

    remote.files.wait_on_first_write = True
    upload = asyncio.create_task(
        backend.aupload_files([("/first", b"first"), ("/second", b"second")])
    )
    await remote.files.write_started.wait()
    upload.cancel()
    with pytest.raises(asyncio.CancelledError):
        await upload
    assert remote.files.writes == ["/first"]
