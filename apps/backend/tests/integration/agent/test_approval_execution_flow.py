from __future__ import annotations

from pathlib import Path
from typing import Any, ClassVar
from uuid import uuid4

import pytest
from deepagents.middleware.filesystem import FilesystemMiddleware
from langchain.agents import create_agent
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore
from langgraph.types import Command

from src.agent.approvals.middleware import ApprovalPolicyMiddleware
from src.agent.approvals.reviewer import ReviewerDecision
from src.agent.execution.backend import NativeWorkspaceScope
from src.agent.runtime.run_context import EffectiveRunContext, reviewer_route_for_profile
from src.agent.tools.request_permissions import execute_outside_sandbox, request_permissions
from src.agent.workspace.middleware.middleware import WorkspaceSessionMiddleware
from tests.integration.agent.test_native_execution_roundtrip import runner


class ScriptedModel(FakeMessagesListChatModel):
    profile: ClassVar[dict[str, Any]] = {"tool_calling": True}

    def bind_tools(self, tools: Any, **kwargs: Any):
        return self


async def test_human_file_approval_uses_the_native_runner(monkeypatch, tmp_path: Path):
    workspace = tmp_path / "workspace"
    outside = tmp_path / "outside"
    workspace.mkdir()
    outside.mkdir()
    target = outside / "approved.txt"
    thread_id = uuid4()
    effective = EffectiveRunContext(
        thread_id=thread_id,
        logical_run_id=uuid4(),
        workspace_id=uuid4(),
        workspace_binding_version=3,
        permission_profile="ask_user",
        permission_profile_revision=1,
        reviewer_route=reviewer_route_for_profile("ask_user"),
        web_access_enabled=False,
    )
    async with runner(workspace, tmp_path / "receipts") as (endpoint, token):
        monkeypatch.setenv("EXECUTION_RUNNER_URL", endpoint)
        monkeypatch.setenv("EXECUTION_RUNNER_TOKEN", token)
        scope = NativeWorkspaceScope(effective)
        model = ScriptedModel(
            responses=[
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": "write_file",
                            "id": "requested-file",
                            "args": {"file_path": str(target), "content": "approved evidence"},
                        }
                    ],
                ),
                AIMessage(content="done"),
            ]
        )
        graph = create_agent(
            model=model,
            middleware=[
                ApprovalPolicyMiddleware(workspace_scope=scope),
                WorkspaceSessionMiddleware(scope, effective),
                FilesystemMiddleware(backend=scope.backend, tools=["read_file", "write_file"]),
            ],
            checkpointer=InMemorySaver(),
            store=InMemoryStore(),
        )
        config = {"configurable": {"thread_id": str(thread_id)}}
        result = await graph.ainvoke(
            {"messages": [{"role": "user", "content": "Save this outside."}]}, config
        )
        (interrupt,) = result["__interrupt__"]
        assert len(interrupt.value["action_requests"]) == 1
        assert not target.exists()
        result = await graph.ainvoke(
            Command(resume={interrupt.id: {"decisions": [{"type": "approve"}]}}), config
        )
        assert target.read_text(encoding="utf-8") == "approved evidence"
        messages = [message for message in result["messages"] if isinstance(message, ToolMessage)]
        assert [(message.tool_call_id, message.status) for message in messages] == [
            ("requested-file", "success")
        ]


@pytest.mark.parametrize("decision", ["allow", "deny", "failure"])
async def test_automatic_review_determines_the_real_write(monkeypatch, tmp_path: Path, decision):
    workspace = tmp_path / "workspace"
    outside = tmp_path / "outside"
    workspace.mkdir()
    outside.mkdir()
    target = outside / "reviewed.txt"
    thread_id = uuid4()
    effective = EffectiveRunContext(
        thread_id=thread_id,
        logical_run_id=uuid4(),
        workspace_id=uuid4(),
        workspace_binding_version=3,
        permission_profile="auto_review",
        permission_profile_revision=1,
        reviewer_route="automatic",
        web_access_enabled=False,
    )
    reviews = []

    class Reviewer:
        async def ainvoke(self, messages):
            assert not target.exists()
            reviews.append(messages)
            if decision == "failure":
                raise TimeoutError
            return {
                "parsed": ReviewerDecision(
                    decision=decision, risk_codes=["NONE"], reason="Fixture decision"
                )
            }

    async with runner(workspace, tmp_path / "receipts") as (endpoint, token):
        monkeypatch.setenv("EXECUTION_RUNNER_URL", endpoint)
        monkeypatch.setenv("EXECUTION_RUNNER_TOKEN", token)
        scope = NativeWorkspaceScope(effective)
        graph = create_agent(
            model=ScriptedModel(
                responses=[
                    AIMessage(
                        content="",
                        tool_calls=[
                            {
                                "name": "write_file",
                                "id": "reviewed-file",
                                "args": {"file_path": str(target), "content": "reviewed evidence"},
                            }
                        ],
                    ),
                    AIMessage(content="done"),
                ]
            ),
            middleware=[
                ApprovalPolicyMiddleware(workspace_scope=scope, reviewer=Reviewer()),
                WorkspaceSessionMiddleware(scope, effective),
                FilesystemMiddleware(backend=scope.backend, tools=["read_file", "write_file"]),
            ],
            checkpointer=InMemorySaver(),
            store=InMemoryStore(),
        )
        result = await graph.ainvoke(
            {"messages": [{"role": "user", "content": "Save this outside."}]},
            {"configurable": {"thread_id": str(thread_id)}},
        )
        assert not result.get("__interrupt__")
        assert len(reviews) == 1
        assert target.exists() is (decision == "allow")


