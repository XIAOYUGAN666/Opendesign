from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import StructuredTool
from langgraph.prebuilt.tool_node import ToolCallRequest

from app.agent import graph as agent_graph
from app.agent import nodes as agent_nodes
from app.agent.nodes import build_background_notifications_node
from app.agent.prompting import PromptAssemblyContext, assemble_system_prompt
from app.agent.runtime.background_tasks import BackgroundTaskManager, BackgroundTaskStore
from app.agent.tools.hooks import ToolHookRegistry
from app.agent.tools.tasks import TaskExecutor, build_task_tool


def test_background_task_store_collects_completed_notifications_once(tmp_path: Path) -> None:
    store = BackgroundTaskStore(tmp_path / "background.sqlite")

    task = store.create_task(
        tool_name="task",
        tool_call_id="task-call-1",
        summary="Inspect project setup",
        thread_id="thread-a",
        run_id="run-a",
    )
    store.complete_task(task.id, output="Subtask finished with useful findings.")

    notifications = store.collect_completed_notifications(thread_id="thread-a")

    assert len(notifications) == 1
    assert "<task_notification>" in notifications[0]
    assert f"<task_id>{task.id}</task_id>" in notifications[0]
    assert "<status>completed</status>" in notifications[0]
    assert "<tool_name>task</tool_name>" in notifications[0]
    assert "Subtask finished with useful findings." in notifications[0]
    assert store.collect_completed_notifications(thread_id="thread-a") == []


def test_tool_hook_dispatches_explicit_background_task_without_blocking(
    tmp_path: Path,
) -> None:
    async def run() -> None:
        store = BackgroundTaskStore(tmp_path / "background.sqlite")
        manager = BackgroundTaskManager(store)
        registry = ToolHookRegistry(background_task_manager=manager)
        release_execution = asyncio.Event()
        executed: list[dict] = []

        tool = StructuredTool.from_function(
            coroutine=lambda description: description,
            name="task",
            description="Launch a focused subtask.",
        )
        request = ToolCallRequest(
            tool_call={
                "name": "task",
                "args": {
                    "description": "Inspect project setup",
                    "run_in_background": True,
                },
                "id": "task-call-1",
            },
            tool=tool,
            state={},
            runtime=SimpleNamespace(
                config={"configurable": {"thread_id": "thread-a"}, "run_id": "run-a"},
                context={},
                store=None,
            ),
        )

        async def execute(current_request: ToolCallRequest) -> ToolMessage:
            executed.append(dict(current_request.tool_call["args"]))
            await release_execution.wait()
            return ToolMessage(
                content="Background subtask complete.",
                name="task",
                tool_call_id="task-call-1",
            )

        placeholder = await asyncio.wait_for(
            registry.awrap_tool_call(request, execute),
            timeout=0.2,
        )

        assert isinstance(placeholder, ToolMessage)
        assert placeholder.name == "task"
        assert placeholder.tool_call_id == "task-call-1"
        assert "Background task" in placeholder.content
        assert "Inspect project setup" in placeholder.content
        assert store.list_tasks(thread_id="thread-a")[0].status == "running"
        assert executed == [{"description": "Inspect project setup"}]

        release_execution.set()
        for _ in range(20):
            if store.list_tasks(thread_id="thread-a")[0].status == "completed":
                break
            await asyncio.sleep(0.01)

        task = store.list_tasks(thread_id="thread-a")[0]
        assert task.status == "completed"
        assert task.output == "Background subtask complete."

    asyncio.run(run())


def test_background_control_argument_requires_explicit_truthy_value(
    tmp_path: Path,
) -> None:
    manager = BackgroundTaskManager(BackgroundTaskStore(tmp_path / "background.sqlite"))

    assert manager.should_run_background("task", {"run_in_background": True})
    assert manager.should_run_background("task", {"run_in_background": "true"})
    assert manager.should_run_background("task", {"run_in_background": "1"})
    assert not manager.should_run_background("task", {"run_in_background": False})
    assert not manager.should_run_background("task", {"run_in_background": "false"})
    assert not manager.should_run_background("task", {"run_in_background": "0"})
    assert not manager.should_run_background("task", {"run_in_background": ""})
    assert not manager.should_run_background("task", {})
    assert not manager.should_run_background("knowledge_search", {"run_in_background": True})


