"""Deterministic, offline Project-run graph used only by cross-service tests.

It exercises the production graph-factory session composition while replacing
only the E2B SDK factory with an in-memory provider boundary fake.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

from e2b import FileNotFoundException, FileType
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.types import interrupt
from langgraph_sdk.runtime import ServerRuntime

from app.agent.agent import open_project_execution
from app.project_runtime.sandbox import lifecycle as lifecycle_module
from app.project_runtime.workspace.sync import MANIFEST_HELPER_COMMAND


class _Files:
    def __init__(self) -> None:
        self._directories = {"/workspace"}
        self._contents: dict[str, bytes] = {}

    @staticmethod
    def _check(path: str) -> None:
        if path != "/workspace" and not path.startswith("/workspace/"):
            raise PermissionError("deterministic fixture only permits /workspace")

    async def exists(self, path: str) -> bool:
        self._check(path)
        return path in self._directories or path in self._contents

    async def remove(self, path: str) -> None:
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

    async def make_dir(self, path: str) -> None:
        self._check(path)
        self._directories.add(path)

    async def get_info(self, path: str) -> SimpleNamespace:
        self._check(path)
        if path in self._directories:
            return SimpleNamespace(type=FileType.DIR)
        if path in self._contents:
            return SimpleNamespace(type=FileType.FILE)
        raise FileNotFoundException(path)

    async def write(self, path: str, content: bytes) -> None:
        self._check(path)
        if path == "/workspace":
            raise IsADirectoryError(path)
        self._contents[path] = bytes(content)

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
        ]
        return json.dumps({"schemaVersion": 1, "files": files}, separators=(",", ":"))


class _Commands:
    def __init__(self, files: _Files) -> None:
        self._files = files

    async def list(self) -> list[object]:
        return []

    async def kill(self, _pid: int) -> None:
        return None

    async def run(self, command: str, *, cwd: str, timeout: int) -> SimpleNamespace:
        if command != MANIFEST_HELPER_COMMAND or cwd != "/workspace" or timeout != 1800:
            return SimpleNamespace(
                stdout="", stderr="unsupported fixture command", exit_code=1
            )
        return SimpleNamespace(stdout=self._files.manifest(), stderr="", exit_code=0)


class _FakeAsyncSandbox:
    _sandboxes: dict[str, _FakeAsyncSandbox] = {}

    def __init__(self, sandbox_id: str) -> None:
        self.sandbox_id = sandbox_id
        self.files = _Files()
        self.commands = _Commands(self.files)
        self._running = True

    @classmethod
    async def create(cls, **_kwargs: object) -> _FakeAsyncSandbox:
        owner = os.environ.get("PHASE3_TEST_OWNER", "unknown")
        sandbox = cls(f"phase3-test-{owner}-generation-{uuid4().hex}")
        cls._sandboxes[sandbox.sandbox_id] = sandbox
        return sandbox

    @classmethod
    async def connect(cls, sandbox_id: str) -> _FakeAsyncSandbox:
        sandbox = cls._sandboxes.get(sandbox_id)
        if sandbox is None:
            raise RuntimeError("fixture generation is unavailable")
        return sandbox

    async def is_running(self) -> bool:
        return self._running

    async def kill(self) -> None:
        self._running = False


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
            raise ValueError("unsupported deterministic Project instruction")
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
    async with open_project_execution(config=config, runtime=runtime) as session:
        yield _execution_graph(session)
