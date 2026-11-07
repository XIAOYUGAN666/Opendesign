"""Production approval/session composition with deterministic model and E2B seams."""

from __future__ import annotations

import contextlib
import os
from pathlib import Path
from types import SimpleNamespace

from deepagents import create_deep_agent
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import RunnableConfig
from langgraph_sdk.runtime import ServerRuntime
from workspace_execution_agent import _Commands

from app.agent.agent import open_workspace_execution
from app.agent.composition import build_agent_graph
from app.agent.params.middleware.approval.middleware import ApprovalPolicyMiddleware
from app.agent.params.middleware.workspace_session import (
    create_workspace_session_middleware,
)

_FIXTURE_COMMAND = "printf 'approved\\n' > /workspace/approval.txt"
_REPEAT_COMMAND = "printf 'approved\\n' >> /workspace/approval.txt"
_DENIED_COMMAND = "printf 'denied\\n' > /workspace/denied.txt"
_original_run = _Commands.run

if os.environ.get("WEB_TOOL_E2E_FIXTURE") == "1":
    import socket
    import sys

    if "sitecustomize" not in sys.modules or socket.socket.connect.__module__ != "sitecustomize":
        raise RuntimeError("test fixture guard unavailable")
    from web_tool_probe import install_probe, model_assembly_scope

    _web_probe = install_probe(Path(os.environ["WEB_TOOL_E2E_LOG"]))


async def _fixture_run(self, command: str, **kwargs):
    if command == _REPEAT_COMMAND:
        previous = (
            (await self._files.read("/workspace/approval.txt", format="bytes"))
            if await self._files.exists("/workspace/approval.txt")
            else b""
        )
        await self._files.write("/workspace/approval.txt", previous + b"approved\n")
        return SimpleNamespace(stdout="", stderr="", exit_code=0)
    if command == _DENIED_COMMAND:
        await self._files.write("/workspace/denied.txt", b"denied\n")
        return SimpleNamespace(stdout="", stderr="", exit_code=0)
    if command == _FIXTURE_COMMAND:
        await self._files.write("/workspace/approval.txt", b"approved\n")
        return SimpleNamespace(stdout="", stderr="", exit_code=0)
    return await _original_run(self, command, **kwargs)


_Commands.run = _fixture_run


class ApprovalModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self

    async def _agenerate(self, messages, stop=None, run_manager=None, **kwargs):
        return self._generate(messages, stop=stop, **kwargs)

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        prompt = next(
            (
                str(message.content)
                for message in messages
                if isinstance(message, HumanMessage)
            ),
            "",
        )
        completed = sum(isinstance(message, ToolMessage) for message in messages)
        if "repeat exact" in prompt and completed < 2:
            message = AIMessage(
                content="请求相同操作",
                tool_calls=[
                    {
                        "id": f"phase6-repeat-{completed}",
                        "name": "execute",
                        "args": {"command": _REPEAT_COMMAND},
                        "type": "tool_call",
                    }
                ],
            )
        elif "mixed batch" in prompt and not completed:
            message = AIMessage(
                content="请求两项操作",
                tool_calls=[
                    {
                        "id": "phase6-denied",
                        "name": "execute",
                        "args": {"command": _DENIED_COMMAND},
                        "type": "tool_call",
                    },
                    {
                        "id": "phase6-write",
                        "name": "execute",
                        "args": {"command": _FIXTURE_COMMAND},
                        "type": "tool_call",
                    },
                ],
            )
        elif completed:
            message = AIMessage(content="审批流程已结束")
        else:
            message = AIMessage(
                content="请求写入测试结果",
                tool_calls=[
                    {
                        "id": "phase6-write",
                        "name": "execute",
                        "args": {"command": _FIXTURE_COMMAND},
                        "type": "tool_call",
                    }
                ],
            )
        return ChatResult(generations=[ChatGeneration(message=message)])


@contextlib.asynccontextmanager
async def agent(config: RunnableConfig, runtime: ServerRuntime):
    if os.environ.get("WEB_TOOL_E2E_FIXTURE") == "1":
        if runtime.execution_runtime is None:
            with model_assembly_scope("inspection", config):
                yield build_agent_graph(skills_sources=())
            return
        async with open_workspace_execution(config=config, runtime=runtime) as execution:
            with model_assembly_scope("execution", config):
                yield build_agent_graph(
                    backend=execution.session.backend,
                    workspace_session=execution.session,
                    effective_run_context=execution.effective_run_context,
                    skills_sources=(),
                )
        return
    if runtime.execution_runtime is None:
        # State introspection must retain the same public graph state schema.
        yield create_deep_agent(
            model=ApprovalModel(responses=[]),
            middleware=[ApprovalPolicyMiddleware()],
        )
        return
    async with open_workspace_execution(config=config, runtime=runtime) as execution:
        yield create_deep_agent(
            model=ApprovalModel(responses=[]),
            backend=execution.session.backend,
            middleware=[
                ApprovalPolicyMiddleware(workspace_scope=execution.session),
                create_workspace_session_middleware(
                    execution.session, execution.effective_run_context
                ),
            ],
        )
