import asyncio
from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    RemoveMessage,
)
from langgraph.graph import END, START, MessagesState, StateGraph

_consumed_fault_inputs: set[str] = set()
FULL_ANSWER = "OpenDesign deterministic streamed answer for Workbench verification."
PARTIAL_ANSWER = "OpenDesign partial answer retained before transport failure."


class WorkbenchState(MessagesState):
    fault_pending: bool


async def model_node(state: WorkbenchState) -> dict[str, object]:
    """Emit the first checkpointable answer chunk and its fault marker."""

    global _consumed_fault_inputs
    user_text = " ".join(str(message.content) for message in state["messages"])
    fault_key = user_text if "保留中断文本" in user_text else None
    fault_pending = fault_key is not None and fault_key not in _consumed_fault_inputs
    if fault_key is not None:
        _consumed_fault_inputs.add(fault_key)
    await asyncio.sleep(0.08)
    return {
        "messages": [AIMessage(id="workbench-answer", content=FULL_ANSWER[:5])],
        "fault_pending": fault_pending,
    }


async def complete_node(state: WorkbenchState) -> dict[str, object]:
    """Emit the second answer chunk before the fault gate or graph completion."""

    # Keep the first model checkpoint observable in the browser before the
    # completion update arrives.  This is deliberately test-fixture timing;
    # production streaming remains owned by the assistant-ui runtime.
    await asyncio.sleep(1.5)
    answer = PARTIAL_ANSWER if state.get("fault_pending", False) else FULL_ANSWER
    return {
        "messages": [
            RemoveMessage(id="workbench-answer"),
            AIMessage(id="workbench-answer-final", content=answer),
        ],
    }


def fault_node(state: WorkbenchState) -> dict[str, list[BaseMessage]]:
    """Fail only after the partial model node has been checkpointed."""

    if state.get("fault_pending", False):
        raise RuntimeError("deterministic Workbench stream fault")
    return {}


builder = StateGraph(WorkbenchState)
builder.add_node("model", model_node)
builder.add_node("complete", complete_node)
builder.add_node("fault", fault_node)
builder.add_edge(START, "model")
builder.add_edge("model", "complete")
builder.add_edge("complete", "fault")
builder.add_edge("fault", END)
agent = builder.compile()
