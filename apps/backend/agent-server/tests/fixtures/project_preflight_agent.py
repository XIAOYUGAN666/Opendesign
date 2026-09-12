from __future__ import annotations

import asyncio

from langchain.agents.middleware.todo import Todo
from langchain_core.messages import AIMessage, BaseMessage, RemoveMessage
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.types import interrupt


FULL_ANSWER = "OpenDesign deterministic streamed answer for chat verification."
PARTIAL_ANSWER = "OpenDesign partial answer retained before transport failure."

_consumed_fault_inputs: set[str] = set()


class ChatState(MessagesState):
    fault_pending: bool
    todos: list[Todo]
    approval_decisions: dict[str, object]


def approval_node(state: ChatState) -> dict[str, object]:
    prompt = next((str(message.content) for message in reversed(state["messages"])
                   if message.type == "human"), "")
    if "phase6" not in prompt:
        return {}
    actions = [{
        "tool_call_id": f"fixture-{index}",
        "action_hash": "a" * 64,
        "display": {"title": f"测试操作 {index}", "summary": "离线工作区内的测试操作", "detail": None},
        "reason": "执行前需要你的决定。",
        "allowed_options": ["deny", "once"] if "无范围" in prompt else ["deny", "once", "thread"],
        "grant_descriptor": None if "无范围" in prompt else {
            "descriptor_hash": "b" * 64, "display": "仅相同操作",
        },
    } for index in range(1, 3 if "多项" in prompt else 2)]
    payload = {"kind": "approval_required", "schema_version": 1, "actions": actions}
    if "无效" in prompt:
        payload["schema_version"] = 99
    response = interrupt(payload)
    return {"approval_decisions": response}


async def answer_node(state: ChatState) -> dict[str, object]:
    """Emit deterministic fixture content used by the browser smoke suite."""

    global _consumed_fault_inputs
    user_text = " ".join(str(message.content) for message in state["messages"])
    fault_key = user_text if "保留中断文本" in user_text else None
    fault_pending = fault_key is not None and fault_key not in _consumed_fault_inputs
    if fault_key is not None:
        _consumed_fault_inputs.add(fault_key)

    await asyncio.sleep(0.08)
    update: dict[str, object] = {
        "messages": [AIMessage(id="workbench-answer", content=FULL_ANSWER[:5])],
        "fault_pending": fault_pending,
    }
    if "验证任务列表" in user_text:
        todos: list[Todo] = [
            {"content": "读取模型", "status": "completed"},
            {"content": "检查荷载组合", "status": "in_progress"},
            {"content": "复核结果", "status": "pending"},
        ]
        if "长任务列表" in user_text:
            todos.extend(
                {"content": f"复核步骤 {index}", "status": "pending"}
                for index in range(1, 41)
            )
        update["todos"] = todos
    return update


async def complete_node(state: ChatState) -> dict[str, object]:
    """Emit the final answer after a checkpointable streaming interval."""

    await asyncio.sleep(5 if state.get("todos") else 1.5)
    answer = PARTIAL_ANSWER if state.get("fault_pending", False) else FULL_ANSWER
    update: dict[str, object] = {
        "messages": [
            RemoveMessage(id="workbench-answer"),
            AIMessage(id="workbench-answer-final", content=answer),
        ],
    }
    if state.get("todos") and not state.get("fault_pending", False):
        update["todos"] = [
            {"content": todo["content"], "status": "completed"}
            for todo in state["todos"]
        ]
    return update


def fault_node(state: ChatState) -> dict[str, list[BaseMessage]]:
    """Fail after the partial answer is checkpointed for the retry test."""

    if state.get("fault_pending", False):
        raise RuntimeError("deterministic chat stream fault")
    return {}


builder = StateGraph(ChatState)
builder.add_node("approval", approval_node)
builder.add_node("answer", answer_node)
builder.add_node("complete", complete_node)
builder.add_node("fault", fault_node)
builder.add_edge(START, "approval")
builder.add_edge("approval", "answer")
builder.add_edge("answer", "complete")
builder.add_edge("complete", "fault")
builder.add_edge("fault", END)
agent = builder.compile()