async def test_approved_folder_grant_runs_next_write_without_a_second_approval(
    monkeypatch, tmp_path
):
    workspace = tmp_path / "workspace"
    outside = tmp_path / "outside"
    workspace.mkdir()
    outside.mkdir()
    target = outside / "granted.txt"
    thread_id = uuid4()
    effective = EffectiveRunContext(
        thread_id=thread_id,
        logical_run_id=uuid4(),
        workspace_id=uuid4(),
        workspace_binding_version=3,
        permission_profile="ask_user",
        permission_profile_revision=1,
        reviewer_route="human",
        web_access_enabled=False,
    )
    async with runner(workspace, tmp_path / "receipts") as (endpoint, token):
        monkeypatch.setenv("EXECUTION_RUNNER_URL", endpoint)
        monkeypatch.setenv("EXECUTION_RUNNER_TOKEN", token)
        scope = NativeWorkspaceScope(effective)
        graph = create_agent(
            model=ScriptedModel(
                responses=[
                    AIMessage(
                        content="",
                        tool_calls=[
                            {
                                "name": "request_permissions",
                                "id": "grant-folder",
                                "args": {
                                    "scopes": [{"kind": "write", "path": str(outside)}],
                                    "lifetime": "turn",
                                },
                            }
                        ],
                    ),
                    AIMessage(
                        content="",
                        tool_calls=[
                            {
                                "name": "write_file",
                                "id": "save-file",
                                "args": {"file_path": str(target), "content": "granted evidence"},
                            }
                        ],
                    ),
                    AIMessage(content="done"),
                ]
            ),
            tools=[request_permissions],
            middleware=[
                ApprovalPolicyMiddleware(workspace_scope=scope),
                WorkspaceSessionMiddleware(scope, effective),
                FilesystemMiddleware(backend=scope.backend, tools=["read_file", "write_file"]),
            ],
            checkpointer=InMemorySaver(),
            store=InMemoryStore(),
        )
        config = {"configurable": {"thread_id": str(thread_id)}}
        result = await graph.ainvoke(
            {"messages": [{"role": "user", "content": "Request folder access."}]}, config
        )
        (pending,) = result["__interrupt__"]
        assert pending.value["action_requests"][0]["name"] == "request_permissions"
        assert not target.exists()
        result = await graph.ainvoke(
            Command(resume={pending.id: {"decisions": [{"type": "approve"}]}}), config
        )
        assert not result.get("__interrupt__")
        assert target.read_text(encoding="utf-8") == "granted evidence"


async def test_outside_sandbox_command_runs_only_after_its_own_approval(monkeypatch, tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    target = tmp_path / "one-command.txt"
    effective = EffectiveRunContext(
        thread_id=uuid4(),
        logical_run_id=uuid4(),
        workspace_id=uuid4(),
        workspace_binding_version=3,
        permission_profile="ask_user",
        permission_profile_revision=1,
        reviewer_route="human",
        web_access_enabled=False,
    )
    quoted = str(target).replace("'", "''")
    async with runner(workspace, tmp_path / "receipts") as (endpoint, token):
        monkeypatch.setenv("EXECUTION_RUNNER_URL", endpoint)
        monkeypatch.setenv("EXECUTION_RUNNER_TOKEN", token)
        scope = NativeWorkspaceScope(effective)
        graph = create_agent(
            model=ScriptedModel(
                responses=[
                    AIMessage(
                        content="",
                        tool_calls=[
                            {
                                "name": "execute_outside_sandbox",
                                "id": "test-command",
                                "args": {
                                    "command": f"[IO.File]::WriteAllText('{quoted}', 'approved command')",
                                    "justification": "Save the explicitly requested temporary file.",
                                },
                            }
                        ],
                    ),
                    AIMessage(content="done"),
                ]
            ),
            tools=[execute_outside_sandbox],
            middleware=[
                ApprovalPolicyMiddleware(workspace_scope=scope),
                WorkspaceSessionMiddleware(scope, effective),
            ],
            checkpointer=InMemorySaver(),
            store=InMemoryStore(),
        )
        config = {"configurable": {"thread_id": str(effective.thread_id)}}
        state = await graph.ainvoke(
            {"messages": [{"role": "user", "content": "Save the temporary file."}]}, config
        )
        (pending,) = state["__interrupt__"]
        assert pending.value["action_requests"][0]["name"] == "execute_outside_sandbox"
        assert not target.exists()
        state = await graph.ainvoke(
            Command(resume={pending.id: {"decisions": [{"type": "approve"}]}}), config
        )
        assert not state.get("__interrupt__")
        assert target.read_text(encoding="utf-8") == "approved command"
        assert effective.permission_profile == "ask_user"
