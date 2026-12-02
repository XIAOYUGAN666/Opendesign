from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from hashlib import sha256
from pathlib import PureWindowsPath
from typing import Any
from uuid import uuid4

from deepagents.backends.protocol import (
    EditResult,
    ExecuteResponse,
    FileData,
    FileInfo,
    GlobResult,
    GrepMatch,
    GrepResult,
    LsResult,
    ReadResult,
    SandboxBackendProtocol,
    WriteResult,
)
from langchain_core.messages import ToolMessage
from pydantic import ValidationError

from src.agent.execution.attachments import NativeAttachmentInputs
from src.agent.execution.contracts_generated import (
    Action1,
    Action2,
    Action3,
    Action4,
    Action5,
    Action6,
    Action7,
    CommandRule,
    ExecutionEvent1,
    OpenSession,
    PreparedExecution,
    RequestedScope1,
    RequestedScope2,
    RequestedScope3,
    ScopeRule,
)
from src.agent.execution.runner_client import LocalExecutionError
from src.agent.execution.session import NativeAction, NativeResult, NativeRunSession, NetworkReview
from src.agent.permission_profile.rules import (
    CommandRuleInput,
    NetworkRuleInput,
    WorkspacePermissionRule,
)
from src.agent.runtime.run_context import EffectiveRunContext
from src.agent.tools.request_permissions import EXECUTE_OUTSIDE_SANDBOX


def workspace_path(path: str) -> str:
    if path in {"/", "/workspace"}:
        return "."
    return path.removeprefix("/workspace/")


def powershell_action(command: str) -> Action1:
    return Action1(
        kind="command",
        argv=[
            "powershell.exe",
            "-NoLogo",
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            command,
        ],
    )


def native_action_for(tool_call: dict[str, Any]) -> NativeAction | None:
    args = tool_call["args"]
    name = tool_call["name"]
    if name in {"ls", "read_file", "glob", "grep"}:
        chosen = args.get("file_path") if name == "read_file" else args.get("path")
        path = chosen or "/workspace"
        from src.agent.graphs.backend.factory import is_local_backend_path

        if is_local_backend_path(path):
            return None
        if name == "ls":
            return Action2(kind="list", path=workspace_path(path))
        if name == "glob":
            return Action6(kind="glob", path=workspace_path(path), pattern=args["pattern"])
        if name == "grep":
            return Action7(kind="grep", path=workspace_path(path), pattern=args["pattern"], glob=args.get("glob"), maxCount=None)
        return Action3(kind="read", path=workspace_path(path))
    if name in {"execute", EXECUTE_OUTSIDE_SANDBOX}:
        return powershell_action(args["command"])
    if name == "write_file":
        return Action4(kind="write", path=workspace_path(args["file_path"]), content=args["content"], expectedDigest=None)
    if name == "edit_file":
        return Action5(kind="edit", path=workspace_path(args["file_path"]), oldString=args["old_string"],
                       newString=args["new_string"], replaceAll=args.get("replace_all", False))
    return None


async def absolute_file_result(
    backend: NativeWorkspaceBackend, action: NativeAction, tool_call: dict[str, Any]
) -> ToolMessage | None:
    if not isinstance(action, (Action2, Action3, Action4, Action5)):
        return None
    path = PureWindowsPath(action.path)
    if not path.is_absolute():
        return None
    args = tool_call["args"]
    if isinstance(action, Action2):
        listing = await backend.als(action.path)
        error = listing.error
        result = "\n".join(PureWindowsPath(item["path"]).name for item in listing.entries or [])
    elif isinstance(action, Action3):
        reading = await backend.aread(action.path, args.get("offset", 0), args.get("limit", 2000))
        error = reading.error
        result = reading.file_data["content"] if reading.file_data else ""
    elif isinstance(action, Action4):
        writing = await backend.awrite(action.path, action.content)
        error = writing.error
        result = f"已保存 {path.name}"
    else:
        editing = await backend.aedit(action.path, action.old_string, action.new_string, action.replace_all)
        error = editing.error
        result = f"已修改 {path.name}"
    return ToolMessage(
        name=tool_call["name"], tool_call_id=tool_call["id"],
        content=error or result, status="error" if error else "success",
    )


