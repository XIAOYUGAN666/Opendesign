import asyncio

from langchain.agents.middleware.todo import Todo
from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    RemoveMessage,
)
from langgraph.graph import END, START, MessagesState, StateGraph

_consumed_fault_inputs: set[str] = set()
FULL_ANSWER = "OpenDesign deterministic streamed answer for chat verification."
PARTIAL_ANSWER = "OpenDesign partial answer retained before transport failure."


class ChatState(MessagesState):
    fault_pending: bool
    todos: list[Todo]


async def model_node(state: ChatState) -> dict[str, object]:
    """Emit the first checkpointable answer chunk and its fault marker."""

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
    """Emit the second answer chunk before the fault gate or graph completion."""

    # Keep the first model checkpoint observable in the browser before the
    # completion update arrives.  This is deliberately test-fixture timing;
    # production streaming remains owned by the assistant-ui runtime.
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
    """Fail only after the partial model node has been checkpointed."""

    if state.get("fault_pending", False):
        raise RuntimeError("deterministic chat stream fault")
    return {}


builder = StateGraph(ChatState)
builder.add_node("model", model_node)
builder.add_node("complete", complete_node)
builder.add_node("fault", fault_node)
builder.add_edge(START, "model")
builder.add_edge("model", "complete")
builder.add_edge("complete", "fault")
builder.add_edge("fault", END)
agent = builder.compile()
