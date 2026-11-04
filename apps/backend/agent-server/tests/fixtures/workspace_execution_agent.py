"""Deterministic, offline Workspace-run graph used only by cross-service tests.

It exercises the production graph-factory session composition while replacing
only the E2B SDK factory with an in-memory provider boundary fake.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import hashlib
import json
import os
import tempfile
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

from e2b import FileNotFoundException, FileType
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.types import interrupt
from langgraph_sdk.runtime import ServerRuntime

from app.agent.agent import open_workspace_execution
from app.agent.plugin_runtime.composition import get_plugin_runtime_composition
from app.agent.plugin_runtime.run_scope import capture_registry_inputs
from app.agent.plugin_runtime.types import HostSnapshotV2
from app.workspace_runtime.sandbox import lifecycle as lifecycle_module
from app.workspace_runtime.filesystem.helper import (
    MANIFEST_HELPER_MODE_COMMAND,
    MANIFEST_HELPER_PATH,
    MANIFEST_HELPER_ROOT,
)
from app.workspace_runtime.filesystem.sync import (
    MANIFEST_HELPER_COMMAND,
    WORKSPACE_OWNERSHIP_COMMAND,
)


@contextlib.asynccontextmanager
async def _empty_fixture_plugin_selection(thread_id, logical_run_id, *, scope_ref):
    # This isolated fixture owns no installed plugins. Keep the real Auth scope
    # admission, permission freeze and production Workspace factory in service.
    composition = get_plugin_runtime_composition()
    async with composition.writer_lock:
        registry = composition.registry
        await registry.replace(HostSnapshotV2.model_validate({
            "schemaVersion": 2, "hostGeneration": registry.host_generation or "00000000-0000-0000-0000-000000000023",
            "revision": registry.revision + 1, "leaseTtlSeconds": 30,
            "connectors": [], "installations": [], "executionObservations": [],
        }))
    async with capture_registry_inputs(composition, thread_id, logical_run_id, scope_ref=scope_ref) as inputs:
        yield inputs


get_plugin_runtime_composition().capture_scope_inputs = _empty_fixture_plugin_selection


async def _unchanged() -> None:
    return None


class _Files:
    def __init__(self, changed=_unchanged) -> None:
        self._directories = {"/workspace"}
        self._contents: dict[str, bytes] = {}
        self._changed = changed

    @staticmethod
    def _check(path: str, user: str | None = None) -> None:
        if user == "root" and path in {MANIFEST_HELPER_ROOT, MANIFEST_HELPER_PATH}:
            return
        if path != "/workspace" and not path.startswith("/workspace/"):
            raise PermissionError("deterministic fixture only permits /workspace")

    async def exists(self, path: str, *, user: str | None = None) -> bool:
        self._check(path, user)
        return path in self._directories or path in self._contents

    async def remove(self, path: str, *, user: str | None = None) -> None:
        self._check(path)
        prefix = f"{path.rstrip('/')}/"
        self._contents = {
            candidate: content
            for candidate, content in self._contents.items()
            if candidate != path and not candidate.startswith(prefix)
        }
        self._directories = {
            candidate
            for candidate in self._directories
            if candidate != path and not candidate.startswith(prefix)
        }
        await self._changed()

    async def make_dir(self, path: str, *, user: str | None = None) -> None:
        self._check(path, user)
        self._directories.add(path)
        await self._changed()

    async def get_info(self, path: str) -> SimpleNamespace:
        self._check(path)
        if path in self._directories:
            return SimpleNamespace(type=FileType.DIR)
        if path in self._contents:
            return SimpleNamespace(type=FileType.FILE)
        raise FileNotFoundException(path)

    async def write(
        self, path: str, content: bytes, *, user: str | None = None
    ) -> None:
        self._check(path, user)
        if path == "/workspace":
            raise IsADirectoryError(path)
        self._contents[path] = bytes(content)
        await self._changed()

    async def read(self, path: str, *, format: str) -> bytes:
        self._check(path)
        if format != "bytes" or path not in self._contents:
            raise FileNotFoundException(path)
        return self._contents[path]

    def manifest(self) -> str:
        files = [
            {
                "relativePath": path.removeprefix("/workspace/"),
                "sizeBytes": len(content),
                "sha256": hashlib.sha256(content).hexdigest(),
            }
            for path, content in sorted(self._contents.items())
            if path.startswith("/workspace/")
        ]
        return json.dumps({"schemaVersion": 1, "files": files}, separators=(",", ":"))


class _Commands:
    def __init__(self, files: _Files) -> None:
        self._files = files

    async def list(self) -> list[object]:
        return []

    async def kill(self, _pid: int) -> None:
        return None

    async def run(
        self,
        command: str,
        *,
        cwd: str = "/workspace",
        timeout: int = 1800,
        user: str | None = None,
    ) -> SimpleNamespace:
        if user == "root" and command in {
            WORKSPACE_OWNERSHIP_COMMAND,
            MANIFEST_HELPER_MODE_COMMAND,
        }:
            return SimpleNamespace(stdout="", stderr="", exit_code=0)
        if command != MANIFEST_HELPER_COMMAND or cwd != "/workspace" or timeout != 1800:
            return SimpleNamespace(
                stdout="", stderr="unsupported fixture command", exit_code=1
            )
        return SimpleNamespace(stdout=self._files.manifest(), stderr="", exit_code=0)


class _FakeAsyncSandbox:
    _sandboxes: dict[str, _FakeAsyncSandbox] = {}

    def __init__(self, sandbox_id: str) -> None:
        self.sandbox_id = sandbox_id
        self.files = _Files(self._save)
        self.commands = _Commands(self.files)
        self._running = True

    @staticmethod
    def _state_path(sandbox_id: str) -> Path | None:
        root = os.environ.get("PHASE3_TEST_SANDBOX_ROOT")
        if not root:
            return None
        path = Path(root).resolve()
        owner = os.environ.get("PHASE3_TEST_OWNER", "")
        marker = path.parent / ".phase3-workspace-runtime-owner"
        if (
            not owner
            or not path.is_relative_to(Path(tempfile.gettempdir()).resolve())
            or not marker.is_file()
            or marker.read_text(encoding="utf-8") != owner
            or not sandbox_id.startswith(f"phase3-test-{owner}-generation-")
            or any(
                character not in "abcdefghijklmnopqrstuvwxyz0123456789-"
                for character in sandbox_id
            )
        ):
            raise ValueError("fixture sandbox ownership mismatch")
        path.mkdir(exist_ok=True)
        return path / f"{sandbox_id}.json"

    async def _save(self) -> None:
        await asyncio.to_thread(self._save_sync)

    def _save_sync(self) -> None:
        path = self._state_path(self.sandbox_id)
        if path is not None:
            path.write_text(
                json.dumps(
                    {
                        "running": self._running,
                        "directories": sorted(self.files._directories),
                        "contents": {
                            key: base64.b64encode(value).decode("ascii")
                            for key, value in self.files._contents.items()
                        },
                    }
                ),
                encoding="utf-8",
            )

    @classmethod
    async def create(cls, **_kwargs: object) -> _FakeAsyncSandbox:
        owner = os.environ.get("PHASE3_TEST_OWNER", "unknown")
        sandbox = cls(f"phase3-test-{owner}-generation-{uuid4().hex}")
        cls._sandboxes[sandbox.sandbox_id] = sandbox
        await sandbox._save()
        return sandbox

    @classmethod
    async def connect(cls, sandbox_id: str) -> _FakeAsyncSandbox:
        sandbox = cls._sandboxes.get(sandbox_id)
        path = await asyncio.to_thread(cls._state_path, sandbox_id)
        if (
            sandbox is None
            and path is not None
            and await asyncio.to_thread(path.is_file)
        ):
            value = json.loads(
                await asyncio.to_thread(path.read_text, encoding="utf-8")
            )
            sandbox = cls(sandbox_id)
            sandbox._running = value["running"]
            sandbox.files._directories = set(value["directories"])
            sandbox.files._contents = {
                key: base64.b64decode(content)
                for key, content in value["contents"].items()
            }
            cls._sandboxes[sandbox_id] = sandbox
        if sandbox is None:
            raise RuntimeError("fixture generation is unavailable")
        return sandbox

    async def is_running(self) -> bool:
        return self._running

    async def kill(self) -> None:
        self._running = False
        await self._save()


# This fixture replaces only the official E2B SDK factory.  The production
# lifecycle still constructs the supported AsyncE2BSandbox adapter itself.
lifecycle_module.AsyncSandbox = _FakeAsyncSandbox


def _instruction(state: MessagesState) -> str:
    messages = state.get("messages", [])
    if not messages:
        return "noop"
    return str(messages[-1].content)


def _execution_graph(session: Any) -> object:
    async def execute(state: MessagesState) -> dict[str, object]:
        instruction = _instruction(state)
        files = session.managed.sandbox.files
        if instruction == "modify-add-delete":
            await files.write(
                "/workspace/source.txt", b"updated by deterministic graph\n"
            )
            await files.write("/workspace/result.bin", b"\x00\xff\x10\x80")
            await files.remove("/workspace/delete.txt")
        elif instruction == "interrupt-after-modify":
            await files.write("/workspace/source.txt", b"recovered result\n")
            interrupt({"kind": "phase3_explicit_recovery"})
        elif instruction != "noop":
            raise ValueError("unsupported deterministic Workspace instruction")
        await session.finish()
        return {"messages": [AIMessage(content="项目运行已完成")]}

    builder = StateGraph(MessagesState)
    builder.add_node("execute", execute)
    builder.add_edge(START, "execute")
    builder.add_edge("execute", END)
    return builder.compile()


def _introspection_graph() -> object:
    builder = StateGraph(MessagesState)
    builder.add_node("inspect", lambda _state: {})
    builder.add_edge(START, "inspect")
    builder.add_edge("inspect", END)
    return builder.compile()


@contextlib.asynccontextmanager
async def agent(config: RunnableConfig, runtime: ServerRuntime):
    if runtime.execution_runtime is None:
        yield _introspection_graph()
        return
    async with open_workspace_execution(config=config, runtime=runtime) as execution:
        yield _execution_graph(execution.session)