async def deny_network(_request: ExecutionEvent1) -> bool:
    return False


@dataclass(frozen=True, slots=True)
class NativeDispatch:
    action: NativeAction
    prepared: PreparedExecution
    approved: bool
    review_network: NetworkReview


_dispatch: ContextVar[NativeDispatch | None] = ContextVar("native_tool_dispatch", default=None)


@contextmanager
def bind_native_dispatch(value: NativeDispatch) -> Iterator[None]:
    token = _dispatch.set(value)
    try:
        yield
    finally:
        _dispatch.reset(token)


class NativeWorkspaceScope:
    def __init__(
        self,
        effective: EffectiveRunContext,
        rules: tuple[WorkspacePermissionRule, ...] = (),
    ) -> None:
        self.effective_run_context = effective
        command_rules: list[CommandRule] = []
        scope_rules: list[ScopeRule] = []
        for entry in rules:
            rule = entry.rule
            if isinstance(rule, CommandRuleInput):
                command_rules.append(CommandRule(prefix=list(rule.prefix), decision=rule.decision))
                continue
            scope: RequestedScope1 | RequestedScope2 | RequestedScope3
            if isinstance(rule, NetworkRuleInput):
                scope = RequestedScope3(
                    kind="network", protocol=rule.protocol, host=rule.host, port=rule.port,
                )
            elif rule.kind == "write":
                scope = RequestedScope1(kind="write", path=rule.path)
            else:
                scope = RequestedScope2(kind="read", path=rule.path)
            scope_rules.append(ScopeRule(scope=scope, decision=rule.decision))
        self.native = NativeRunSession(
            OpenSession(
                threadId=effective.thread_id,
                logicalRunId=effective.logical_run_id,
                workspaceId=effective.workspace_id,
                bindingVersion=effective.workspace_binding_version,
                profile=effective.permission_profile,
                commandRules=command_rules,
                networkRules=[],
                scopeRules=scope_rules,
            )
        )
        self.backend = NativeWorkspaceBackend(self.native)
        self.inputs: NativeAttachmentInputs | None = None

    async def command_inputs(self, action: NativeAction) -> str | None:
        if isinstance(action, Action1) and self.inputs is not None:
            from src.agent.attachments.client import AttachmentError

            try:
                return await self.inputs.prepare()
            except (AttachmentError, OSError, ValueError) as error:
                raise LocalExecutionError("ATTACHMENT_UNREADABLE") from error
        return None

    async def finish(self) -> None:
        try:
            await self.native.close()
        finally:
            if self.inputs is not None:
                await self.inputs.close()