def test_task_tool_exposes_run_in_background_control_argument() -> None:
    tool = build_task_tool(TaskExecutor(tool_descriptors=[], model=None))

    schema = tool.args_schema.model_json_schema()

    assert "run_in_background" in schema["properties"]
    assert schema["properties"]["run_in_background"]["type"] == "boolean"


def test_system_prompt_mentions_background_task_control() -> None:
    prompt = assemble_system_prompt(
        PromptAssemblyContext(state={"todo_rounds_since_update": 0})
    )

    content = "\n".join(str(message.content) for message in prompt.messages)
    assert "run_in_background" in content
    assert "后台" in content


def test_background_notifications_enter_prompt_without_message_pollution(
    tmp_path: Path,
) -> None:
    store = BackgroundTaskStore(tmp_path / "background.sqlite")
    manager = BackgroundTaskManager(store)
    task = store.create_task(
        tool_name="task",
        tool_call_id="task-call-1",
        summary="Inspect project setup",
        thread_id="thread-a",
        run_id="run-a",
    )
    store.complete_task(task.id, output="Subtask finished with useful findings.")
    node = build_background_notifications_node(manager)

    update = node(
        {"messages": [], "background_notifications": ["old notification"]},
        SimpleNamespace(config={"configurable": {"thread_id": "thread-a"}}),
    )

    assert update["messages"] == []
    assert len(update["background_notifications"]) == 1
    assert "<task_notification>" in update["background_notifications"][0]
    assert update["background_tasks"][0]["status"] == "completed"

    prompt = assemble_system_prompt(
        PromptAssemblyContext(
            state={
                "background_notifications": update["background_notifications"],
                "todo_rounds_since_update": 0,
            }
        )
    )
    content = "\n".join(str(message.content) for message in prompt.messages)
    assert "<task_notification>" in content
    assert task.id in content


def test_build_graph_injects_completed_background_notifications_into_model(
    monkeypatch,
    tmp_path: Path,
) -> None:
    store = BackgroundTaskStore(tmp_path / "background.sqlite")
    manager = BackgroundTaskManager(store)
    task = store.create_task(
        tool_name="task",
        tool_call_id="task-call-1",
        summary="Inspect project setup",
        thread_id="background-graph-thread",
        run_id="run-a",
    )
    store.complete_task(task.id, output="Subtask finished with useful findings.")
    captured_messages: list[list] = []

    class CapturingRunnable:
        async def ainvoke(self, messages):
            captured_messages.append(messages)
            return AIMessage(content="Saw background notification.")

    monkeypatch.setattr(
        agent_nodes,
        "bind_tools",
        lambda model, tools: CapturingRunnable(),
    )
    settings = SimpleNamespace(
        default_model="mock:assistant",
        model_policy={
            "default_model": "mock:assistant",
            "complex_model": "mock:assistant",
            "fallback_models": ["mock:assistant"],
            "complexity": {"input_chars_threshold": 120},
        },
        model_retry_policy={
            "max_retries": 0,
            "initial_delay": 0,
            "backoff_factor": 1,
            "max_delay": 0,
        },
        model_auto_fallback=False,
        context_policy={},
    )

    graph = agent_graph._build_graph(
        [],
        settings=settings,
        background_task_manager=manager,
    )
    result = asyncio.run(
        graph.ainvoke(
            {"messages": [HumanMessage(content="继续")]},
            {"configurable": {"thread_id": "background-graph-thread"}},
        )
    )

    model_input = "\n".join(str(message.content) for message in captured_messages[0])
    assert "<task_notification>" in model_input
    assert task.id in model_input
    assert result["messages"][-1].content == "Saw background notification."
    assert result["background_tasks"][0]["status"] == "completed"
