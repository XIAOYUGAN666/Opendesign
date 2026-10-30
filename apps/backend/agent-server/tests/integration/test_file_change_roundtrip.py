import json
from types import SimpleNamespace

import pytest
from deepagents.backends.protocol import EditResult
from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware
from langchain.tools import tool
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore
from app.agent.params.middleware.approval.middleware import ApprovalPolicyMiddleware
from tests.agent.test_run_activity import Model, authority, config
from app.agent.params.middleware.run_activity import RunActivityMiddleware
from app.agent.params.middleware.file_change import FileChangeMiddleware
from app.agent.params.backend.lazy_workspace import WorkspaceRunScope
from app.workspace_runtime.filesystem.file_capture import FileSnapshot


@pytest.mark.asyncio
@pytest.mark.parametrize("denied", [False, True])
@pytest.mark.parametrize("real_gate", [False, True])
async def test_authorized_edit_evidence_survives_checkpoint_without_model_content(
    monkeypatch, denied, real_gate
):
    import app.agent.params.middleware.file_change as changes

    events = []

    class Backend:
        data = b"old\n"

        async def aedit(self, path, old, new, replace_all):
            events.append("edit")
            self.data = self.data.replace(old.encode(), new.encode())
            return EditResult(path=path, occurrences=1)

    backend = Backend()

    class Session:
        managed = SimpleNamespace(
            backend=backend, sandbox=object(), record=SimpleNamespace(generation=1)
        )

        async def __aenter__(self):
            events.append("open")
            return self

    async def session():
        return Session()

    async def snapshot(*args, **kwargs):
        events.append("read")
        return FileSnapshot(data=backend.data, identity=(1, 2, 3, len(backend.data), 4))

    monkeypatch.setattr(changes, "capture_file_snapshot", snapshot)
    scope = WorkspaceRunScope(session)

    @tool
    async def edit_file(file_path: str, old_string: str, new_string: str) -> str:
        """Edit the test workspace text through the real lazy backend."""
        result = await scope.backend.aedit(file_path, old_string, new_string)
        return "Success" if not result.error else result.error

    class Gate(AgentMiddleware):
        async def awrap_tool_call(self, request, handler):
            if denied and not real_gate:
                return ToolMessage(
                    content="Denied",
                    tool_call_id=request.tool_call["id"],
                    status="error",
                )
            events.append("admitted")
            return await handler(request)

    ctx = authority()
    if real_gate and denied:
        # Exercise a real policy denial before any backend session is admitted.
        # Ordinary in-workspace file writes are baseline-allowed by the policy.
        ctx = ctx.model_copy(update={"sandbox_network_mode": "online"})

    class FrozenContext(AgentMiddleware):
        async def abefore_agent(self, state, runtime):
            return {"effective_run_context": ctx.storage_value()}

    saver = InMemorySaver()
    graph = create_agent(
        model=Model(
            responses=[
                AIMessage(
                    content="",
                    id="edit-source",
                    tool_calls=[
                        {
                            "name": "edit_file",
                            "id": "edit-call",
                            "args": {
                                "file_path": "/workspace/a",
                                "old_string": "old",
                                "new_string": "new",
                            },
                        }
                    ],
                ),
                AIMessage(content="Done"),
            ]
        ),
        tools=[edit_file],
        middleware=[
            RunActivityMiddleware(effective_run_context=ctx),
            FrozenContext(),
            FileChangeMiddleware(),
            *([ApprovalPolicyMiddleware()] if real_gate else []),
            Gate(),
        ],
        checkpointer=saver,
        store=InMemoryStore(),
    )
    result = await graph.ainvoke(
        {"messages": [HumanMessage(content="go")]}, config(ctx)
    )
    message = next(m for m in result["messages"] if isinstance(m, ToolMessage))
    if denied:
        assert events == []
        assert message.artifact is None
    else:
        assert events == ["admitted", "open", "read", "edit", "read"]
        wire = json.loads(json.dumps(message.artifact))
        assert wire["fileChange"]["beforeText"] == "old\n"
        assert wire["fileChange"]["afterText"] == "new\n"
        assert message.content == "Success"
        historical = await graph.aget_state(config(ctx))
        assert (
            next(
                m for m in historical.values["messages"] if isinstance(m, ToolMessage)
            ).artifact
            == wire
        )