class NativeWorkspaceBackend(SandboxBackendProtocol):
    def __init__(self, session: NativeRunSession) -> None:
        self._session = session

    @property
    def id(self) -> str:
        return "local-execution"

    async def _run(self, action: NativeAction) -> NativeResult:
        dispatch = _dispatch.get()
        if dispatch is not None and dispatch.action == action:
            return await self._session.dispatch(
                dispatch.prepared, approved=dispatch.approved, review=dispatch.review_network
            )
        if not isinstance(action, (Action2, Action3, Action6, Action7)):
            raise LocalExecutionError("PERMISSION_REVIEW_REQUIRED")
        prepared = await self._session.prepare(sha256(uuid4().bytes).hexdigest(), action)
        if prepared.decision != "allow":
            raise LocalExecutionError("PERMISSION_REVIEW_REQUIRED")
        return await self._session.dispatch(prepared, approved=False, review=deny_network)

    async def als(self, path: str) -> LsResult:
        result = await self._run(Action2(kind="list", path=workspace_path(path)))
        if result.state != "succeeded":
            return LsResult(error=result.output or "无法读取文件夹。")
        items = json.loads(result.output)
        return LsResult(
            entries=[
                FileInfo(path=path.rstrip("/") + "/" + name, is_dir=name.endswith("/"))
                for name in items
            ]
        )

    async def aread(self, file_path: str, offset: int = 0, limit: int = 2000) -> ReadResult:
        if limit <= 0:
            return ReadResult(no_lines_requested=True)
        result = await self._run(Action3(kind="read", path=workspace_path(file_path)))
        if result.state != "succeeded":
            return ReadResult(error=result.output or "无法读取文件。")
        lines = result.output.splitlines()
        window = lines[offset : offset + limit]
        file_data = FileData(content="\n".join(window), encoding="utf-8")
        if not window:
            return ReadResult(file_data=file_data)
        end = offset + len(window)
        return ReadResult(
            file_data=file_data,
            total_lines=len(lines),
            start_line=offset + 1,
            end_line=end,
            next_offset=end if end < len(lines) else None,
        )

    async def awrite(self, file_path: str, content: str) -> WriteResult:
        from src.agent.middleware.file_change import (
            NativeMutationEvidence,
            record_native_file_change,
        )

        result = await self._run(
            Action4(
                kind="write", path=workspace_path(file_path), content=content, expectedDigest=None
            )
        )
        if result.state != "succeeded":
            return WriteResult(error=result.output or "无法保存文件。")
        try:
            evidence = NativeMutationEvidence.model_validate_json(result.output)
        except ValidationError:
            pass
        else:
            record_native_file_change(file_path, "write", evidence)
        return WriteResult(path=file_path)

    async def aedit(
        self, file_path: str, old_string: str, new_string: str, replace_all: bool = False
    ) -> EditResult:
        from src.agent.middleware.file_change import (
            NativeMutationEvidence,
            record_native_file_change,
        )

        after = await self._run(Action5(kind="edit", path=workspace_path(file_path), oldString=old_string,
                                        newString=new_string, replaceAll=replace_all))
        if after.state != "succeeded":
            return EditResult(error=after.output or "无法修改文件。")
        try:
            evidence = NativeMutationEvidence.model_validate_json(after.output)
        except ValidationError:
            return EditResult(path=file_path)
        record_native_file_change(file_path, "edit", evidence)
        return EditResult(path=file_path, occurrences=evidence.occurrences)

    async def aexecute(self, command: str, *, timeout: int | None = None) -> ExecuteResponse:
        result = await self._run(powershell_action(command))
        return ExecuteResponse(output=result.output, exit_code=result.exit_code)

    async def aglob(self, pattern: str, path: str | None = None) -> GlobResult:
        base = path or "/workspace"
        result = await self._run(Action6(kind="glob", path=workspace_path(base), pattern=pattern))
        if result.state != "succeeded":
            return GlobResult(error=result.output or "无法查找文件。")
        return GlobResult(matches=[
            FileInfo(path=base.rstrip("/") + "/" + name, is_dir=False)
            for name in json.loads(result.output)
        ])

    async def agrep(
        self, pattern: str, path: str | None = None, glob: str | None = None, *, max_count: int | None = None
    ) -> GrepResult:
        base = path or "/workspace"
        dispatch = _dispatch.get()
        action = Action7(
            kind="grep", path=workspace_path(base), pattern=pattern,
            glob=glob, maxCount=None if dispatch else max_count,
        )
        result = await self._run(action)
        if result.state != "succeeded":
            return GrepResult(error=result.output or "无法搜索文件内容。")
        report = json.loads(result.output)
        matches = [
            GrepMatch(path=base.rstrip("/") + "/" + item["path"], line=item["line"], text=item["text"])
            for item in report["matches"]
        ]
        return GrepResult(
            matches=matches[:max_count],
            truncated=report["truncated"] or (max_count is not None and len(matches) > max_count),
        )
